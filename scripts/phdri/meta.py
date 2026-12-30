"""Meta-analysis: effect sizes, pooled estimates, heterogeneity, small-study checks and sensitivity.

The numbers follow the formulas used by R's metafor. Whether the studies should be pooled is a question for the researcher.
"""
from __future__ import annotations

import json
import math
from collections import Counter

from .common import PhdriError, clean, need, sha256, check_path, now, write_atomic

MEASURES = {
    "SMD": "m1, sd1, n1, m2, sd2, n2 (standardised mean difference, Hedges' g)", "MD": "m1, sd1, n1, m2, sd2, n2 (mean difference)",
    "OR": "events1, n1, events2, n2 (log odds ratio)", "RR": "events1, n1, events2, n2 (log risk ratio)", "RD": "events1, n1, events2, n2 (risk difference)",
    "COR": "r, n (correlation, Fisher z)", "PLO": "events, n (proportion, logit)", "GEN": "yi and vi, sei, or low and high (an effect already computed)",
}
LOG = {"OR", "RR"}


def _back(measure):
    return {"OR": math.exp, "RR": math.exp, "COR": math.tanh, "PLO": lambda v: 1 / (1 + math.exp(-v))}.get(measure)


def _f(r, k, low=None, whole=False):
    v = r.get(k)
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = math.nan
    if not math.isfinite(v) or (low is not None and v < low) or (whole and v != int(v)):
        raise PhdriError("invalid_input", f"Study '{r.get('study')}': '{k}' is missing or not possible ({r.get(k)!r}).", "Take it from the paper, or leave the study out with a reason. Do not estimate it by eye.")
    return v


def effect(r: dict, measure: str) -> tuple[float, float, bool]:
    """Effect, sampling variance, and whether 0.5 was added to a table with an empty cell."""
    if measure in ("SMD", "MD"):
        m1, m2, s1, s2, n1, n2 = _f(r, "m1"), _f(r, "m2"), _f(r, "sd1", 1e-12), _f(r, "sd2", 1e-12), _f(r, "n1", 2, True), _f(r, "n2", 2, True)
        if measure == "MD":
            return m1 - m2, s1 ** 2 / n1 + s2 ** 2 / n2, False
        v = n1 + n2 - 2
        J = math.exp(math.lgamma(v / 2) - .5 * math.log(v / 2) - math.lgamma((v - 1) / 2))
        g = J * (m1 - m2) / math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / v)
        return g, 1 / n1 + 1 / n2 + g * g / (2 * (n1 + n2)), False
    if measure in ("OR", "RR", "RD"):
        a, n1, c, n2 = _f(r, "events1", 0, True), _f(r, "n1", 1, True), _f(r, "events2", 0, True), _f(r, "n2", 1, True)
        if a > n1 or c > n2:
            raise PhdriError("invalid_input", f"Study '{r['study']}' has more events than people.")
        b, d = n1 - a, n2 - c
        if measure != "RD" and ((a == 0 and c == 0) or (b == 0 and d == 0)):
            raise PhdriError("no_information", f"Study '{r['study']}' has no events, or only events, in both groups, so a ratio cannot be formed.", "Leave it out and say so, or use RD.")
        add = .5 if 0 in (a, b, c, d) else 0
        a, b, c, d = a + add, b + add, c + add, d + add
        n1, n2 = a + b, c + d
        if measure == "OR":
            return math.log(a * d / (b * c)), 1 / a + 1 / b + 1 / c + 1 / d, bool(add)
        if measure == "RR":
            return math.log((a / n1) / (c / n2)), 1 / a - 1 / n1 + 1 / c - 1 / n2, bool(add)
        return a / n1 - c / n2, a * b / n1 ** 3 + c * d / n2 ** 3, bool(add)
    if measure == "COR":
        q, n = _f(r, "r"), _f(r, "n", 4, True)
        if abs(q) >= 1:
            raise PhdriError("invalid_input", f"Study '{r['study']}': a correlation must lie between -1 and 1.")
        return math.atanh(q), 1 / (n - 3), False
    if measure == "PLO":
        x, n = _f(r, "events", 0, True), _f(r, "n", 1, True)
        if x > n:
            raise PhdriError("invalid_input", f"Study '{r['study']}' has more events than people.")
        add = .5 if x in (0, n) else 0
        x, m = x + add, n - x + add
        return math.log(x / m), 1 / x + 1 / m, bool(add)
    y = _f(r, "yi")
    if r.get("vi") not in (None, ""):
        return y, _f(r, "vi", 1e-300), False
    if r.get("sei") not in (None, ""):
        return y, _f(r, "sei", 1e-150) ** 2, False
    lo, hi = _f(r, "low"), _f(r, "high")
    if not lo < y < hi:
        raise PhdriError("invalid_input", f"Study '{r['study']}': the estimate is not inside its interval.", "Ratios must be given on the log scale.")
    if abs((hi - y) - (y - lo)) > .1 * (hi - lo):
        raise PhdriError("invalid_input", f"Study '{r['study']}': the interval is not symmetric around the estimate.", "If this is a ratio, take logs of the estimate and both limits.")
    return y, ((hi - lo) / (2 * 1.959963984540054)) ** 2, False


