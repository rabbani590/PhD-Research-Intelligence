"""Models beyond the basic tests: multilevel, survival, mediation, moderation, reliability, factor, SEM, Bayesian and time series.

One entry point, run(). Every model states its method, checks what can be checked and says what cannot be concluded.
"""
from __future__ import annotations

import inspect
import math
import warnings
from types import SimpleNamespace

from .common import PhdriError, clean, need
from .datasets import load_data, provenance
from .stats import _cols, _design, _exp, _np, _numeric, _shapiro, apa_p, dependent

MODELS = {
    "mixed": "outcome, predictors[], group, slopes[] (optional), reml (default true)",
    "kaplan_meier": "time, event, group (optional), at[] (optional times)",
    "cox": "time, event, predictors[]",
    "mediation": "x, mediators[], y, covariates[] (optional), boot, seed",
    "moderation": "x, moderator, y, covariates[] (optional)",
    "reliability": "items[], reverse[] (optional), boot, seed",
    "icc": "raters[] (one column per rater)",
    "efa": "items[], factors (optional), rotation (oblimin, varimax, none), seed",
    "sem": "model (text such as 'f =~ a + b + c')",
    "arima": "y, order [p,d,q], time (optional), seasonal [P,D,Q,s] (optional), horizon, holdout",
    "stationarity": "y, time (optional)",
    "bayes_t": "outcome, group or x, y; scale (default 0.707)",
    "bayes_proportion": "outcome, group (optional), success, prior [a, b], seed",
    "bayes_regression": "outcome, predictors[], prior_scale (default 1)",
}


def _coef(term, b, se, z, p, ci, **kw):
    return {"term": term, "b": float(b), "se": float(se), "z": float(z), "p": float(p), "ci": [float(ci[0]), float(ci[1])], **kw}


# ---- Multilevel

def _fit_mixed(np, model, reml=True):
    """Fit with several optimisers and keep the best likelihood. One alone can stop at a zero variance and still report success, with an infinite likelihood."""
    best, last = None, None
    for method in ("lbfgs", "bfgs", "powell", "nm"):
        if method == "nm" and best is not None:
            break
        try:
            m = model().fit(reml=reml, method=[method])
            sound = m.converged and math.isfinite(m.llf) and bool(np.isfinite(np.asarray(m.bse_fe)).all())
            if sound and (best is None or m.llf > best.llf + 1e-6):
                best = m
        except (np.linalg.LinAlgError, ValueError) as exc:
            last = exc
    if best is None:
        raise PhdriError("no_convergence", "The estimation did not converge, so no result is given.", "Remove random slopes or redundant predictors, or centre and scale the predictors.") from last
    return best


def _fixed_se(np, m, cov):
    """Standard errors from the generalised least squares formula, as lme4 and textbooks give them. Those of statsmodels are a few per cent larger in small samples."""
    info = 0
    for X, Z in zip(m.model.exog_li, m.model.exog_re_li):
        info = info + X.T @ np.linalg.solve(m.scale * np.eye(len(X)) + Z @ cov @ Z.T, X)
    return np.sqrt(np.diag(np.linalg.inv(info)))


