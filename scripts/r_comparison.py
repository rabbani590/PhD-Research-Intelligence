"""Compare the statistics of this project with R on many made-up datasets: small and large, with ties, gaps, skew and very different units.

  python scripts/r_comparison.py [--datasets 40] [--seed 31]

Needs R with lavaan, lme4, survival, psych, BayesFactor, metafor and jsonlite. Leaves nothing behind. Exit code 1 when a value differs or R gives a result that is refused here for no listed reason.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import warnings
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from phdri import models, stats  # noqa: E402
from phdri.common import PhdriError  # noqa: E402

A, B = [f"a{i}" for i in range(1, 5)], [f"b{i}" for i in range(1, 5)]
NEEDS = ("lavaan", "lme4", "survival", "psych", "BayesFactor", "metafor", "jsonlite")
# Refusals that are intended: a small or degenerate dataset for which R still prints numbers.
INTENDED = {"too_few_cases", "separation", "no_variation", "empty_cells", "wrong_groups", "too_few_groups", "collinear", "no_convergence", "perfect_fit"}


def dataset(r, i: int) -> pd.DataFrame:
    n = int(r.choice([6, 8, 12, 20, 45, 60, 120, 300]))
    big = 1e9 if i % 7 == 3 else 1
    f1 = r.normal(size=n)
    f2 = .5 * f1 + r.normal(size=n)
    d = pd.DataFrame({c: r.uniform(.5, 1.2) * (f1 if c in A else f2) + r.normal(0, r.uniform(.6, 1.4), n) for c in A + B})
    d["y"] = 50 + 10 * f1 + (r.exponential(8, n) if i % 5 == 0 else 0)
    d["y2"], d["y3"], x = d.y + r.normal(1, 6, n), d.y + r.normal(2, 8, n), .4 * f1 + r.normal(size=n)
    if i % 3 == 0:  # ties
        d[["y", "y2", "y3"]] = d[["y", "y2", "y3"]].round(-1 if i % 2 else 0)
        x = np.round(x)
    d["x"], d["y"] = x * (1e-6 if big > 1 else 1), d.y * big
    d["g2"], d["g3"], d["f2"] = [("a", "b")[k % 2] for k in range(n)], [("p", "q", "r")[k % 3] for k in range(n)], [("u", "v")[(k // 3) % 2] for k in range(n)]
    d["site"] = [f"s{k % max(5, n // 8)}" for k in range(n)]
    d["w"] = d.site.map({s: r.normal(0, 1.2) for s in d.site.unique()}) + .5 * x + r.normal(size=n)
    d["bin"] = (r.random(n) < 1 / (1 + np.exp(-.6 * f1))).astype(int)
    t, c = r.exponential(10 * np.exp(-.4 * (d.g2 == "b") - .3 * x)), r.exponential(15, n)
    d["event"], d["time"] = (t <= c).astype(int), np.ceil(np.minimum(t, c)) if i % 2 else np.minimum(t, c).round(4) + .0001
    e, s = r.normal(size=n), np.zeros(n)
    for k in range(1, n):
        s[k] = .6 * s[k - 1] + e[k] + .3 * e[k - 1]
    d["series"] = s + 20
    d["hi"] = np.where(d.y > d.y.median(), "h", "l")
    if i % 4 == 1:
        for col in ("y", "x", "y2", "a1", "b2"):
            d.loc[r.random(n) < .06, col] = np.nan
    return d


R = r"""
suppressMessages({library(jsonlite); library(survival); library(psych); library(lavaan); library(BayesFactor); library(lme4)})
dir <- commandArgs(TRUE)[1]; res <- list()
t <- function(e) tryCatch(suppressWarnings(suppressMessages(as.numeric(e))), error = function(x) NULL)
h <- function(m) c(m$statistic, m$p.value); co <- function(m, k) { s <- summary(m)$coefficients; c(s[, 1], s[, 2], if (k) s[, 4]) }
A <- paste0("a", 1:4); AB <- c(A, paste0("b", 1:4))
for (f in list.files(dir, "csv$")) { d <- read.csv(file.path(dir, f)); o <- list(); for (k in c("g2", "g3", "f2")) d[[k]] <- factor(d[[k]]); n <- nrow(d)
o$t_one_sample <- t({m <- t.test(d$y, mu = 50); c(h(m), m$conf.int - 50)})
o$t_independent <- t({m <- t.test(y ~ g2, d); c(h(m), m$conf.int, m$parameter)})
o$t_paired <- t({m <- t.test(d$y2, d$y3, paired = TRUE); c(h(m), m$conf.int)})
o$anova_oneway <- t({m <- summary(aov(y ~ g3, d))[[1]]; w <- oneway.test(y ~ g3, d); k <- TukeyHSD(aov(y ~ g3, d))$g3; c(m[1, 4], m[1, 5], w$statistic, w$p.value, w$parameter[2], -k[1, 1], k[1, 4])})
options(contrasts = c("contr.sum", "contr.poly")); o$anova_factorial <- t({m <- drop1(lm(y ~ g2 * f2, d), . ~ ., test = "F"); c(m[2:4, 5], m[2:4, 6])}); options(contrasts = c("contr.treatment", "contr.poly"))
o$chi_square <- t(h(chisq.test(table(d$g3, d$hi), correct = FALSE)))
o$fisher <- t(fisher.test(table(d$g2, d$hi))$p.value)
o$mann_whitney <- t(h(wilcox.test(y ~ g2, d)))
o$wilcoxon <- t(wilcox.test(signif(d$y2 - d$y3, 10))$p.value)
o$kruskal <- t(h(kruskal.test(y ~ g3, d)))
o$friedman <- t(h(friedman.test(as.matrix(na.omit(d[, c("y", "y2", "y3")])))))
o$pearson <- t({m <- cor.test(d$y, d$x); c(m$estimate, m$p.value, m$conf.int)})
o$spearman <- t(cor.test(d$y, d$x, method = "spearman")$estimate)
o$linear_regression <- t({m <- lm(y ~ x + y2 + g3, d); if (any(is.na(coef(m)))) stop(); c(co(m, TRUE), summary(m)$r.squared)})
o$logistic_regression <- t(co(glm(bin ~ x + a2, d, family = binomial, control = list(epsilon = 1e-12, maxit = 100)), TRUE))
o$shapiro <- t(h(shapiro.test(d$y)))
o$levene <- t({z <- abs(d$y - ave(d$y, d$g3, FUN = function(v) median(v, na.rm = TRUE))); m <- summary(aov(z ~ d$g3))[[1]]; c(m[1, 4], m[1, 5])})
o$mixed <- t({m <- lmer(w ~ a2 + (1 | site), d); c(fixef(m), sqrt(diag(as.matrix(vcov(m)))))})
o$kaplan_meier <- t(survdiff(Surv(time, event) ~ g2, d)$chisq)
o$cox <- t({m <- coxph(Surv(time, event) ~ a2 + g2, d); c(coef(m), sqrt(diag(vcov(m))))})
o$moderation <- t({k <- na.omit(d[, c("x", "a2", "y")]); k$x <- k$x - mean(k$x); k$a2 <- k$a2 - mean(k$a2); co(lm(y ~ x * a2, k), FALSE)})
o$mediation <- t({k <- na.omit(d[, c("x", "a2", "y")]); b <- coef(lm(y ~ x + a2, k)); c(coef(lm(a2 ~ x, k))[2] * b[3], b[2])})
o$reliability <- t(psych::alpha(na.omit(d[, A]))$total$raw_alpha)
o$icc <- t({m <- ICC(na.omit(d[, A]), lmer = FALSE)$results; c(m$ICC, m$`lower bound`, m$`upper bound`)})
o$efa <- t({m <- factanal(na.omit(d[, AB]), 2, rotation = "varimax", control = list(nstart = 8)); c(m$uniquenesses, m$STATISTIC)})
o$sem <- t({m <- sem("f =~ a1+a2+a3+a4\ng =~ b1+b2+b3+b4\ng ~ f", d); if (!lavInspect(m, "post.check")) stop(); p <- parameterEstimates(m); p <- p[p$op == "~", ]; c(fitMeasures(m, c("chisq", "df", "cfi", "tli", "rmsea", "srmr")), p$est, p$se)})
o$arima <- t({m <- arima(d$series, order = c(1, 0, 0)); c(coef(m), m$loglik)})
o$bayes_t <- t(extractBF(ttestBF(formula = w ~ g2, data = d))$bf)
o$bayes_regression <- t({k <- na.omit(d[, c("y", "x", "a2")]); X <- scale(as.matrix(k[, 2:3])); solve(crossprod(X) + diag(2), crossprod(X, scale(k$y)))})
res[[f]] <- o }
writeLines(toJSON(res, digits = NA, na = "null"), file.path(dir, "result.json"))
"""


def _co(r, *keys, order=("Intercept",)):
    rank = {n: i for i, n in enumerate(order)}
    cs = sorted(r["coefficients"], key=lambda c: (rank.get(c["term"], 9), c["term"]))
    return [c[k] for k in keys for c in cs]


def _anova(r):
    w, t = r["welch"] or {"F": None, "p": None, "df": [0, None]}, r["post_hoc_tukey"][0]
    return [r["statistic"]["F"], r["p"], w["F"], w["p"], w["df"][1], t["mean_difference"], t["p_tukey"]]


def _sem(r):
    g = next(p for p in r["parameters"] if p["op"] == "~")
    return [r["statistic"]["chi2"], r["df"], *(r["fit"][k] for k in ("cfi", "tli", "rmsea", "srmr")), g["estimate"], g["se"]]


first = lambda r: next(iter(r["statistic"].values()))
fp = lambda r: [first(r), r["p"]]
CASES = {
    "t_one_sample": ({"outcome": "y", "mu": 50}, lambda r: [*fp(r), *r["estimate"]["ci"]]), "t_independent": ({"outcome": "y", "group": "g2"}, lambda r: [*fp(r), *r["estimate"]["ci"], r["df"]]),
    "t_paired": ({"x": "y2", "y": "y3"}, lambda r: [*fp(r), *r["estimate"]["ci"]]), "anova_oneway": ({"outcome": "y", "group": "g3"}, _anova),
    "anova_factorial": ({"outcome": "y", "factors": ["g2", "f2"]}, lambda r: [t["F"] for t in r["terms"]] + [t["p"] for t in r["terms"]]), "chi_square": ({"x": "g3", "y": "hi"}, fp), "fisher": ({"x": "g2", "y": "hi"}, lambda r: [r["p"]]),
    "mann_whitney": ({"outcome": "y", "group": "g2"}, fp), "wilcoxon": ({"x": "y2", "y": "y3"}, lambda r: [r["p"]]), "kruskal": ({"outcome": "y", "group": "g3"}, fp), "friedman": ({"columns": ["y", "y2", "y3"]}, fp),
    "pearson": ({"x": "y", "y": "x"}, lambda r: [*fp(r), *(r["ci"] or [])]), "spearman": ({"x": "y", "y": "x"}, lambda r: [first(r)]),
    "linear_regression": ({"outcome": "y", "predictors": ["x", "y2", "g3"]}, lambda r: [*_co(r, "b", "se", "p", order=("Intercept", "x", "y2")), r["r_squared"]]),
    "logistic_regression": ({"outcome": "bin", "predictors": ["x", "a2"]}, lambda r: _co(r, "b", "se", "p", order=("Intercept", "x", "a2"))), "shapiro": ({"outcome": "y"}, fp), "levene": ({"outcome": "y", "group": "g3"}, fp),
    "mixed": ({"outcome": "w", "predictors": ["a2"], "group": "site"}, lambda r: _co(r, "b", "se")), "kaplan_meier": ({"time": "time", "event": "event", "group": "g2"}, lambda r: [first(r)]),
    "cox": ({"time": "time", "event": "event", "predictors": ["a2", "g2"]}, lambda r: _co(r, "b", "se", order=("a2",))), "moderation": ({"x": "x", "moderator": "a2", "y": "y"}, lambda r: [c[k] for k in ("b", "se") for c in r["coefficients"]]),
    "mediation": ({"x": "x", "mediators": ["a2"], "y": "y", "boot": 500}, lambda r: [r["indirect"][0]["estimate"], r["direct"]["estimate"]]), "reliability": ({"items": A, "boot": 500}, lambda r: [r["statistic"]["alpha"]]),
    "icc": ({"raters": A}, lambda r: [f["icc"] for f in r["forms"]] + [f["ci"][i] for i in (0, 1) for f in r["forms"]]), "efa": ({"items": A + B, "factors": 2, "rotation": "varimax"}, lambda r: [x["uniqueness"] for x in r["loadings"]] + [first(r)]),
    "sem": ({"model": "f =~ a1+a2+a3+a4\ng =~ b1+b2+b3+b4\ng ~ f"}, _sem), "arima": ({"y": "series", "order": [1, 0, 0]}, lambda r: [{c["term"]: c["b"] for c in r["coefficients"]}[k] for k in ("ar.L1", "const")] + [r["log_likelihood"]]),
    "bayes_t": ({"outcome": "w", "group": "g2"}, lambda r: [r["bayes_factor_10"]]), "bayes_regression": ({"outcome": "y", "predictors": ["x", "a2"]}, lambda r: [c["standardised_mean"] for c in r["coefficients"]]),
}
LIMIT = {"mixed": 5e-3, "sem": 5e-3, "arima": 1e-2, "efa": 2e-2, "bayes_t": 1e-3, "cox": 1e-3, "anova_oneway": 1e-3}


def compare(datasets: int = 40, seed: int = 31) -> dict:
    out = {}
    with tempfile.TemporaryDirectory() as tmp, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = np.random.default_rng(seed)
        for i in range(datasets):
            dataset(r, i).to_csv(Path(tmp) / f"d{i:03d}.csv", index=False)
        script = Path(tmp) / "reference.R"
        script.write_text(R, encoding="utf-8")
        p = subprocess.run(["Rscript", "--vanilla", str(script), tmp], capture_output=True, text=True, timeout=1500)
        if p.returncode:
            raise SystemExit(f"R stopped: {p.stderr[-500:]}")
        ref = json.loads((Path(tmp) / "result.json").read_text(encoding="utf-8"))
        for name, (params, read) in CASES.items():
            agree, differ, refused = 0, [], Counter()
            for f, row in ref.items():
                want = row.get(name) or None
                try:
                    got = read((stats if name in stats.TESTS else models).run(name, params, path=str(Path(tmp) / f)))
                except PhdriError as exc:
                    refused[exc.code] += 1
                    if want and exc.code not in INTENDED:
                        differ.append((f, exc.code))
                    continue
                if not want:
                    refused["R gives no result"] += 1
                    continue
                pairs = [(g, w) for g, w in zip(got, want) if g is not None and w is not None]
                far = [(g, w) for g, w in pairs if not isinstance(w, str) and abs(g - w) > LIMIT.get(name, 5e-5) * max(abs(w), 1e-6) and abs(g - w) > (5e-3 if name == "mixed" else 1e-9)]
                if far or len(got) > len(want) or not pairs:
                    differ.append((f, far[:3]))
                else:
                    agree += 1
            out[name] = {"agree": agree, "differ": differ, "refused": dict(refused)}
    return out


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--datasets", type=int, default=40)
    a.add_argument("--seed", type=int, default=31)
    o = a.parse_args()
    res = compare(o.datasets, o.seed)
    for k, v in res.items():
        print(f"{'DIFFERS' if v['differ'] else 'agrees ':8}{k:22}{v['agree']:4} equal  {v['refused'] or ''}")
        for x in v["differ"][:5]:
            print("          ", x)
    return int(any(v["differ"] for v in res.values()))


if __name__ == "__main__":
    raise SystemExit(main())