# ---- Pooling

def _tau2(np, y, v, X, method):
    k, p = X.shape

    def P(t):
        w = 1 / (v + t)
        XW = X * w[:, None]
        return np.diag(w) - XW @ np.linalg.solve(X.T @ XW, XW.T)

    q = lambda t: float(y @ P(t) @ y)
    if method == "DL":
        P0 = P(0.0)
        return max(0.0, (float(y @ P0 @ y) - (k - p)) / float(np.trace(P0)))
    if method == "PM":
        return _solve(q, k - p, np)
    t = max(0.0, (float(y @ P(0.0) @ y) - (k - p)) / float(np.trace(P(0.0))))
    for _ in range(500):  # Fisher scoring for REML
        M = P(t)
        MM = M @ M
        step = (float(y @ MM @ y) - float(np.trace(M))) / float(np.trace(MM))
        while t + step < 0 and abs(step) > 1e-14:
            step /= 2
            if t < 1e-10:
                return 0.0
        t += step
        if abs(step) < 1e-10 * max(1, t):
            return max(0.0, t)
    raise PhdriError("no_convergence", "The variance between studies could not be estimated by REML.", "Use method DL or PM and say so.")


def _solve(q, target, np):
    from scipy.optimize import brentq

    if q(0.0) <= target:
        return 0.0
    hi = 1.0
    while q(hi) > target and hi < 1e12:
        hi *= 4
    return float(brentq(lambda t: q(t) - target, 0, hi, xtol=1e-12))


def pool(y, v, model="random", method="REML", hartung_knapp=True, alpha=.05, X=None, names=None) -> dict:
    np, st = need("numpy"), need("scipy.stats", "scipy")
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    X = np.ones((k, 1)) if X is None else X
    p = X.shape[1]
    w0 = 1 / v
    b0 = np.linalg.solve(X.T @ (X * w0[:, None]), X.T @ (w0 * y))
    Q = float((w0 * (y - X @ b0) ** 2).sum())
    t2 = _tau2(np, y, v, X, method) if model == "random" and k > p else 0.0
    w = 1 / (v + t2)
    C = np.linalg.inv(X.T @ (X * w[:, None]))
    b = C @ X.T @ (w * y)
    hk = hartung_knapp and model == "random" and k > p
    if hk:
        s2 = float((w * (y - X @ b) ** 2).sum()) / (k - p)
        C = C * s2
    se = np.sqrt(np.diag(C))
    dist = st.t(k - p) if hk else st.norm
    c = dist.ppf(1 - alpha / 2)
    W = np.diag(w0) - (X * w0[:, None]) @ np.linalg.solve(X.T @ (X * w0[:, None]), (X * w0[:, None]).T)
    typical = (k - p) / float(np.trace(W)) if k > p else math.nan
    out = {"k": k, "coefficients": [{"term": n, "estimate": b[i], "se": se[i], "statistic": b[i] / se[i], "p": 2 * dist.sf(abs(b[i] / se[i])), "ci": [b[i] - c * se[i], b[i] + c * se[i]]} for i, n in enumerate(names or ["pooled"])],
           "heterogeneity": {"q": Q, "df": k - p, "q_p": float(st.chi2.sf(Q, k - p)) if k > p else None, "tau2": t2 if model == "random" else None, "tau": math.sqrt(t2) if model == "random" else None, "i2": None if k <= p else (100 * t2 / (t2 + typical) if model == "random" else max(0.0, 100 * (Q - (k - p)) / Q) if Q > 0 else 0.0)}, "weights": 100 * w / w.sum(), "tests": "t (Hartung-Knapp)" if hk else "normal"}
    if model == "random" and p == 1 and k > 2:
        qt = lambda t: float(((1 / (v + t)) * (y - (y / (v + t)).sum() / (1 / (v + t)).sum()) ** 2).sum())
        ci = [_solve(qt, st.chi2.ppf(1 - alpha / 2, k - 1), np), _solve(qt, st.chi2.ppf(alpha / 2, k - 1), np)]
        h = float(st.t.ppf(1 - alpha / 2, k - 2)) * math.sqrt(t2 + se[0] ** 2)
        out["heterogeneity"] |= {"tau2_ci": ci, "i2_ci": [100 * t / (t + typical) for t in ci]}
        out["prediction_interval"] = [b[0] - h, b[0] + h]
    return out