def mixed(df, outcome, predictors, group, slopes=(), reml=True, alpha=.05):
    """Linear mixed model with a random intercept per group, and random slopes when asked for."""
    np, pd, st = _np()
    smf = need("statsmodels.formula.api", "statsmodels")
    slopes = [slopes] if isinstance(slopes, str) else list(slopes)
    loose = [s for s in slopes if s not in predictors]
    if loose:
        raise PhdriError("invalid_input", f"Random slope(s) {loose} must also be predictors.")
    if group in predictors or group == outcome:
        raise PhdriError("invalid_input", "The grouping column cannot also be the outcome or a predictor.")
    d = _cols(df, outcome, *predictors, group)
    _numeric(d, outcome, *slopes)
    sizes = d.groupby(group).size()
    if len(sizes) < 5:
        raise PhdriError("too_few_groups", f"'{group}' has {len(sizes)} groups; the variance between groups cannot be estimated.", "Enter the group as an ordinary predictor in linear_regression.")
    if sizes.max() < 2:
        raise PhdriError("too_few_cases", "Every group has a single row, so there is nothing to separate within groups.")
    r, f, label = _design(d[[outcome, *predictors]], outcome, predictors)
    r["grp"] = d[group].to_numpy()
    re_f = "1" + "".join(f" + v{predictors.index(s) + 1}" for s in slopes)
    notes = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = _fit_mixed(np, lambda: smf.mixedlm(f, r, groups="grp", re_formula=re_f), reml)
        try:
            null = _fit_mixed(np, lambda: smf.mixedlm("v0 ~ 1", r, groups="grp"))
        except PhdriError:  # only the ICC needs it
            null = None
            notes.append("The model without predictors could not be fitted, so its ICC is not given. Its variance between groups is probably zero.")
    rc = np.asarray(m.cov_re)
    sdr = np.sqrt(np.clip(np.diag(rc), 0, None))
    if (sdr ** 2 < 1e-4 * m.scale).any() and len(slopes) == 0 or (len(slopes) and (sdr.min() == 0 or np.linalg.eigvalsh(rc / np.outer(sdr, sdr))[0] < 1e-3)):
        notes.append("A random effect is estimated at or near zero (singular fit). Simplify the random part.")
    names, cov = m.model.exog_names, np.asarray(m.cov_re)
    b, se = np.asarray(m.fe_params), _fixed_se(np, m, cov)
    z = b / se
    pz, half = 2 * st.norm.sf(np.abs(z)), st.norm.ppf(1 - alpha / 2) * se
    ci = np.column_stack([b - half, b + half])
    v0, s2 = (float(np.asarray(null.cov_re)[0, 0]), float(null.scale)) if null is not None else (None, None)
    X, Z = m.model.exog, m.model.exog_re
    fixed = float(np.var(X @ np.asarray(m.fe_params)))
    rand = float(np.mean(np.einsum("ij,jk,ik->i", Z, cov, Z)))
    total = fixed + rand + m.scale
    sd = np.sqrt(np.clip(np.diag(cov), 0, None))
    rn = ["Intercept", *slopes]
    try:
        resid = np.asarray(m.resid)
    except (ValueError, np.linalg.LinAlgError):  # no variance between groups: nothing to subtract beyond the fixed part
        resid = np.asarray(m.model.endog) - X @ np.asarray(m.fe_params)
    if len(sizes) < 20:
        notes.append(f"Only {len(sizes)} groups: normal-based p-values are too small. Use Satterthwaite or Kenward-Roger degrees of freedom in R (lmerTest).")
    return {"test": f"Linear mixed model ({'REML' if reml else 'ML'})", "coefficients": [_coef(label(n), b[i], se[i], z[i], pz[i], ci[i]) for i, n in enumerate(names)],
            "random_effects": {"variance": {n: float(cov[i, i]) for i, n in enumerate(rn)}, "sd": {n: float(s) for n, s in zip(rn, sd)}, "residual_variance": float(m.scale),
                               "correlations": [{"between": [rn[i], rn[j]], "r": float(cov[i, j] / (sd[i] * sd[j]))} for i in range(len(rn)) for j in range(i) if sd[i] * sd[j] > 0]},
            "icc_without_predictors": None if v0 is None else v0 / (v0 + s2), "effect_size": {"r2_marginal": fixed / total, "r2_conditional": (fixed + rand) / total}, "log_likelihood": float(m.llf),
            "n": len(d), "groups": len(sizes), "group_sizes": {"min": int(sizes.min()), "median": float(sizes.median()), "max": int(sizes.max())}, "assumptions": [{"on": "residuals", **_shapiro(resid)}],
            "advice": [*notes, "p-values and intervals use the normal distribution, not adjusted degrees of freedom.", "Models with different predictors can be compared by likelihood only when fitted with ML (reml: false)."]}


# ---- Survival

def _surv(df, time, event, *others):
    np, pd, _ = _np()
    d = _cols(df, time, event, *others)
    _numeric(d, time)
    if (d[time] < 0).any():
        raise PhdriError("invalid_input", f"'{time}' has negative times.")
    ev = d[event]
    if pd.api.types.is_bool_dtype(ev):
        ev = ev.astype(int)
    if not set(ev.unique()) <= {0, 1}:
        raise PhdriError("invalid_input", f"'{event}' must be 1 for the event and 0 for censored; found {sorted(map(str, ev.unique()))[:5]}.", "Recode it and record the recoding.")
    if ev.sum() == 0:
        raise PhdriError("no_events", "No event occurred, so survival cannot be modelled.")
    return d.assign(**{event: ev.astype(int)})


def kaplan_meier(df, time, event, group=None, at=(), alpha=.05):
    """Survival curves with log-log intervals, medians and a log-rank test."""
    np, pd, st = _np()
    d = _surv(df, time, event, group)
    z = st.norm.ppf(1 - alpha / 2)

    def curve(x):
        t, S, V, rows = np.sort(x.loc[x[event] == 1, time].unique()), 1.0, 0.0, []
        for ti in t:
            n, e = int((x[time] >= ti).sum()), int(((x[time] == ti) & (x[event] == 1)).sum())
            S *= 1 - e / n
            V = V + e / (n * (n - e)) if n > e else math.nan
            lo = hi = math.nan
            if 0 < S < 1:
                w = z * math.sqrt(V) / math.log(S)
                lo, hi = S ** math.exp(-w), S ** math.exp(w)
            rows.append({"time": float(ti), "at_risk": n, "events": e, "survival": S, "ci": [lo, hi]})
        first = lambda get: next((r["time"] for r in rows if get(r) <= .5), None)
        look = lambda q: next((r for r in reversed(rows) if r["time"] <= q), {"survival": 1.0, "ci": [None, None]})
        end = float(x[time].max())
        return {"n": len(x), "events": int(x[event].sum()), "median": first(lambda r: r["survival"]), "median_ci": [first(lambda r: r["ci"][0]), first(lambda r: r["ci"][1])], "last_time": end,
                "at": [{"time": q, "survival": look(q)["survival"] if q <= end else None, "ci": look(q)["ci"] if q <= end else None} for q in at], "table": rows}

    groups = {str(k): x for k, x in d.groupby(group, sort=True)} if group else {"all": d}
    out = {"test": "Kaplan-Meier survival estimate", "curves": {k: curve(x) for k, x in groups.items()}, "n": len(d), "assumptions": [],
           "advice": ["Censoring must be unrelated to the risk of the event. Check why people left the study.", "A median that is null was not reached in the data."]}
    if len(groups) > 1:
        ks, ts = list(groups), np.sort(d.loc[d[event] == 1, time].unique())
        O, E, V = np.zeros(len(ks)), np.zeros(len(ks)), np.zeros((len(ks), len(ks)))
        for t in ts:
            n = np.array([(groups[k][time] >= t).sum() for k in ks], float)
            o = np.array([((groups[k][time] == t) & (groups[k][event] == 1)).sum() for k in ks], float)
            N, D = n.sum(), o.sum()
            O, E = O + o, E + D * n / N
            if N > 1:
                V += D * (N - D) / (N - 1) * (np.diag(n / N) - np.outer(n, n) / N ** 2)
        x = float((O - E)[:-1] @ np.linalg.pinv(V[:-1, :-1]) @ (O - E)[:-1])
        out |= {"test": "Kaplan-Meier estimate with log-rank test", "statistic": {"chi2": x}, "df": len(ks) - 1, "p": float(st.chi2.sf(x, len(ks) - 1)), "observed_expected": {k: [float(o), float(e)] for k, o, e in zip(ks, O, E)}}
        out["advice"].append("The log-rank test has little power when the curves cross.")
    return out


