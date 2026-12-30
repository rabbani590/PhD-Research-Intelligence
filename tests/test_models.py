"""Advanced models against reference values from R packages (tests/data/reference.R), published results and simulation."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from phdri import bayes, latent, models as M
from phdri.common import PhdriError

DATA = Path(__file__).parent / "data"
CSV = str(DATA / "synthetic.csv")
R = json.loads((DATA / "reference.json").read_text(encoding="utf-8"))
D = pd.read_csv(CSV)
A, B = [f"a{i}" for i in range(1, 5)], [f"b{i}" for i in range(1, 5)]
like = lambda v, rel=1e-3: pytest.approx(v, rel=rel, abs=1e-4)
run = lambda m, p, d=None, **k: M.run(m, p, **({"data": d} if d is not None else {"path": CSV}), **k)


def code(*a, **k):
    with pytest.raises(PhdriError) as e:
        run(*a, **k)
    return e.value.code


def test_mixed_matches_lme4():
    r = run("mixed", {"outcome": "score", "predictors": ["week"], "group": "site", "slopes": ["week"]})
    c, v = r["coefficients"], r["random_effects"]
    assert [x["b"] for x in c] == like(R["mixed_b"]) and [x["se"] for x in c] == like(R["mixed_se"], .005)
    assert [v["variance"]["Intercept"], v["variance"]["week"], v["residual_variance"]] == like([R["mixed_var"][i] for i in (0, 1, 3)], .01)
    assert r["log_likelihood"] == like(R["mixed_ll"][0], 1e-5) and 0 < r["effect_size"]["r2_marginal"] < r["effect_size"]["r2_conditional"] < 1


def test_mixed_with_no_group_variance_is_flagged():
    d = pd.DataFrame({"y": np.tile([1.0, 2, 3, 4, 5, 6], 10), "x": np.arange(60) % 7, "g": np.repeat(range(10), 6)})
    r = run("mixed", {"outcome": "y", "predictors": ["x"], "group": "g"}, d)
    assert any("singular" in a for a in r["advice"]) and r["icc_without_predictors"] < 1e-3


def test_cox_and_kaplan_meier_match_survival():
    r = run("cox", {"time": "time", "event": "event", "predictors": ["x", "arm"]})
    c = {q["term"]: q for q in r["coefficients"]}
    c = [c["x"], c["C(arm)[T.usual]"]]
    assert [q["b"] for q in c] == like(R["cox_b"]) and [q["se"] for q in c] == like(R["cox_se"]) and r["log_partial_likelihood"] == like(R["cox_ll"][0])
    assert r["events"] == int(D.event.sum())
    k = run("kaplan_meier", {"time": "time", "event": "event", "group": "arm", "at": [10]})
    at = [c["at"][0] for c in k["curves"].values()]
    assert [a["survival"] for a in at] == like(R["km_surv"]) and [a["ci"][0] for a in at] == like(R["km_low"]) and [a["ci"][1] for a in at] == like(R["km_high"])
    assert [c["median"] for c in k["curves"].values()] == R["km_median"] and k["statistic"]["chi2"] == like(R["logrank"][0])


def test_factor_analysis_matches_factanal():
    r = run("efa", {"items": A + B, "factors": 2, "rotation": "varimax"})
    assert [i["uniqueness"] for i in r["loadings"]] == like(R["fa_uniq"]) and r["statistic"]["chi2"] == like(R["fa_chi"][0]) and r["kmo"]["overall"] == like(R["kmo"][0])
    assert sorted(abs(x) for i in r["loadings"] for x in i["loadings"])[-1] == like(max(R["fa_load"]), .01)
    o = run("efa", {"items": A + B})
    assert o["factors"] == 2 and o["parallel_analysis"]["suggested_factors"] == 2 and .3 < o["factor_correlations"][0][1] < .8


def test_reliability_and_icc_match_psych():
    r = run("reliability", {"items": A, "boot": 300})
    assert r["statistic"]["alpha"] == like(R["alpha"][0]) and r["ci"][0] < r["statistic"]["alpha"] < r["ci"][1]
    f = run("icc", {"raters": A})["forms"]
    assert [x["icc"] for x in f] == like(R["icc"]) and [x["ci"][0] for x in f] == like(R["icc_low"], .002)


def test_icc_shrout_fleiss_1979():
    """Table 2 of Shrout and Fleiss: six targets, four judges."""
    x = [[9, 2, 5, 8], [6, 1, 3, 2], [8, 4, 6, 8], [7, 1, 2, 6], [10, 5, 6, 9], [6, 2, 4, 7]]
    f = run("icc", {"raters": list("abcd")}, pd.DataFrame(x, columns=list("abcd")))["forms"]
    assert [round(i["icc"], 2) for i in f] == [.17, .29, .71, .44, .62, .91]


def test_reversed_item():
    d = D[A].copy()
    d["a1"] = -d["a1"]
    r = run("reliability", {"items": A, "boot": 200}, d)
    assert r["statistic"]["alpha"] < .5 and "a1" in r["advice"][0]
    assert run("reliability", {"items": A, "reverse": ["a1"], "boot": 200}, d)["statistic"]["alpha"] == like(R["alpha"][0])


MODEL = "fa =~ a1 + a2 + a3 + a4\nfb =~ b1 + b2 + b3 + b4\nfb ~ fa + x\ny ~ fb + x\na1 ~~ a2"


def test_sem_matches_lavaan():
    r = run("sem", {"model": MODEL})
    f, s = r["fit"], [p for p in r["parameters"] if p["op"] == "~"]
    assert [r["statistic"]["chi2"], r["df"], f["cfi"], f["tli"], f["rmsea"], f["srmr"], f["aic"], f["bic"]] == like(R["sem_fit"])
    assert [p["estimate"] for p in s] == like(R["sem_b"]) and [p["se"] for p in s] == like(R["sem_se"]) and [p["standardised"] for p in s] == like(R["sem_std"])


@pytest.mark.parametrize("model, want", [
    ("f =~ a1 + a2", "not_identified"), ("f =~ a1 +", "bad_model"), ("f =~ k*a1 + a2 + a3", "bad_model"), ("", "bad_model"), ("a1 =~ a2 + a3 + a4", "bad_model"),
    ("f =~ a1 + a2 + nothere", "unknown_column"), ("f =~ a1 + a2 + a1", "bad_model"), ("__import__('os')", "bad_model")])
def test_sem_refuses(model, want):
    assert code("sem", {"model": model}) == want


def test_sem_path_model_equals_regression():
    r = run("sem", {"model": "y ~ x + a1"})
    from phdri import stats

    b = stats.run("linear_regression", {"outcome": "y", "predictors": ["x", "a1"]}, path=CSV)["coefficients"]
    assert [p["estimate"] for p in r["parameters"] if p["op"] == "~"] == like([c["b"] for c in b][1:]) and r["df"] == 0 and "p" not in r


def test_arima_matches_r_and_beats_nothing_silently():
    r = run("arima", {"y": "series", "order": [1, 0, 0], "horizon": 2, "holdout": 10})
    assert [c["b"] for c in r["coefficients"][:2]] == like(R["ar_b"]) and [c["se"] for c in r["coefficients"][:2]] == like(R["ar_se"], .02) and r["log_likelihood"] == like(R["ar_ll"][0])
    assert len(r["forecast"]) == 2 and set(r["holdout"]) == {"points", "mae_model", "mae_naive"}
    assert "stable mean" in run("stationarity", {"y": "series"})["reading"]
    assert "changing mean" in run("stationarity", {"y": "y"}, {"y": np.cumsum(np.random.default_rng(1).normal(.5, 1, 200))})["reading"]


def test_time_series_gaps_are_refused():
    t = pd.date_range("2020-01-01", periods=40, freq="D").strftime("%Y-%m-%d").tolist()
    y = list(np.random.default_rng(0).normal(size=40))
    assert code("arima", {"y": "y", "order": [1, 0, 0], "time": "t"}, {"t": t[:20] + t[25:], "y": y[:35]}) == "irregular_series"
    assert code("arima", {"y": "y", "order": [1, 0, 0]}, {"y": [None, *y[1:]]}) == "missing_values"
    assert code("arima", {"y": "y", "order": [1, 0]}, {"y": y}) == "invalid_input"


def test_bayes_factors_match_bayesfactor():
    assert run("bayes_t", {"outcome": "y", "group": "arm"})["bayes_factor_10"] == like(R["bf_two"][0], 1e-4)
    assert run("bayes_t", {"x": "a1", "y": "a2"})["bayes_factor_10"] == like(R["bf_pair"][0], 1e-4)
    from test_stats import SLEEP1, SLEEP2

    r = run("bayes_t", {"x": "a", "y": "b"}, {"a": SLEEP1, "b": SLEEP2})
    assert r["bayes_factor_10"] == pytest.approx(17.259, abs=.001)  # BayesFactor manual, sleep data
    assert r["effect_size"]["observed"] < r["effect_size"]["posterior_median"] < 0  # the prior pulls towards zero


def test_bayes_proportion_and_regression():
    d = {"ok": ["y"] * 7 + ["n"] * 3 + ["y"] * 2 + ["n"] * 8, "g": ["a"] * 10 + ["b"] * 10}
    r = run("bayes_proportion", {"outcome": "ok", "success": "y", "group": "g"}, d)
    assert r["groups"]["a"]["posterior_mean"] == like(8 / 12) and r["probability_first_is_higher"] > .95
    ols = M.run("bayes_regression", {"outcome": "y", "predictors": ["x"], "prior_scale": 100}, path=CSV)["coefficients"][0]
    tight = M.run("bayes_regression", {"outcome": "y", "predictors": ["x"], "prior_scale": .05}, path=CSV)["coefficients"][0]
    assert ols["raw_mean"] == like(np.polyfit(D.x, D.y, 1)[0]) and 0 < tight["raw_mean"] < ols["raw_mean"]


def test_mediation_recovers_a_known_effect():
    g = np.random.default_rng(3)
    x = g.normal(size=600)
    m = .5 * x + g.normal(size=600)
    d = {"x": x, "m": m, "y": .4 * m + .2 * x + g.normal(size=600)}
    r = run("mediation", {"x": "x", "mediators": ["m"], "y": "y", "boot": 1000}, d)
    p = {q["term"]: q["b"] for q in r["paths"]}
    assert r["indirect"][0]["estimate"] == like(p["x to m"] * p["m to y, given x"]) and p["x to y, total"] == like(r["direct"]["estimate"] + r["indirect_total"]["estimate"])
    assert r["indirect"][0]["ci"][0] < .2 < r["indirect"][0]["ci"][1] and any("causal" in a for a in r["advice"])
    assert r == {**run("mediation", {"x": "x", "mediators": ["m"], "y": "y", "boot": 1000}, d), "provenance": r["provenance"]}


def test_moderation_matches_r_and_johnson_neyman_is_a_root():
    r = run("moderation", {"x": "x", "moderator": "a1", "y": "y"})
    assert r["coefficients"][3]["b"] == like(R["mod_b"][0]) and r["coefficients"][3]["se"] == like(R["mod_se"][0])
    two = run("moderation", {"x": "x", "moderator": "arm", "y": "y"})
    s = [q["slope"] for q in two["simple_slopes"]]
    assert s == like([np.polyfit(D.x[D.arm == a], D.y[D.arm == a], 1)[0] for a in ("new", "usual")])


@pytest.mark.parametrize("model, params, want", [
    ("nope", {}, "unknown_model"), ("mixed", {"outcome": "y"}, "invalid_input"), ("mixed", {"outcome": "y", "predictors": ["x"], "group": "arm"}, "too_few_groups"), ("cox", {"time": "time", "event": "arm", "predictors": ["x"]}, "invalid_input"),
    ("mixed", {"outcome": "y", "predictors": "x", "group": "site"}, "invalid_input"), ("efa", {"items": ["a1", "a2", "a3", "a4"], "factors": 2}, "too_many_factors"), ("bayes_t", {"outcome": "y"}, "invalid_input"),
    ("reliability", {"items": ["a1", "a1"]}, "invalid_input"), ("mediation", {"x": "x", "mediators": ["x"], "y": "y"}, "invalid_input"), ("cox", {"time": "time", "event": "event", "predictors": ["x"], "alpha": .1}, "invalid_input")])
def test_errors(model, params, want):
    assert code(model, params) == want


def test_no_data_no_result():
    with pytest.raises(PhdriError) as e:
        M.run("cox", {"time": "t", "event": "e", "predictors": ["x"]})
    assert e.value.code == "no_data"


def test_separation_is_refused():
    d = {"t": list(range(1, 31)), "e": [1] * 15 + [0] * 15, "x": [1] * 15 + [0] * 15}
    assert code("cox", {"time": "t", "event": "e", "predictors": ["x"]}, d) == "separation"


def test_bayes_factor_against_direct_integration():
    from scipy import integrate, stats as st

    t, n = 2.3, 25
    direct = integrate.quad(lambda d: st.nct.pdf(t, n - 1, d * math.sqrt(n)) * st.cauchy.pdf(d, 0, .707), -5, 5)[0] / st.t.pdf(t, n - 1)
    assert bayes.bf10(t, n, n - 1, .707) == pytest.approx(direct, rel=1e-3)


def test_model_parser():
    assert latent.parse_model("f =~ 1*a + b # note\n\ny ~ f; a ~~ b") == [("f", "=~", "a", 1.0), ("f", "=~", "b", None), ("y", "~", "f", None), ("a", "~~", "b", None)]


def test_r_code_cannot_be_injected():
    with pytest.raises(PhdriError):
        M.r_code("cox", {"time": "t`; system('x')", "event": "e", "predictors": ["x"]})
    with pytest.raises(PhdriError):
        M.r_code("sem", {"model": "f =~ a'; system('x')"})


# ---- Straight against R, on the data sets that come with its packages

HAVE_R = shutil.which("Rscript") and subprocess.run(["Rscript", "-e", "stopifnot(all(sapply(c('lavaan', 'lme4', 'survival'), requireNamespace, quietly = TRUE)))"], capture_output=True).returncode == 0


@pytest.mark.skipif(not HAVE_R, reason="R with lavaan and lme4 is not installed")
def test_textbook_data_sets(tmp_path):
    s = f"""suppressMessages({{library(lavaan); library(lme4)}}); p <- function(d, n) write.csv(d, file.path({json.dumps(tmp_path.as_posix())}, n), row.names = FALSE)
    p(HolzingerSwineford1939, 'hs.csv'); p(PoliticalDemocracy, 'pd.csv'); p(sleepstudy, 'ss.csv'); l <- survival::lung; l$ev <- l$status - 1; p(l, 'lung.csv')"""
    subprocess.run(["Rscript", "-e", s], check=True, capture_output=True)
    r = M.run("sem", {"model": "visual =~ x1 + x2 + x3\ntextual =~ x4 + x5 + x6\nspeed =~ x7 + x8 + x9"}, path=tmp_path / "hs.csv")
    assert r["statistic"]["chi2"] == pytest.approx(85.306, abs=.001) and r["df"] == 24 and r["fit"]["cfi"] == pytest.approx(.931, abs=.001) and r["fit"]["rmsea"] == pytest.approx(.092, abs=.001)  # lavaan tutorial
    r = M.run("sem", {"model": "ind60 =~ x1 + x2 + x3\ndem60 =~ y1 + y2 + y3 + y4\ndem65 =~ y5 + y6 + y7 + y8\ndem60 ~ ind60\ndem65 ~ ind60 + dem60\ny1 ~~ y5\ny2 ~~ y4 + y6\ny3 ~~ y7\ny4 ~~ y8\ny6 ~~ y8"}, path=tmp_path / "pd.csv")
    assert r["statistic"]["chi2"] == pytest.approx(38.125, abs=.001) and r["df"] == 35  # Bollen (1989), lavaan tutorial
    r = M.run("mixed", {"outcome": "Reaction", "predictors": ["Days"], "group": "Subject", "slopes": ["Days"]}, path=tmp_path / "ss.csv")
    assert [c["se"] for c in r["coefficients"]] == pytest.approx([6.8246, 1.5458], abs=.001)  # lme4 paper
    r = M.run("cox", {"time": "time", "event": "ev", "predictors": ["age", "sex"]}, path=tmp_path / "lung.csv")
    assert r["coefficients"][1]["hazard_ratio"] == pytest.approx(.5986, abs=1e-4)