def egger(y, v) -> dict:
    """Regression test for funnel asymmetry (weighted regression of the effect on its standard error)."""
    np, st = need("numpy"), need("scipy.stats", "scipy")
    y, s = np.asarray(y, float), np.sqrt(np.asarray(v, float))
    if np.ptp(s) == 0:
        raise PhdriError("no_variation", "All studies have the same precision, so asymmetry cannot be tested.")
    X, w = np.column_stack([np.ones_like(s), s]), 1 / s ** 2
    A = np.linalg.inv(X.T @ (X * w[:, None]))
    b = A @ X.T @ (w * y)
    n = len(y) - 2
    se = np.sqrt(np.diag(A) * (w * (y - X @ b) ** 2).sum() / n)
    return {"slope": b[1], "statistic": b[1] / se[1], "df": n, "p": 2 * st.t.sf(abs(b[1] / se[1]), n), "limit_estimate": b[0]}


def trim_fill(y, v, **kw) -> dict:
    """Duval and Tweedie's trim and fill, estimator L0, with the side chosen by the regression slope."""
    np, st = need("numpy"), need("scipy.stats", "scipy")
    y, v = np.asarray(y, float), np.asarray(v, float)
    side = "left" if egger(y, v)["slope"] >= 0 else "right"
    s = -1.0 if side == "right" else 1.0
    order = np.argsort(s * y, kind="stable")
    yi, vi, k, k0, last = (s * y)[order], v[order], len(y), 0, -1
    for _ in range(100):
        if k0 == last or k - k0 < 3:
            break
        last = k0
        b = pool(yi[:k - k0], vi[:k - k0], **kw)["coefficients"][0]["estimate"]
        c = yi - b
        r = st.rankdata(np.abs(c), method="ordinal") * np.sign(c)
        Sr = r[r > 0].sum()
        k0 = max(0, int(round((4 * Sr - k * (k + 1)) / (2 * k - 1))))
    b = pool(yi[:k - k0], vi[:k - k0], **kw)["coefficients"][0]["estimate"]
    fy, fv = np.r_[yi, 2 * b - yi[k - k0:]] if k0 else yi, np.r_[vi, vi[k - k0:]] if k0 else vi
    a = pool(s * fy, fv, **kw)["coefficients"][0]
    return {"side": side, "studies_added": k0, "adjusted": {"estimate": a["estimate"], "ci": a["ci"]}}