def cox(df, time, event, predictors, alpha=.05):
    """Cox proportional hazards regression with Efron ties and a check of proportionality."""
    np, pd, st = _np()
    sm, patsy = need("statsmodels.api", "statsmodels"), need("patsy")
    d = _surv(df, time, event, *predictors).sort_values(time)
    r, f, label = _design(d[[time, *predictors]], time, predictors)
    X = patsy.dmatrix(f.split("~")[1], r, return_type="dataframe").drop(columns="Intercept")
    if dependent(X):
        raise PhdriError("collinear", "Some predictors are exact combinations of others.", "Remove redundant predictors.")
    unit = X.std(ddof=1).to_numpy()
    if (unit == 0).any():
        raise PhdriError("no_variation", "A predictor does not vary.")
    X = X / unit
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # the size of the estimates is checked below
            m = sm.PHReg(d[time].to_numpy(float), X, status=d[event].to_numpy(), ties="efron").fit(disp=0)
    except (np.linalg.LinAlgError, ValueError) as exc:
        raise PhdriError("no_convergence", "The model could not be fitted.", "A predictor may separate events from non-events.") from exc
    if not np.isfinite(m.bse).all() or np.abs(m.params).max() > 8:  # per standard deviation
        raise PhdriError("separation", "A predictor separates events from non-events, so its hazard ratio is not finite.", "Use penalised Cox regression in R (coxphf), or merge levels.")
    ci, ev, b, se = m.conf_int(alpha) / unit[:, None], int(d[event].sum()), m.params / unit, m.bse / unit
    sch, checks = np.asarray(m.schoenfeld_residuals), []
    rank = st.rankdata(d[time].to_numpy())
    for i, n in enumerate(X.columns):
        ok = np.isfinite(sch[:, i]) & (d[event].to_numpy() == 1)
        if ok.sum() > 3 and np.ptp(sch[ok, i]) > 0:
            c = st.spearmanr(rank[ok], sch[ok, i])
            checks.append({"test": "Schoenfeld residuals against ranked time", "term": label(n), "rho": c.statistic, "p": c.pvalue})
    bad = [c["term"] for c in checks if c["p"] < .05]
    epp = ev / X.shape[1]
    return {"test": "Cox proportional hazards regression (Efron ties)", "coefficients": [_coef(label(n), b[i], se[i], m.tvalues[i], m.pvalues[i], ci[i], hazard_ratio=_exp(b[i]), hr_ci=[_exp(v) for v in ci[i]]) for i, n in enumerate(X.columns)],
            "log_partial_likelihood": float(m.llf), "n": len(d), "events": ev, "events_per_parameter": epp, "assumptions": checks,
            "advice": ([f"The effect of {', '.join(bad)} seems to change over time, so one hazard ratio does not describe it."] if bad else []) + (["Fewer than 10 events per parameter: estimates may be unstable."] if epp < 10 else []) +
                      ["A hazard ratio is not a risk ratio.", "The proportionality check is approximate. R's cox.zph gives the standard test."]}


# ---- Paths

def _ols(np, y, X):
    s = np.abs(X).max(0)
    s[s == 0] = 1  # a rare category can be missing in one bootstrap sample
    b, *_ = np.linalg.lstsq(X / s, y, rcond=None)
    return (b.T / s).T


def _lm(sm, y, X):
    """Least squares on columns of one size, given back in the original units."""
    s = abs(X).max(0)
    m = sm.OLS(y, X / s).fit()
    return SimpleNamespace(params=m.params / s, bse=m.bse / s, tvalues=m.tvalues, pvalues=m.pvalues, conf_int=lambda a: m.conf_int(a) / s[:, None], cov_params=lambda: m.cov_params() / s[:, None] / s, resid=m.resid, rsquared=m.rsquared, df_resid=m.df_resid)