def _rows(path=None, rows=None):
    if path:
        from .datasets import load_data

        d = load_data(path)
        rows = [{str(k).strip(): (None if v != v else v) for k, v in r.items()} for r in d.to_dict("records")]
    if not rows or not all(isinstance(r, dict) for r in rows):
        raise PhdriError("no_data", "No studies were supplied.", "Give a CSV with one row per study. Results are never invented.")
    for i, r in enumerate(rows, 1):
        if r.get("study") in (None, ""):
            raise PhdriError("invalid_input", f"Row {i} has no 'study' name.")
        r["study"] = str(r["study"])
    return rows


def analyse(path=None, rows=None, measure="GEN", model="random", method="REML", hartung_knapp=True, subgroup=None, moderators=(), alpha=.05, out=None, allow_dependent=False) -> dict:
    """Pool the studies, describe how much they differ and test how far the result depends on single studies."""
    np, st = need("numpy"), need("scipy.stats", "scipy")
    if measure not in MEASURES:
        raise PhdriError("invalid_input", f"Unknown measure '{measure}'.", "; ".join(f"{k}: {v}" for k, v in MEASURES.items()))
    if model not in ("random", "fixed") or method not in ("REML", "DL", "PM") or not 0 < alpha < 1:
        raise PhdriError("invalid_input", "model is random or fixed, method is REML, DL or PM, and alpha lies between 0 and 1.")
    rows = _rows(path, rows)
    if len(rows) < 2:
        raise PhdriError("too_few_studies", "At least two studies are needed.")
    twice = [s for s, n in Counter(r["study"] for r in rows).items() if n > 1]
    if twice and not allow_dependent:
        raise PhdriError("dependent_effects", f"More than one effect for: {', '.join(twice[:5])}. They are not independent.",
                         "Choose one effect per study by a rule set in advance, combine them, or fit a multilevel model (metafor rma.mv). If these are different people, give each row its own name.")
    es = [effect(r, measure) for r in rows]
    y, v = np.array([e[0] for e in es]), np.array([e[1] for e in es])
    kw = dict(model=model, method=method, hartung_knapp=hartung_knapp, alpha=alpha)
    main, back, k = pool(y, v, **kw), _back(measure), len(rows)
    show = lambda c: {**c, **({"back_transformed": {"estimate": back(c["estimate"]), "ci": [back(x) for x in c["ci"]]}} if back else {})}
    z = st.norm.ppf(1 - alpha / 2)
    studies = [{"study": r["study"], "estimate": a, "variance": b, "ci": [a - z * math.sqrt(b), a + z * math.sqrt(b)], "weight_pct": w, **({"back_transformed": [back(a), back(a - z * math.sqrt(b)), back(a + z * math.sqrt(b))]} if back else {}), **({"half_added": True} if e[2] else {})}
               for r, a, b, w, e in zip(rows, y, v, main["weights"], es)]
    c = main["coefficients"][0]
    res = {"measure": measure, "scale": "log" if measure in LOG else "Fisher z" if measure == "COR" else "logit" if measure == "PLO" else "as given", "model": model, "tau2_method": method if model == "random" else None, "tests": main["tests"], "k": k,
           "pooled": show({x: c[x] for x in ("estimate", "se", "statistic", "p", "ci")}), "heterogeneity": main["heterogeneity"], "studies": studies}
    if "prediction_interval" in main:
        pi = main["prediction_interval"]
        res["prediction_interval"] = {"interval": pi, "note": "Where the true effect of a new, similar study may lie.", **({"back_transformed": [back(x) for x in pi]} if back else {})}
    other = pool(y, v, model="fixed", alpha=alpha)["coefficients"][0] if model == "random" else pool(y, v, model="random", method=method, hartung_knapp=hartung_knapp, alpha=alpha)["coefficients"][0]
    res["sensitivity"] = {"other_model": {"model": "fixed" if model == "random" else "random", "estimate": other["estimate"], "ci": other["ci"]}}
    if k >= 3:
        loo = []
        for i in range(k):
            m = pool(np.delete(y, i), np.delete(v, i), **kw)
            q = m["coefficients"][0]
            loo.append({"without": rows[i]["study"], "estimate": q["estimate"], "ci": q["ci"], "p": q["p"], "i2": m["heterogeneity"]["i2"]})
        sig = c["p"] < alpha
        res["sensitivity"] |= {"leave_one_out": loo, "decides_alone": [q["without"] for q in loo if (q["p"] < alpha) != sig]}
    adv = []
    if k >= 3 and np.ptp(v) > 0:
        res["small_study_effects"] = {"egger": egger(y, v), "trim_and_fill": trim_fill(y, v, **kw), "note": "Asymmetry can come from unpublished studies, but also from real differences between small and large studies, or chance."}
        if k < 10:
            adv.append(f"With {k} studies, tests for funnel asymmetry have too little power to be informative (ten or more are usually advised).")
        if measure in ("OR", "SMD"):
            adv.append("For this measure Egger's test can give false alarms, because the effect and its standard error are linked.")
    if subgroup:
        g = [r.get(subgroup) for r in rows]
        if any(x in (None, "") for x in g):
            raise PhdriError("invalid_input", f"'{subgroup}' is empty for some studies.")
        g = [str(x) for x in g]
        parts, lv = {}, sorted(set(g))
        if len(lv) < 2:
            raise PhdriError("wrong_groups", f"'{subgroup}' has only one value.")
        for q in lv:
            ix = [i for i, x in enumerate(g) if x == q]
            m = pool(y[ix], v[ix], **kw)
            parts[q] = {"k": len(ix), **show({x: m["coefficients"][0][x] for x in ("estimate", "ci", "p")}), "tau2": m["heterogeneity"]["tau2"], "i2": m["heterogeneity"]["i2"]}
        X = np.column_stack([np.ones(k), *([float(x == q) for x in g] for q in lv[1:])])
        t2 = _tau2(np, y, v, X, method) if model == "random" and k > len(lv) else 0.0
        w = 1 / (v + t2)
        C = np.linalg.inv(X.T @ (X * w[:, None]))
        b = C @ X.T @ (w * y)
        Qm = float(b[1:] @ np.linalg.solve(C[1:, 1:], b[1:]))
        res["subgroups"] = {"by": subgroup, "groups": parts, "test_between_groups": {"q": Qm, "df": len(lv) - 1, "p": st.chi2.sf(Qm, len(lv) - 1), "assumes": "one between-study variance for all groups"}}
        adv.append("Compare subgroups by the test between them, not by which of them is significant. Differences between studies are observational.")
        if min(p["k"] for p in parts.values()) < 4:
            adv.append("A subgroup has fewer than four studies; its result is fragile.")
    if moderators:
        cols = []
        for m in moderators:
            try:
                cols.append([float(r[m]) for r in rows])
            except (KeyError, TypeError, ValueError) as exc:
                raise PhdriError("not_numeric", f"Moderator '{m}' must be a number for every study.", "Use subgroup for categories.") from exc
        from .stats import dependent

        X = np.column_stack([np.ones(k), *cols])
        if k <= X.shape[1] + 1 or dependent(X):
            raise PhdriError("too_few_studies", "There are too few studies, or the moderators repeat each other.")
        m = pool(y, v, X=X, names=["Intercept", *moderators], **kw)
        t0, t1 = main["heterogeneity"]["tau2"], m["heterogeneity"]["tau2"]
        res["meta_regression"] = {"coefficients": m["coefficients"], "residual_heterogeneity": m["heterogeneity"], "r2_pct": max(0.0, 100 * (t0 - t1) / t0) if t0 else None}
        if k < 10 * len(moderators):
            adv.append("Fewer than ten studies per moderator: treat the regression as a hint only.")
    h = main["heterogeneity"]
    adv = [x for x in [f"The studies differ a lot (I2 {h['i2']:.0f}%). Explain why before relying on one average; the prediction interval says more than the pooled interval." if (h["i2"] or 0) >= 50 else None,
                       f"Leaving out {', '.join(res['sensitivity']['decides_alone'][:4])} changes whether the result is significant." if res["sensitivity"].get("decides_alone") else None,
                       "0.5 was added to studies with an empty cell." if any(e[2] for e in es) else None,
                       "Some studies give more than one effect and were treated as independent, so the interval is too narrow." if twice else None] if x] + adv
    res["advice"] = [*adv, "Pooling is sound only if the studies ask the same question. Report risk of bias for each study.", "I2 is the share of variation beyond chance, not the size of the differences. Tau is on the scale of the effect."]
    res["provenance"] = {"computed_at": now(), **({"dataset": check_path(path).name, "dataset_sha256": sha256(check_path(path))} if path else {}), "numpy": np.__version__}
    res = clean(res)
    if out:
        res["file"] = str(write_atomic(out, json.dumps(res, indent=2, ensure_ascii=False)))
    return res