def mediation(df, x, mediators, y, covariates=(), boot=5000, seed=0, alpha=.05):
    """Direct and indirect effects from ordinary regressions, with percentile bootstrap intervals. Several mediators act in parallel."""
    np, pd, st = _np()
    sm = need("statsmodels.api", "statsmodels")
    mediators = [mediators] if isinstance(mediators, str) else list(mediators)
    names = [x, *mediators, y, *covariates]
    if len(set(names)) < len(names) or not mediators:
        raise PhdriError("invalid_input", "x, y, each mediator and each covariate must be different columns.")
    d = _cols(df, *names)
    _numeric(d, *names)
    n, k = len(d), len(mediators)
    if n < 20 + 3 * len(names):
        raise PhdriError("too_few_cases", f"{n} complete rows are too few for this model.")
    if not 500 <= boot <= 50000:
        raise PhdriError("invalid_input", "boot must be between 500 and 50000.")
    A = d.to_numpy(float)
    if (np.ptp(A, axis=0) == 0).any():
        raise PhdriError("no_variation", "One of the variables does not vary.")
    C = A[:, k + 2:]
    one = np.ones((n, 1))
    X1, X2, M, Y = np.hstack([one, A[:, :1], C]), np.hstack([one, A[:, :1 + k], C]), A[:, 1:k + 1], A[:, k + 1]
    if dependent(X2):
        raise PhdriError("collinear", "Some variables are exact combinations of others.")

    def est(i):
        a = _ols(np, M[i], X1[i])[1]
        b = _ols(np, Y[i], X2[i])
        return np.r_[a * b[2:2 + k], (a * b[2:2 + k]).sum(), b[1]]

    e, rng = est(np.arange(n)), np.random.default_rng(seed)
    B = np.array([est(rng.integers(0, n, n)) for _ in range(boot)])
    lo, hi = np.percentile(B, [100 * alpha / 2, 100 * (1 - alpha / 2)], axis=0)
    ci = lambda i: [lo[i], hi[i]]

    def path(out, X, j, nm):
        m = _lm(sm, out, X)
        return _coef(nm, m.params[j], m.bse[j], m.tvalues[j], m.pvalues[j], m.conf_int(alpha)[j])

    return {"test": "Mediation (ordinary regressions, percentile bootstrap)", "paths": [path(M[:, i], X1, 1, f"{x} to {q}") for i, q in enumerate(mediators)] + [path(Y, X2, 2 + i, f"{q} to {y}, given {x}") for i, q in enumerate(mediators)] +
            [path(Y, X2, 1, f"{x} to {y}, direct"), path(Y, X1, 1, f"{x} to {y}, total")],
            "indirect": [{"through": q, "estimate": e[i], "ci": ci(i)} for i, q in enumerate(mediators)], "indirect_total": {"estimate": e[k], "ci": ci(k)}, "direct": {"estimate": e[k + 1], "ci": ci(k + 1)}, "bootstrap_samples": boot, "seed": seed, "n": n, "assumptions": [],
            "advice": ["Mediation is a causal claim. It needs x before the mediator and the mediator before y, and no unmeasured cause shared by them. A regression cannot show this.",
                       "With all variables measured at one time, the reversed model fits as well. Call the result 'consistent with mediation'.", "The ratio of indirect to total effect is unstable and is not given."]}


def moderation(df, x, moderator, y, covariates=(), alpha=.05):
    """Interaction with simple slopes and, for a numeric moderator, the values at which the slope becomes significant."""
    np, pd, st = _np()
    sm = need("statsmodels.api", "statsmodels")
    d = _cols(df, x, moderator, y, *covariates)
    _numeric(d, x, y, *covariates)
    two = d[moderator].nunique() == 2
    if d[moderator].nunique() < 2:
        raise PhdriError("no_variation", f"'{moderator}' does not vary.")
    if two:
        lv = sorted(d[moderator].unique(), key=str)
        w, points = (d[moderator] == lv[1]).to_numpy(float), [(f"{moderator} = {lv[0]}", 0.0), (f"{moderator} = {lv[1]}", 1.0)]
        mw = 0.0
    else:
        _numeric(d, moderator)
        w = d[moderator].to_numpy(float)
        mw, s = w.mean(), w.std(ddof=1)
        w = w - mw
        points = [(f"{moderator} = {mw + q * s:.4g} ({t})", q * s) for q, t in ((-1, "mean - 1 SD"), (0, "mean"), (1, "mean + 1 SD"))]
    xc = d[x].to_numpy(float) - d[x].mean()
    X = np.column_stack([np.ones(len(d)), xc, w, xc * w, *(d[c].to_numpy(float) for c in covariates)])
    if len(d) <= X.shape[1] + 1:
        raise PhdriError("too_few_cases", "There are not enough cases for this model.")
    if dependent(X):
        raise PhdriError("collinear", "Some terms are exact combinations of others.")
    m, m0 = _lm(sm, d[y].to_numpy(float), X), _lm(sm, d[y].to_numpy(float), np.delete(X, 3, 1))
    V, b, t = m.cov_params(), m.params, st.t.ppf(1 - alpha / 2, m.df_resid)
    names = ["Intercept", f"{x} (centred)", moderator + ("" if two else " (centred)"), f"{x} x {moderator}", *covariates]
    slopes = []
    for nm, q in points:
        s, se = b[1] + b[3] * q, math.sqrt(V[1, 1] + 2 * q * V[1, 3] + q * q * V[3, 3])
        slopes.append({"at": nm, "slope": s, "se": se, "p": 2 * st.t.sf(abs(s / se), m.df_resid), "ci": [s - t * se, s + t * se]})
    jn = None
    if not two:
        a_, b_, c_ = b[3] ** 2 - t * t * V[3, 3], 2 * (b[1] * b[3] - t * t * V[1, 3]), b[1] ** 2 - t * t * V[1, 1]
        disc = b_ * b_ - 4 * a_ * c_
        roots = sorted(((-b_ + s * math.sqrt(disc)) / (2 * a_) + mw) for s in (-1, 1)) if disc >= 0 and a_ else []
        rng = [float(d[moderator].min()), float(d[moderator].max())]
        jn = {"limits": [v for v in roots if rng[0] <= v <= rng[1]], "observed_range": rng, "note": "Moderator values, inside the observed range, at which the slope changes between significant and not significant."}
    return {"test": "Moderation (linear regression with interaction)", "coefficients": [_coef(n, m.params[i], m.bse[i], m.tvalues[i], m.pvalues[i], m.conf_int(alpha)[i]) for i, n in enumerate(names)],
            "simple_slopes": slopes, "johnson_neyman": jn, "r_squared": m.rsquared, "effect_size": {"r_squared_change": m.rsquared - m0.rsquared}, "n": len(d), "df": m.df_resid, "assumptions": [{"on": "residuals", **_shapiro(m.resid)}],
            "advice": ["Judge moderation by the interaction term, not by one slope being significant and another not.", "Studies planned for a main effect usually have too little power for an interaction."]}


# ---- Reliability

def _alpha(np, X):
    k = X.shape[1]
    return k / (k - 1) * (1 - X.var(axis=0, ddof=1).sum() / X.sum(axis=1).var(ddof=1))


def reliability(df, items, reverse=(), boot=2000, seed=0, alpha=.05):
    """Cronbach's alpha and McDonald's omega total for one scale, with item statistics."""
    np, pd, st = _np()
    from .latent import ml_factor

    if len(items) < 2:
        raise PhdriError("invalid_input", "A scale needs at least two items.")
    wrong = [r for r in reverse if r not in items]
    if wrong:
        raise PhdriError("unknown_column", f"Reversed item(s) {wrong} are not in the scale.")
    d = _cols(df, *items)
    _numeric(d, *items)
    X = d.to_numpy(float)
    if len(X) < 10:
        raise PhdriError("too_few_cases", "At least 10 complete rows are needed.")
    if (X.std(axis=0) == 0).any():
        raise PhdriError("no_variation", "An item has the same answer in every row.")
    for r in reverse:
        j = items.index(r)
        X[:, j] = X[:, j].min() + X[:, j].max() - X[:, j]
    a, n, k = _alpha(np, X), *X.shape
    q = [st.f.ppf(p, n - 1, (n - 1) * (k - 1)) for p in (1 - alpha / 2, alpha / 2)]
    tot, omega, note = X.sum(axis=1), None, None
    if k >= 3:
        try:
            f = ml_factor(np.corrcoef(X.T), 1)
            L, sd = f["loadings"][:, 0], X.std(axis=0, ddof=1)
            L = L * np.sign(L.sum())
            c = (L * sd).sum() ** 2
            omega = c / (c + (f["uniqueness"] * sd ** 2).sum())
        except PhdriError as exc:
            note = exc.message
    rows = [{"item": nm, "mean": X[:, j].mean(), "sd": X[:, j].std(ddof=1), "item_rest_correlation": np.corrcoef(X[:, j], tot - X[:, j])[0, 1], "alpha_if_dropped": _alpha(np, np.delete(X, j, 1)) if k > 2 else None} for j, nm in enumerate(items)]
    neg = [r["item"] for r in rows if r["item_rest_correlation"] < 0]
    rng = np.random.default_rng(seed)
    bs = [_alpha(np, X[rng.integers(0, n, n)]) for _ in range(max(200, min(boot, 20000)))]
    return {"test": "Scale reliability", "statistic": {"alpha": a, "omega_total": omega}, "ci": [1 - (1 - a) * q[0], 1 - (1 - a) * q[1]], "ci_method": "Feldt", "bootstrap_ci": np.percentile(bs, [100 * alpha / 2, 100 * (1 - alpha / 2)]), "seed": seed,
            "items": rows, "n": n, "reversed": list(reverse), "assumptions": [], "advice": ([f"{', '.join(neg)} runs against the rest of the scale. Check whether it should be reversed."] if neg else []) + ([f"Omega was not computed: {note}"] if note else []) +
            ["Alpha does not show that the items measure one thing. Test that with a factor model.", "Reversed items use the lowest and highest answers seen; check that these are the ends of the scale.", "Dropping items to raise alpha in the same sample overstates reliability."]}