def figures(result: dict, out) -> dict:
    """Forest and funnel plot from a saved analysis."""
    if not isinstance(result, dict) or not {"studies", "pooled", "k"} <= set(result):
        raise PhdriError("invalid_input", "Give the saved output of meta run (--out).")
    mpl = need("matplotlib")
    mpl.use("Agg", force=False)
    from matplotlib.figure import Figure

    d = check_path(out, must_exist=False)
    d.mkdir(parents=True, exist_ok=True)
    files = [d / "forest.png", d / "forest.pdf", d / "funnel.png", d / "funnel.pdf"]
    if any(f.exists() for f in files):
        raise PhdriError("would_overwrite", f"'{d.name}' already holds these figures.", "Choose a new folder.")
    S, P, meas, ink, grey, blue = result["studies"], result["pooled"], result["measure"], "#0b0b0b", "#52514e", "#2a78d6"
    back = _back(meas) or float
    name = {"SMD": "Standardised mean difference (Hedges' g)", "MD": "Mean difference", "OR": "Odds ratio (log scale)", "RR": "Risk ratio (log scale)", "RD": "Risk difference", "COR": "Correlation (Fisher z scale)", "PLO": "Proportion (logit scale)", "GEN": "Effect"}[meas]
    k, pi = len(S), result.get("prediction_interval")
    n = k + (2 if pi else 1)
    fig = Figure(figsize=(7.5, 1.5 + .3 * n), dpi=200, facecolor="white")
    ax = fig.add_axes([.30, .75 / (1.5 + .3 * n), .40, 1 - 1.25 / (1.5 + .3 * n)])
    wmax = max(s["weight_pct"] for s in S)
    put = lambda yy, t, bold=False: ax.annotate(t, (1.03, yy), xycoords=("axes fraction", "data"), va="center", fontsize=7.5, color=ink, fontweight="bold" if bold else "normal", annotation_clip=False)
    three = lambda e, lo, hi: f"{back(e):.2f} [{back(lo):.2f}, {back(hi):.2f}]"
    for i, s in enumerate(S):
        yy = n - 1 - i
        ax.plot(s["ci"], [yy, yy], color=blue, linewidth=1.4, zorder=2)
        ax.scatter([s["estimate"]], [yy], s=14 + 70 * s["weight_pct"] / wmax, marker="s", color=blue, zorder=3, edgecolors="white", linewidths=.6)
        put(yy, f"{three(s['estimate'], *s['ci'])}   {s['weight_pct']:.1f}%")
    base = 1 if pi else 0
    e, (lo, hi) = P["estimate"], P["ci"]
    ax.fill([lo, e, hi, e], [base, base + .28, base, base - .28], color=ink, zorder=3)
    put(base, three(e, lo, hi), True)
    labels = [s["study"][:38] for s in S] + [f"Pooled, {result['model']} effects"]
    if pi:
        ax.plot(pi["interval"], [0, 0], color=grey, linewidth=3, solid_capstyle="butt")
        put(0, f"[{back(pi['interval'][0]):.2f}, {back(pi['interval'][1]):.2f}]")
        labels.append("Prediction interval")
    if meas != "PLO":
        ax.axvline(0, color=grey, linewidth=1)
    ax.axvline(e, color=ink, linewidth=.8, linestyle=(0, (4, 4)), zorder=1)
    ax.set_yticks(range(n - 1, -1, -1), labels, fontsize=8)
    ax.set_ylim(-.7, n - .3)
    if _back(meas):
        lim = ax.get_xlim()
        opts = [.01, .02, .05, .1, .2, .5, 1, 2, 5, 10, 20, 50, 100] if meas in LOG else [-.95, -.9, -.8, -.6, -.4, -.2, 0, .2, .4, .6, .8, .9, .95] if meas == "COR" else [.01, .05, .1, .25, .5, .75, .9, .95, .99]
        fwd = math.log if meas in LOG else math.atanh if meas == "COR" else lambda q: math.log(q / (1 - q))
        tk = [q for q in opts if lim[0] <= fwd(q) <= lim[1]]
        if len(tk) >= 2:
            ax.set_xticks([fwd(q) for q in tk], [f"{q:g}" for q in tk])
            ax.set_xlim(lim)
    ax.set_xlabel(name, fontsize=8.5)
    h = result["heterogeneity"]
    fig.text(.02, .02, f"k = {k}; I2 = {h['i2']:.0f}%" + (f"; tau2 = {h['tau2']:.3f}" if h.get("tau2") is not None else "") + f"; Q = {h['q']:.1f}, df = {h['df']}", fontsize=7.5, color=grey)
    fig.text(.715, 1 - .32 / (1.5 + .3 * n), "Estimate [95% interval]   Weight" if result.get("alpha", .05) == .05 else "Estimate [interval]   Weight", fontsize=7.5, color=grey)
    f2 = Figure(figsize=(5, 4), dpi=200, facecolor="white")
    bx = f2.add_axes([.14, .14, .82, .8])
    se = [math.sqrt(s["variance"]) for s in S]
    top = max(se) * 1.08
    centre = result["sensitivity"]["other_model"]["estimate"] if result["model"] == "random" else e
    bx.plot([centre - 1.96 * top, centre, centre + 1.96 * top], [top, 0, top], color=grey, linewidth=1, linestyle=(0, (4, 4)))
    bx.axvline(centre, color=grey, linewidth=1)
    bx.scatter([s["estimate"] for s in S], se, s=34, color=blue, edgecolors="white", linewidths=.8, zorder=3)
    bx.set_ylim(top, 0)
    bx.set_xlabel(name.split(" (")[0] + (f" ({result['scale']} scale)" if result["scale"] != "as given" else ""), fontsize=8.5)
    bx.set_ylabel("Standard error", fontsize=8.5)
    for a in (ax, bx):
        a.spines[["top", "right"]].set_visible(False)
        a.tick_params(labelsize=8, colors=ink)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    for f in files:
        (fig if f.stem == "forest" else f2).savefig(f)
    return {"files": [str(f) for f in files], "captions": {"forest": f"Forest plot of {k} studies. Squares are sized by weight; the diamond is the pooled estimate with its interval." + (" The grey bar is the prediction interval." if pi else ""),
                                                         "funnel": "Funnel plot. Dashed lines mark where 95% of studies would fall around the fixed-effect estimate if they differed by chance alone."}}


def r_code(measure, dataset="studies.csv", method="REML", model="random", hartung_knapp=True) -> str:
    args = {"SMD": "m1i = m1, sd1i = sd1, n1i = n1, m2i = m2, sd2i = sd2, n2i = n2", "MD": "m1i = m1, sd1i = sd1, n1i = n1, m2i = m2, sd2i = sd2, n2i = n2", "COR": "ri = r, ni = n", "PLO": "xi = events, ni = n"}
    e = args.get(measure, "ai = events1, n1i = n1, ci = events2, n2i = n2")
    esc = "" if measure == "GEN" else f'd <- escalc(measure = "{"ZCOR" if measure == "COR" else measure}", {e}, data = d)\n'
    knha = ', test = "knha"' if hartung_knapp and model == "random" else ""
    return (f"library(metafor)\nd <- read.csv({json.dumps(dataset)})\n{esc}m <- rma(yi, vi, data = d, method = \"{method if model == 'random' else 'FE'}\"{knha})\n"
            "print(m, digits = 6); print(confint(m)); print(predict(m)); print(leave1out(m)); print(regtest(m, model = \"lm\")); print(trimfill(m)); forest(m); funnel(m)")