def icc(df, raters, alpha=.05):
    """Intraclass correlations for absolute agreement and consistency, single and average ratings (Shrout and Fleiss; McGraw and Wong)."""
    np, pd, st = _np()
    if len(raters) < 2:
        raise PhdriError("invalid_input", "Give at least two raters.")
    d = _cols(df, *raters)
    _numeric(d, *raters)
    X = d.to_numpy(float)
    n, k = X.shape
    if n < 5:
        raise PhdriError("too_few_cases", "At least five complete subjects are needed.")
    g = X.mean()
    msr, msc = k * ((X.mean(1) - g) ** 2).sum() / (n - 1), n * ((X.mean(0) - g) ** 2).sum() / (k - 1)
    msw = ((X - X.mean(1, keepdims=True)) ** 2).sum() / (n * (k - 1))
    mse = ((X - X.mean(1, keepdims=True) - X.mean(0) + g) ** 2).sum() / ((n - 1) * (k - 1))
    if msr == 0 or mse == 0:
        raise PhdriError("no_variation", "The ratings do not vary enough to estimate agreement.")
    F = st.f.ppf
    F1, F3, d1, d2 = msr / msw, msr / mse, n * (k - 1), (n - 1) * (k - 1)
    s = lambda f: [(f / F(1 - alpha / 2, n - 1, v) - 1) / (f / F(1 - alpha / 2, n - 1, v) + k - 1) if u else (f * F(1 - alpha / 2, v, n - 1) - 1) / (f * F(1 - alpha / 2, v, n - 1) + k - 1) for u, v in ((1, d1 if f == F1 else d2), (0, d1 if f == F1 else d2))]
    i21 = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    a, b = k * i21 / (n * (1 - i21)), 1 + k * i21 * (n - 1) / (n * (1 - i21))
    v = (a * msc + b * mse) ** 2 / ((a * msc) ** 2 / (k - 1) + (b * mse) ** 2 / d2)
    fl, fu = F(1 - alpha / 2, n - 1, v), F(1 - alpha / 2, v, n - 1)
    ci2 = [n * (msr - fl * mse) / (fl * (k * msc + (k * n - k - n) * mse) + n * msr), n * (fu * msr - mse) / (k * msc + (k * n - k - n) * mse + n * fu * msr)]
    sb = lambda r: k * r / (1 + (k - 1) * r)
    c1, c3 = s(F1), s(F3)
    r1, r3 = (msr - msw) / (msr + (k - 1) * msw), (msr - mse) / (msr + (k - 1) * mse)
    row = lambda nm, use, e, c: {"form": nm, "use_when": use, "icc": e, "ci": c}
    return {"test": "Intraclass correlation", "forms": [row("ICC(1,1)", "each subject had different raters; one rating is used", r1, c1), row("ICC(2,1)", "raters are a sample; absolute agreement; one rating is used", i21, ci2), row("ICC(3,1)", "these raters only; consistency; one rating is used", r3, c3),
                                                        row("ICC(1,k)", "as ICC(1,1), average rating is used", sb(r1), list(map(sb, c1))), row("ICC(2,k)", "as ICC(2,1), average rating is used", sb(i21), list(map(sb, ci2))), row("ICC(3,k)", "as ICC(3,1), average rating is used", sb(r3), list(map(sb, c3)))],
            "n": n, "raters": k, "assumptions": [], "advice": ["Choose the form from the design, before looking at the values, and name it in the report.", "The coefficient depends on how much the subjects differ, so it does not carry over to a more alike group."]}


# ---- Time series

def _series(df, y, time):
    np, pd, _ = _np()
    d = _cols(df, y, time)
    _numeric(d, y)
    if time:
        if d[time].duplicated().any():
            raise PhdriError("invalid_input", f"'{time}' has repeated values. Give one series at a time.")
        d = d.assign(_t=pd.to_datetime(d[time]) if not pd.api.types.is_numeric_dtype(d[time]) else d[time]).sort_values("_t")
    if len(d) < len(df):
        raise PhdriError("missing_values", "The series has gaps. Leaving rows out would change the time steps.", "Fill or model the gaps on stated grounds first.")
    v = d[y].to_numpy(float)
    if len(v) < 20:
        raise PhdriError("too_few_cases", "At least 20 time points are needed.")
    if np.ptp(v) == 0:
        raise PhdriError("no_variation", "The series does not vary.")
    if time:
        gaps = np.diff(d["_t"].to_numpy()).astype("timedelta64[s]").astype(float) if not pd.api.types.is_numeric_dtype(d["_t"]) else np.diff(d["_t"].to_numpy(float))
        if gaps.max() > 1.5 * np.median(gaps):
            raise PhdriError("irregular_series", "The time steps are not even; some periods seem to be missing.", "Fill the gaps on stated grounds, or use a method for irregular series.")
    return v


def stationarity(df, y, time=None, alpha=.05):
    """Augmented Dickey-Fuller and KPSS tests read together, with autocorrelations."""
    np, *_ = _np()
    t = need("statsmodels.tsa.stattools", "statsmodels")
    v = _series(df, y, time)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a, k = t.adfuller(v, autolag="AIC"), t.kpss(v, regression="c", nlags="auto")
    adf, kp = a[1] < alpha, k[1] < alpha
    said = "Both tests point to a stable mean." if adf and not kp else "Both tests point to a changing mean. Difference the series or model the trend." if kp and not adf else "The tests disagree or neither is clear. Look at the plot and at a trend."
    return {"test": "Stationarity (ADF and KPSS)", "adf": {"statistic": a[0], "p": a[1], "lags": a[2], "null": "the series has a unit root"}, "kpss": {"statistic": k[0], "p": k[1], "null": "the mean is stable", "p_is_limit": k[1] in (.01, .1)},
            "autocorrelation": t.acf(v, nlags=min(24, len(v) // 2 - 1))[1:], "reading": said, "n": len(v), "assumptions": [], "advice": [said, "These tests are weak in short series."]}


def arima(df, y, order, time=None, seasonal=None, horizon=0, holdout=0, alpha=.05):
    """ARIMA with a residual check. holdout compares its forecast with simply repeating the last value or season."""
    np, *_ = _np()
    A = need("statsmodels.tsa.arima.model", "statsmodels").ARIMA
    from statsmodels.stats.diagnostic import acorr_ljungbox

    v, whole = _series(df, y, time), lambda q, n: isinstance(q, (list, tuple)) and len(q) == n and all(isinstance(i, int) and 0 <= i <= 366 for i in q)
    if not whole(order, 3) or (seasonal is not None and not whole(seasonal, 4)):
        raise PhdriError("invalid_input", "order is [p, d, q] and seasonal is [P, D, Q, s], in whole numbers.")
    if not 0 <= holdout <= len(v) // 3 or not 0 <= horizon <= len(v):
        raise PhdriError("invalid_input", "holdout can be at most a third of the series, and horizon at most its length.")
    kw = dict(order=tuple(order), seasonal_order=tuple(seasonal or (0, 0, 0, 0)), trend="c" if order[1] + (seasonal or [0, 0])[1] == 0 else "n")

    def fit(s):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                m = A(s, **kw).fit(cov_type="oim")  # observed information, as in R
            except (np.linalg.LinAlgError, ValueError) as exc:
                raise PhdriError("no_convergence", f"The model could not be fitted: {str(exc)[:120]}", "Try a simpler order.") from exc
        if not m.mle_retvals.get("converged", True):
            raise PhdriError("no_convergence", "The estimation did not converge, so no result is given.", "Try a simpler order.")
        return m

    m = fit(v)
    ci, start = m.conf_int(alpha), order[1] + (seasonal[1] * seasonal[3] if seasonal else 0)
    k = sum(order[::2]) + (sum(seasonal[:3:2]) if seasonal else 0)
    lag = max(k + 1, min(10, (len(v) - start) // 5))
    lb = acorr_ljungbox(m.resid[start:], lags=[lag], model_df=k).iloc[0]
    out = {"test": f"ARIMA{tuple(order)}" + (f"{tuple(seasonal[:3])}[{seasonal[3]}]" if seasonal else ""), "coefficients": [_coef(n, m.params[i], m.bse[i], m.tvalues[i], m.pvalues[i], ci[i]) for i, n in enumerate(m.param_names)],
           "log_likelihood": float(m.llf), "aic": float(m.aic), "bic": float(m.bic), "n": len(v), "assumptions": [{"test": "Ljung-Box on residuals", "lags": lag, "statistic": lb["lb_stat"], "p": lb["lb_pvalue"]}, {"on": "residuals", **_shapiro(m.resid[start:])}], "advice": []}
    if lb["lb_pvalue"] < alpha:
        out["advice"].append("The residuals still have structure, so the order does not fit well.")
    if horizon:
        f = m.get_forecast(horizon)
        c = f.conf_int(alpha)
        out["forecast"] = [{"step": i + 1, "mean": f.predicted_mean[i], "interval": [c[i][0], c[i][1]]} for i in range(horizon)]
    if holdout:
        tr, te, s = v[:-holdout], v[-holdout:], seasonal[3] if seasonal else 1
        naive = np.array([tr[len(tr) - s + i % s] for i in range(holdout)])
        mae = lambda p: float(np.abs(te - p).mean())
        out["holdout"] = {"points": holdout, "mae_model": mae(fit(tr).forecast(holdout)), "mae_naive": mae(naive)}
        if out["holdout"]["mae_model"] >= out["holdout"]["mae_naive"]:
            out["advice"].append("On the held-out points the model does no better than repeating the last value or season.")
    out["advice"].append("Forecast intervals assume that the future behaves like the past.")
    return out


# ---- Entry point

def run(model: str, params: dict, path=None, data=None, sheet=None, alpha: float = .05) -> dict:
    """Fit a named model on a file or on inline data."""
    if model not in MODELS:
        raise PhdriError("unknown_model", f"Unknown model '{model}'.", "Available: " + "; ".join(f"{k} ({v})" for k, v in MODELS.items()))
    if not 0 < alpha < 1:
        raise PhdriError("invalid_input", "alpha must be between 0 and 1.")
    if "alpha" in params:
        raise PhdriError("invalid_input", "Give alpha as its own option, not inside params.")
    if path:
        df = load_data(path, sheet)
    elif data is not None and len(data):
        try:
            df = need("pandas").DataFrame(data)
        except ValueError as exc:
            raise PhdriError("invalid_input", f"The data columns do not line up: {exc}") from exc
    else:
        raise PhdriError("no_data", "No dataset was supplied.", "Results are never invented: give a data file or values.")
    from . import bayes, latent

    fn = globals().get(model) or getattr(latent, model, None) or getattr(bayes, model)
    try:
        inspect.signature(fn).bind(df, **params)
    except TypeError as exc:
        raise PhdriError("invalid_input", f"{model}: {exc}", f"Parameters: {MODELS[model]}") from exc
    for k in ("predictors", "items", "raters", "covariates", "slopes", "reverse"):
        if k in params and (not isinstance(params[k], list) or (k in ("predictors", "items", "raters") and not params[k])):
            raise PhdriError("invalid_input", f"'{k}' must be a list of column names.")
        if k in params and len(set(params[k])) < len(params[k]):
            raise PhdriError("invalid_input", f"'{k}' names a column twice.")
    res = fn(df, alpha=alpha, **params)
    if "p" in res:
        res["p_text"] = apa_p(res["p"])
    if res.get("n") and res["n"] < len(df):
        res["advice"].append(f"{len(df) - res['n']} row(s) with missing values were left out. This is safe only if they are missing at random.")
    res["alpha"], res["confidence_level"] = alpha, 1 - alpha
    res["provenance"] = provenance(path, df, model=model, params=params)
    return clean(res)


def r_code(model: str, params: dict, dataset: str = "data.csv") -> str:
    """R code that repeats a model with an established package."""
    import json
    import re

    if model not in MODELS:
        raise PhdriError("unknown_model", f"Unknown model '{model}'.", ", ".join(MODELS))
    P = {k: v for k, v in params.items()}
    for v in [dataset, *(x for v in P.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and v is not P.get("model"))]:
        if re.search(r"[`\"'\\\n]", v):
            raise PhdriError("invalid_input", f"Rename '{v}': quotes, backticks and backslashes cannot be used in generated code.")
    q, vec = lambda n: f"`{n}`", lambda xs: "c(" + ", ".join(json.dumps(x) for x in xs) + ")"
    try:
        plus = " + ".join(q(p) for p in P.get("predictors", []))
        num = lambda k, d: json.dumps(float(P.get(k, d)))
        if model == "mixed":
            body = f"m <- lme4::lmer({q(P['outcome'])} ~ {plus} + ({' + '.join(['1', *map(q, P.get('slopes', []))])} | {q(P['group'])}), data = d, REML = {str(bool(P.get('reml', True))).upper()}); print(summary(m))"
        elif model in ("kaplan_meier", "cox"):
            s = f"survival::Surv({q(P['time'])}, {q(P['event'])})"
            g = q(P["group"]) if P.get("group") else "1"
            body = f"library(survival); print(survfit({s} ~ {g}, data = d, conf.type = 'log-log'))" + (f"; print(survdiff({s} ~ {g}, data = d))" if P.get("group") else "") if model == "kaplan_meier" else f"library(survival); m <- coxph({s} ~ {plus}, data = d); print(summary(m)); print(cox.zph(m))"
        elif model == "mediation":
            ms = [P["mediators"]] if isinstance(P["mediators"], str) else P["mediators"]
            cv = "".join(f" + {q(c)}" for c in P.get("covariates", []))
            body = "; ".join([f"a{i} <- coef(lm({q(m)} ~ {q(P['x'])}{cv}, data = d))[2]" for i, m in enumerate(ms)] + [f"b <- coef(lm({q(P['y'])} ~ {q(P['x'])} + {' + '.join(map(q, ms))}{cv}, data = d))"] +
                             [f"cat('indirect', {json.dumps(m)}, a{i} * b[{i + 3}], '\\n')" for i, m in enumerate(ms)] + ["cat('direct', b[2], '\\n')"])
        elif model == "moderation":
            body = f"d$x_c <- as.numeric(scale(d${q(P['x'])}, scale = FALSE)); w <- d${q(P['moderator'])}; d$w_c <- if (length(unique(w)) == 2) as.numeric(factor(w)) - 1 else w - mean(w); print(summary(lm({q(P['y'])} ~ x_c * w_c{''.join(' + ' + q(c) for c in P.get('covariates', []))}, data = d)))"
        elif model == "reliability":
            keys = ", keys = c(" + ", ".join("-1" if i in P.get("reverse", []) else "1" for i in P["items"]) + ")" if P.get("reverse") else ""
            body = f"print(psych::alpha(d[, {vec(P['items'])}]{keys})$total)"
        elif model == "icc":
            body = f"print(psych::ICC(d[, {vec(P['raters'])}], lmer = FALSE)$results)"
        elif model == "efa":
            body = f"print(factanal(na.omit(d[, {vec(P['items'])}]), {int(P.get('factors') or 1)}, rotation = '{'promax' if P.get('rotation', 'oblimin') == 'oblimin' else P['rotation']}'))"
        elif model == "sem":
            if re.search(r"[\"'\\]", P["model"]):
                raise PhdriError("invalid_input", "The model text cannot contain quotes or backslashes.")
            body = f"m <- '\n{P['model']}\n'\nprint(lavaan::summary(lavaan::sem(m, data = d), fit.measures = TRUE, standardized = TRUE))"
        elif model == "arima":
            s = P.get("seasonal")
            body = f"print(arima(d${q(P['y'])}, order = c({', '.join(str(int(i)) for i in P['order'])})" + (f", seasonal = list(order = c({', '.join(str(int(i)) for i in s[:3])}), period = {int(s[3])})" if s else "") + "))"
        elif model == "stationarity":
            body = f"print(tseries::adf.test(d${q(P['y'])})); print(tseries::kpss.test(d${q(P['y'])}))"
        elif model == "bayes_t":
            a = f"x = na.omit(d[, {vec([P['x'], P['y']])}])[, 1], y = na.omit(d[, {vec([P['x'], P['y']])}])[, 2], paired = TRUE" if P.get("x") else f"formula = {q(P['outcome'])} ~ {q(P['group'])}, data = transform(d, {q(P['group'])} = factor({q(P['group'])}))"
            body = f"print(BayesFactor::ttestBF({a}, rscale = {num('scale', math.sqrt(.5))}))"
        elif model == "bayes_proportion":
            a, b = P.get("prior", [1, 1])
            body = f"s <- sum(d${q(P['outcome'])} == {json.dumps(P['success'])}); n <- nrow(d); print(qbeta(c(.025, .5, .975), {float(a)} + s, {float(b)} + n - s))"
        else:
            body = f"X <- scale(model.matrix(~ {plus}, d)[, -1, drop = FALSE]); y <- d${q(P['outcome'])}; z <- (y - mean(y)) / sd(y); k <- {num('prior_scale', 1)}; print(solve(crossprod(X) + diag(ncol(X)) / k^2, crossprod(X, z)))"
    except KeyError as exc:
        raise PhdriError("invalid_input", f"{model} needs {exc}.", f"Parameters: {MODELS[model]}") from exc
    return f"d <- read.csv({json.dumps(dataset)}, check.names = FALSE)\n{body}"
