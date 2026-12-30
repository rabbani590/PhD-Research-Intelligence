"""Statistical tests with assumption checks, effect sizes and intervals.

Every number is computed from the supplied data. Nothing here chooses an analysis because of its p-value.
"""
from __future__ import annotations

import math

from .common import PhdriError, clean, need
from .datasets import load_data, provenance

TESTS = {
    "t_one_sample": "outcome, mu", "t_independent": "outcome, group", "t_paired": "x, y", "anova_oneway": "outcome, group",
    "anova_factorial": "outcome, factors[]", "chi_square": "x, y", "fisher": "x, y", "mann_whitney": "outcome, group", "wilcoxon": "x, y",
    "kruskal": "outcome, group", "friedman": "columns[]", "pearson": "x, y", "spearman": "x, y", "linear_regression": "outcome, predictors[]",
    "logistic_regression": "outcome, predictors[]", "shapiro": "outcome", "levene": "outcome, group",
}


def _np():
    return need("numpy"), need("pandas"), need("scipy.stats", "scipy")


def _cols(df, *names):
    names = [n for n in names if n is not None]
    bad = [n for n in names if n not in df.columns]
    if bad:
        raise PhdriError("unknown_column", f"No such column(s): {bad}", f"Columns: {list(df.columns)}")
    d = df[names].dropna()
    endless = [n for n in names if need("pandas").api.types.is_float_dtype(d[n]) and need("numpy").isinf(d[n]).any()]
    if endless:
        raise PhdriError("not_finite", f"Endless values (inf) in {endless}.", "They often come from a division by zero. Correct them, or mark them as missing.")
    if len(set(names)) < len(names):
        raise PhdriError("invalid_input", "The same column is named twice.")
    return d


def _numeric(df, *names):
    pd = need("pandas")
    for n in names:
        if not pd.api.types.is_numeric_dtype(df[n]) or pd.api.types.is_bool_dtype(df[n]):
            raise PhdriError("not_numeric", f"'{n}' must be numeric for this test.", "Recode it, or choose a test for categorical data.")


def _groups(df, outcome, group, exact=None, least=2):
    d = _cols(df, outcome, group)
    _numeric(d, outcome)
    g = {str(k): v[outcome].to_numpy(float) for k, v in d.groupby(group, sort=True)}
    if exact and len(g) != exact:
        raise PhdriError("wrong_groups", f"'{group}' has {len(g)} groups; this test needs exactly {exact}.",
                         "Use anova_oneway or kruskal for three or more groups." if len(g) > exact else "Check the grouping column.")
    if len(g) < 2:
        raise PhdriError("wrong_groups", f"'{group}' has fewer than two groups.")
    small = [k for k, v in g.items() if len(v) < least]
    if small:
        raise PhdriError("too_few_cases", f"Group(s) {small} have fewer than {least} cases.")
    return g


def _desc(g):
    np, *_ = _np()
    return {k: {"n": len(v), "mean": v.mean(), "sd": v.std(ddof=1), "median": np.median(v)} for k, v in g.items()}


def _shapiro(v):
    np, _, st = _np()
    if len(v) < 3 or len(v) > 5000 or np.ptp(v) == 0:
        return {"test": "Shapiro-Wilk", "p": None, "note": "not computed (needs 3 to 5000 varied values)"}
    r = st.shapiro(v)
    return {"test": "Shapiro-Wilk", "W": r.statistic, "p": r.pvalue}


def _varied(*arrays):
    np, *_ = _np()
    if all(np.ptp(a) == 0 for a in arrays):
        raise PhdriError("no_variation", "The values do not vary, so this test cannot be computed.")


def _exact_or_close(v):
    """Values without the last digits, so that 0.3 - 0.2 and 0.2 - 0.1 count as equal."""
    np, *_ = _np()
    top = np.abs(v).max() if len(v) else 0
    return np.round(v, 10 - math.ceil(math.log10(top))) if top > 0 else v


def _spread(*vals):
    """Brown-Forsythe test. None when the distances from the medians do not vary, as in groups of two."""
    np, _, st = _np()
    z = [_exact_or_close(np.abs(v - np.median(v))) for v in vals]
    if all(np.ptp(x) == 0 for x in z):
        return {"test": "Brown-Forsythe", "p": None, "note": "not computed (too few or too equal values)"}
    r = st.levene(*vals, center="median")
    return {"test": "Brown-Forsythe", "F": r.statistic, "p": r.pvalue}


def _rank_sum(a, b):
    """Exact p without ties and below 50 cases in each group, otherwise normal with continuity correction, as in R."""
    np, _, st = _np()
    tied = len(np.unique(np.concatenate([a, b]))) < len(a) + len(b)
    how = "exact" if not tied and max(len(a), len(b)) < 50 else "asymptotic"
    return st.mannwhitneyu(a, b, alternative="two-sided", method=how), "exact" if how == "exact" else "normal approximation with continuity correction" + (", corrected for ties" if tied else "")


def _normal_note(checks):
    return "Normality looks doubtful in at least one group; with small samples compare with a rank-based test, planned as a sensitivity analysis." \
        if any((c.get("p") or 1) < .05 for c in checks) else None


def t_one_sample(df, outcome, mu=0.0, alpha=.05):
    np, _, st = _np()
    d = _cols(df, outcome)
    _numeric(d, outcome)
    v = d[outcome].to_numpy(float)
    if len(v) < 2:
        raise PhdriError("too_few_cases", "At least two values are needed.")
    _varied(v)
    r = st.ttest_1samp(v, float(mu))
    ci = r.confidence_interval(1 - alpha)
    chk = _shapiro(v)
    return {"test": "One-sample t-test", "statistic": {"t": r.statistic}, "df": r.df, "p": r.pvalue, "estimate": {"mean": v.mean(), "difference": v.mean() - mu, "ci": [ci.low - mu, ci.high - mu]},
            "effect_size": {"cohens_d": (v.mean() - mu) / v.std(ddof=1)}, "n": len(v), "assumptions": [chk], "advice": [_normal_note([chk])]}


def t_independent(df, outcome, group, alpha=.05, equal_var=False):
    np, _, st = _np()
    g = _groups(df, outcome, group, exact=2)
    (ka, a), (kb, b) = g.items()
    _varied(a, b)
    r = st.ttest_ind(a, b, equal_var=equal_var)
    ci = r.confidence_interval(1 - alpha)
    na, nb = len(a), len(b)
    sp = math.sqrt(((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2))
    J = 1 - 3 / (4 * (na + nb - 2) - 1)
    gval = (a.mean() - b.mean()) / sp * J
    se = math.sqrt((na + nb) / (na * nb) + gval ** 2 / (2 * (na + nb)))
    z = st.norm.ppf(1 - alpha / 2)
    chk = [{"group": k, **_shapiro(v)} for k, v in g.items()]
    lev = _spread(a, b)
    return {"test": "Student t-test" if equal_var else "Welch t-test", "comparison": f"{ka} minus {kb}", "statistic": {"t": r.statistic}, "df": r.df, "p": r.pvalue,
            "estimate": {"mean_difference": a.mean() - b.mean(), "ci": [ci.low, ci.high]},
            "effect_size": {"hedges_g": gval, "ci": [gval - z * se, gval + z * se]}, "descriptives": _desc(g), "n": na + nb,
            "assumptions": chk + [lev], "advice": [_normal_note(chk)]}


def _pair(df, x, y):
    d = _cols(df, x, y)
    _numeric(d, x, y)
    if len(d) < 3:
        raise PhdriError("too_few_cases", "At least three complete pairs are needed.")
    return d[x].to_numpy(float), d[y].to_numpy(float)


def t_paired(df, x, y, alpha=.05):
    np, _, st = _np()
    a, b = _pair(df, x, y)
    diff = a - b
    if np.ptp(diff) <= 1e-10 * max(np.abs(a).max(), np.abs(b).max()):
        raise PhdriError("no_variation", "All pairs differ by the same amount, so this test cannot be computed.")
    r = st.ttest_rel(a, b)
    ci = r.confidence_interval(1 - alpha)
    chk = {"on": "differences", **_shapiro(diff)}
    return {"test": "Paired t-test", "comparison": f"{x} minus {y}", "statistic": {"t": r.statistic}, "df": r.df, "p": r.pvalue,
            "estimate": {"mean_difference": diff.mean(), "ci": [ci.low, ci.high]}, "effect_size": {"cohens_dz": diff.mean() / diff.std(ddof=1)},
            "n": len(a), "n_unit": "pairs", "assumptions": [chk], "advice": [_normal_note([chk])]}


def anova_oneway(df, outcome, group, alpha=.05):
    np, pd, st = _np()
    g = _groups(df, outcome, group)
    vals = list(g.values())
    _varied(*vals)
    allv = np.concatenate(vals)
    k, n = len(g), len(allv)
    ssb = sum(len(v) * (v.mean() - allv.mean()) ** 2 for v in vals)
    ssw = sum(((v - v.mean()) ** 2).sum() for v in vals)
    if ssw <= 1e-20 * (ssb + ssw):
        raise PhdriError("no_variation", "There is no variation inside the groups.")
    F = (ssb / (k - 1)) / (ssw / (n - k))
    p = st.f.sf(F, k - 1, n - k)
    lev = _spread(*vals)
    # Welch's ANOVA, robust to unequal variances
    welch = None
    if all(v.var(ddof=1) > 0 for v in vals):
        w = np.array([len(v) / v.var(ddof=1) for v in vals])
        m = np.array([v.mean() for v in vals])
        mw = (w * m).sum() / w.sum()
        lam = sum((1 - wi / w.sum()) ** 2 / (len(v) - 1) for wi, v in zip(w, vals))
        Fw = ((w * (m - mw) ** 2).sum() / (k - 1)) / (1 + 2 * (k - 2) / (k ** 2 - 1) * lam)
        df2 = (k ** 2 - 1) / (3 * lam)
        welch = {"F": Fw, "df": [k - 1, df2], "p": st.f.sf(Fw, k - 1, df2)}
    names = list(g)
    tk = st.tukey_hsd(*vals)
    tci = tk.confidence_interval(1 - alpha)
    post = [{"comparison": f"{names[i]} minus {names[j]}", "mean_difference": tk.statistic[i, j], "p_tukey": tk.pvalue[i, j], "ci": [tci.low[i, j], tci.high[i, j]]}
            for i in range(k) for j in range(i + 1, k)]
    chk = {"on": "residuals", **_shapiro(np.concatenate([v - v.mean() for v in vals]))}
    adv = [_normal_note([chk])]
    if (1 if lev["p"] is None else lev["p"]) < .05:
        adv.append("Variances differ; report the Welch result. Tukey intervals assume equal variances.")
    return {"test": "One-way ANOVA", "statistic": {"F": F}, "df": [k - 1, n - k], "p": p, "welch": welch,
            "effect_size": {"eta_squared": ssb / (ssb + ssw), "omega_squared": max(0, (ssb - (k - 1) * ssw / (n - k)) / (ssb + ssw + ssw / (n - k)))},
            "descriptives": _desc(g), "post_hoc_tukey": post, "n": n, "assumptions": [chk, lev], "advice": adv}


def _design(d, outcome, predictors, interactions=False):
    """Rename columns to safe tokens so that column names cannot alter the model formula."""
    pd = need("pandas")
    safe = {c: f"v{i}" for i, c in enumerate([outcome, *predictors])}
    r = d.rename(columns=safe)
    terms = []
    for p in predictors:
        cat = not pd.api.types.is_numeric_dtype(d[p]) or pd.api.types.is_bool_dtype(d[p])
        terms.append(f"C({safe[p]}, Sum)" if interactions else (f"C({safe[p]})" if cat else safe[p]))
    back = {v: k for k, v in safe.items()}

    def label(t):
        import re
        return re.sub(r"\bv(\d+)\b", lambda m: back.get(m[0], m[0]), t).replace(", Sum", "")

    return r, "v0 ~ " + (" * " if interactions else " + ").join(terms), label


def anova_factorial(df, outcome, factors, alpha=.05):
    smf, sm = need("statsmodels.formula.api", "statsmodels"), need("statsmodels.api", "statsmodels")
    if not 2 <= len(factors) <= 3:
        raise PhdriError("invalid_input", "Give two or three factors.")
    d = _cols(df, outcome, *factors)
    _numeric(d, outcome)
    counts = d.groupby(list(factors), observed=True).size()
    full = math.prod(d[f].nunique() for f in factors)
    if len(counts) < full:
        raise PhdriError("empty_cells", "Some factor combinations have no data.", "Merge levels or fit a model without the interaction.")
    if counts.min() < 2:
        raise PhdriError("too_few_cases", "Each factor combination needs at least two cases.")
    _varied(d[outcome].to_numpy(float))
    r, f, label = _design(d, outcome, factors, True)
    m = smf.ols(f, r).fit()
    t = sm.stats.anova_lm(m, typ=3)
    sse = t.loc["Residual", "sum_sq"]
    rows = [{"term": label(i), "df": x["df"], "F": x["F"], "p": x["PR(>F)"], "partial_eta_squared": x["sum_sq"] / (x["sum_sq"] + sse)}
            for i, x in t.iterrows() if i not in ("Intercept", "Residual")]
    return {"test": "Factorial ANOVA (Type III, sum contrasts)", "terms": rows, "df_error": m.df_resid, "n": len(d), "cell_sizes": {" / ".join(map(str, k)): int(v) for k, v in counts.items()},
            "assumptions": [{"on": "residuals", **_shapiro(m.resid.to_numpy())}], "advice": ["Interpret main effects with care when an interaction is present."]}


def _table(df, x, y):
    pd = need("pandas")
    d = _cols(df, x, y)
    t = pd.crosstab(d[x], d[y])
    if min(t.shape) < 2:
        raise PhdriError("wrong_groups", "Both variables need at least two categories.")
    return t


def chi_square(df, x, y, alpha=.05):
    np, _, st = _np()
    t = _table(df, x, y)
    r = st.chi2_contingency(t, correction=False)
    n = int(t.to_numpy().sum())
    low = float((r.expected_freq < 5).mean())
    out = {"test": "Chi-square test of independence", "statistic": {"chi2": r.statistic}, "df": r.dof, "p": r.pvalue,
           "effect_size": {"cramers_v": math.sqrt(r.statistic / (n * (min(t.shape) - 1)))}, "n": n, "observed": {str(i): {str(c): int(v) for c, v in row.items()} for i, row in t.iterrows()},
           "assumptions": [{"test": "Expected counts", "min_expected": r.expected_freq.min(), "share_below_5": low}], "advice": []}
    if t.shape == (2, 2):
        out["p_yates"] = st.chi2_contingency(t, correction=True).pvalue
    if low > .2 or r.expected_freq.min() < 1:
        out["advice"].append("Expected counts are too small for the chi-square approximation. Use Fisher's exact test (2x2) or merge categories on substantive grounds.")
    return out


def fisher(df, x, y, alpha=.05):
    _, _, st = _np()
    t = _table(df, x, y)
    if t.shape != (2, 2):
        raise PhdriError("wrong_groups", "Fisher's exact test here needs a 2x2 table.", "Use chi_square.")
    r = st.fisher_exact(t)
    ci = st.contingency.odds_ratio(t.to_numpy()).confidence_interval(1 - alpha)
    cond = st.contingency.odds_ratio(t.to_numpy()).statistic
    return {"test": "Fisher's exact test", "p": r.pvalue, "effect_size": {"odds_ratio_sample": r.statistic, "odds_ratio_conditional": cond, "ci": [ci.low, ci.high]},
            "odds_of": f"{x}={t.index[0]} vs {t.index[1]}, for {y}={t.columns[0]}", "n": int(t.to_numpy().sum()), "assumptions": [], "advice": []}


def mann_whitney(df, outcome, group, alpha=.05):
    np, _, st = _np()
    g = _groups(df, outcome, group, exact=2)
    (ka, a), (kb, b) = g.items()
    _varied(np.concatenate([a, b]))
    r, how = _rank_sum(a, b)
    cl = r.statistic / (len(a) * len(b))
    return {"test": "Mann-Whitney U", "comparison": f"{ka} vs {kb}", "statistic": {"U": r.statistic}, "p": r.pvalue, "p_method": how,
            "effect_size": {"rank_biserial": 2 * cl - 1, "probability_of_superiority": cl}, "descriptives": _desc(g), "n": len(a) + len(b), "assumptions": [],
            "advice": ["Tests whether one group tends to have larger values. It compares medians only when the distributions have the same shape."]}


def wilcoxon(df, x, y, alpha=.05):
    np, _, st = _np()
    a, b = _pair(df, x, y)
    diff = _exact_or_close(a - b)
    d = diff[diff != 0]
    if not len(d) or np.abs(d).max() <= 1e-12 * max(np.abs(a).max(), np.abs(b).max()):
        raise PhdriError("no_variation", "All pairs are equal.")
    exact = len(np.unique(np.abs(d))) == len(d) == len(a) and len(d) < 50
    r = st.wilcoxon(d, method="exact") if exact else st.wilcoxon(d, correction=True, method="approx")
    ranks = st.rankdata(np.abs(d))
    pos, neg = ranks[d > 0].sum(), ranks[d < 0].sum()
    return {"test": "Wilcoxon signed-rank", "comparison": f"{x} minus {y}", "statistic": {"W": r.statistic}, "p": r.pvalue, "p_method": "exact" if exact else "normal approximation with continuity correction, corrected for ties",
            "effect_size": {"matched_rank_biserial": (pos - neg) / (pos + neg)}, "median_difference": np.median(a - b), "n": len(a), "zero_differences": len(a) - len(d), "assumptions": [], "advice": []}


def _holm(ps):
    order, out, run = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, ps[i] * (len(ps) - r)))
        out[i] = run
    return out


def kruskal(df, outcome, group, alpha=.05):
    _, _, st = _np()
    g = _groups(df, outcome, group)
    _varied(*g.values(), sum(map(list, g.values()), []))
    r = st.kruskal(*g.values())
    names, n = list(g), sum(map(len, g.values()))
    pairs = [(i, j) for i in range(len(names)) for j in range(i + 1, len(names))]
    ps = [_rank_sum(g[names[i]], g[names[j]])[0].pvalue for i, j in pairs]
    return {"test": "Kruskal-Wallis H", "statistic": {"H": r.statistic}, "df": len(g) - 1, "p": r.pvalue, "effect_size": {"epsilon_squared": r.statistic / (n - 1)},
            "descriptives": _desc(g), "pairwise_mann_whitney": [{"comparison": f"{names[i]} vs {names[j]}", "p": p, "p_holm": h} for (i, j), p, h in zip(pairs, ps, _holm(ps))],
            "n": n, "assumptions": [], "advice": []}


def friedman(df, columns, alpha=.05):
    _, _, st = _np()
    if len(columns) < 3:
        raise PhdriError("invalid_input", "Friedman's test needs at least three repeated measures.", "Use wilcoxon for two.")
    d = _cols(df, *columns)
    _numeric(d, *columns)
    if len(d) < 3:
        raise PhdriError("too_few_cases", "At least three complete rows are needed.")
    if d.nunique(axis=1).max() == 1:
        raise PhdriError("no_variation", "Every row has the same value in all columns, so this test cannot be computed.")
    r = st.friedmanchisquare(*[d[c] for c in columns])
    return {"test": "Friedman", "statistic": {"chi2": r.statistic}, "df": len(columns) - 1, "p": r.pvalue, "effect_size": {"kendalls_w": r.statistic / (len(d) * (len(columns) - 1))}, "n": len(d), "assumptions": [], "advice": []}


def _spearman_exact(a, b) -> float:
    """Share of all orders with a rank correlation at least as strong. The t distribution is poor below ten cases."""
    from itertools import permutations

    np, _, st = _np()
    x, y = st.rankdata(a) - (len(a) + 1) / 2, st.rankdata(b) - (len(b) + 1) / 2
    every = x[np.array(list(permutations(range(len(a)))), dtype=np.int8)] @ y
    return float((np.abs(every) >= abs(x @ y) - 1e-9).mean())


def _corr(df, x, y, alpha, method):
    np, _, st = _np()
    a, b = _pair(df, x, y)
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        raise PhdriError("no_variation", "One variable does not vary.")
    r = st.pearsonr(a, b) if method == "pearson" else st.spearmanr(a, b)
    n, ci, p, how = len(a), None, r.pvalue, "t distribution"
    if method == "spearman" and n < 10 and abs(r.statistic) <= 1:
        p, how = _spearman_exact(a, b), "exact, all orders counted"
    if n > 3 and abs(r.statistic) < 1:
        # Fisher z; for Spearman use the Bonett-Wright standard error
        se = math.sqrt(1 / (n - 3)) if method == "pearson" else math.sqrt((1 + r.statistic ** 2 / 2) / (n - 3))
        h = st.norm.ppf(1 - alpha / 2) * se
        ci = [math.tanh(math.atanh(r.statistic) - h), math.tanh(math.atanh(r.statistic) + h)]
    return {"test": f"{method.title()} correlation", "statistic": {"r" if method == "pearson" else "rho": r.statistic}, "df": n - 2, "p": p, "p_method": how, "ci": ci, "n": n, "assumptions": [],
            "advice": ["Plot the data first: " + ("Pearson measures straight-line association and is sensitive to outliers." if method == "pearson" else "Spearman measures monotonic association."),
                       "Correlation does not establish causation."]}


def pearson(df, x, y, alpha=.05):
    return _corr(df, x, y, alpha, "pearson")


def spearman(df, x, y, alpha=.05):
    return _corr(df, x, y, alpha, "spearman")


def _unit_scale(r, predictors, d):
    """Divide numeric predictors by their spread, so that dollars and proportions in one model cost no precision. Returns {name in the model: divisor}."""
    pd = need("pandas")
    out = {}
    for i, c in enumerate(predictors, 1):
        if pd.api.types.is_numeric_dtype(d[c]) and not pd.api.types.is_bool_dtype(d[c]) and (sd := float(d[c].std())) > 0 and math.isfinite(sd):
            r[f"v{i}"] = r[f"v{i}"] / sd
            out[f"v{i}"] = sd
    return out


def dependent(X) -> bool:
    """Whether a column is a combination of others. Columns are brought to one length first, because units alone can hide or feign it."""
    np = need("numpy")
    X = np.asarray(X, float)
    size = np.sqrt((X ** 2).sum(0))
    return bool((size == 0).any() or np.linalg.matrix_rank(X / size) < X.shape[1])


def _vif(X):
    from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
    return [vif(X, i) for i in range(X.shape[1])]


def linear_regression(df, outcome, predictors, alpha=.05, robust=False):
    np, _, st = _np()
    smf = need("statsmodels.formula.api", "statsmodels")
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.stattools import durbin_watson

    if not predictors:
        raise PhdriError("invalid_input", "Give at least one predictor.")
    d = _cols(df, outcome, *predictors)
    _numeric(d, outcome)
    if len(d):
        _varied(d[outcome].to_numpy(float))
    r, f, label = _design(d, outcome, predictors)
    unit = _unit_scale(r, predictors, d)
    ols = smf.ols(f, r).fit()
    if ols.df_resid < 1:
        raise PhdriError("too_few_cases", "There are not enough cases for this many predictors.")
    if dependent(ols.model.exog):
        raise PhdriError("collinear", "Some predictors do not vary or are exact combinations of others.", "Remove redundant predictors.")
    if ols.ssr <= 1e-20 * ols.centered_tss:
        raise PhdriError("perfect_fit", "The predictors reproduce the outcome exactly, so standard errors and p-values have no meaning.", "Check whether the outcome was calculated from a predictor.")
    m = ols.get_robustcov_results("HC3", use_t=True) if robust else ols
    ci, names = np.asarray(m.conf_int(alpha)), ols.model.exog_names
    vifs = _vif(ols.model.exog)
    coef = [{"term": label(n), "b": float(np.asarray(m.params)[i]) / unit.get(n, 1), "se": float(np.asarray(m.bse)[i]) / unit.get(n, 1), "t": float(np.asarray(m.tvalues)[i]), "p": float(np.asarray(m.pvalues)[i]),
             "ci": (ci[i] / unit.get(n, 1)).tolist(), "vif": None if n == "Intercept" else float(vifs[i])} for i, n in enumerate(names)]
    bp = het_breuschpagan(ols.resid, ols.model.exog)[1]
    cooks = ols.get_influence().cooks_distance[0]
    adv = ["Coefficients describe association unless the design supports a causal reading."]
    if bp < .05 and not robust:
        adv.append("Residual variance is uneven; report robust (HC3) standard errors.")
    if any((c["vif"] or 0) > 5 for c in coef):
        adv.append("Some predictors are strongly related (VIF above 5); their separate effects are uncertain.")
    if len(d) < 10 * len(predictors) + 10:
        adv.append("The sample is small for this number of predictors.")
    return {"test": "Linear regression" + (" (HC3 robust errors)" if robust else ""), "coefficients": coef, "r_squared": ols.rsquared, "adjusted_r_squared": ols.rsquared_adj,
            "model": {"F": ols.fvalue, "df": [ols.df_model, ols.df_resid], "p": ols.f_pvalue}, "n": len(d),
            "assumptions": [{"on": "residuals", **_shapiro(ols.resid.to_numpy())}, {"test": "Breusch-Pagan", "p": bp}, {"test": "Durbin-Watson", "value": durbin_watson(ols.resid), "note": "meaningful only for ordered data"},
                            {"test": "Influential cases (Cook's distance > 4/n)", "count": int((cooks > 4 / len(d)).sum())}], "advice": adv}


def _exp(v):
    """None when an odds ratio is beyond any number, as for a predictor in very small units."""
    return math.exp(v) if v < 700 else None


def logistic_regression(df, outcome, predictors, alpha=.05):
    np, pd, st = _np()
    smf = need("statsmodels.formula.api", "statsmodels")
    from statsmodels.tools.sm_exceptions import ConvergenceWarning, PerfectSeparationError, PerfectSeparationWarning
    import warnings

    d = _cols(df, outcome, *predictors).copy()
    levels = sorted(d[outcome].unique(), key=lambda v: (str(type(v)), v))
    if len(levels) != 2:
        raise PhdriError("wrong_groups", f"'{outcome}' must have exactly two values; found {len(levels)}.")
    d[outcome] = (d[outcome] == levels[1]).astype(int)
    r, f, label = _design(d, outcome, predictors)
    unit = _unit_scale(r, predictors, d)
    X = need("patsy").dmatrix(f.split("~")[1], r)
    if dependent(X):
        raise PhdriError("collinear", "Some predictors do not vary or are exact combinations of others.", "Remove redundant predictors.")
    sep = PhdriError("separation", "A predictor separates the outcome perfectly, so estimates are not finite.", "Use penalised (Firth) logistic regression in R (logistf), or simplify the model.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", PerfectSeparationWarning)
        warnings.simplefilter("ignore", ConvergenceWarning)  # convergence is checked below
        try:
            m = smf.logit(f, r).fit(disp=0, maxiter=200)
        except (PerfectSeparationError, PerfectSeparationWarning, np.linalg.LinAlgError) as exc:
            raise sep from exc
    if not m.mle_retvals["converged"] or np.abs(m.bse).max() > 1e3:
        raise sep
    ci = np.asarray(m.conf_int(alpha))
    u = [unit.get(n, 1) for n in m.model.exog_names]
    ev = int(min(d[outcome].sum(), len(d) - d[outcome].sum()))
    n_par = len(m.params) - 1
    return {"test": "Logistic regression", "modelled_outcome": f"{outcome} = {levels[1]}",
            "coefficients": [{"term": label(n), "b": m.params.iloc[i] / u[i], "se": m.bse.iloc[i] / u[i], "z": m.tvalues.iloc[i], "p": m.pvalues.iloc[i], "odds_ratio": _exp(m.params.iloc[i] / u[i]), "or_ci": [_exp(v / u[i]) for v in ci[i]]} for i, n in enumerate(m.model.exog_names)],
            "pseudo_r_squared_mcfadden": m.prsquared, "model": {"chi2": m.llr, "df": m.df_model, "p": m.llr_pvalue}, "n": len(d), "events_per_parameter": ev / max(1, n_par), "assumptions": [],
            "advice": (["Fewer than 10 events per parameter: estimates may be unstable. Consider penalised regression."] if ev / max(1, n_par) < 10 else []) + ["Odds ratios are not risk ratios."]}


def shapiro(df, outcome, alpha=.05):
    d = _cols(df, outcome)
    _numeric(d, outcome)
    r = _shapiro(d[outcome].to_numpy(float))
    return {**r, "statistic": {"W": r.get("W")}, "n": len(d), "assumptions": [], "advice": ["Large samples reject trivial departures and small samples miss real ones. Inspect a Q-Q plot."]}


def levene(df, outcome, group, alpha=.05):
    _, _, st = _np()
    g = _groups(df, outcome, group)
    r = _spread(*g.values())
    if r["p"] is None:
        raise PhdriError("no_variation", "The distances from the group medians do not vary, so this test cannot be computed.", "It needs at least three different values in a group.")
    n = sum(map(len, g.values()))
    return {"test": "Brown-Forsythe (median-centred Levene)", "statistic": {"F": r["F"]}, "df": [len(g) - 1, n - len(g)], "p": r["p"], "n": n, "assumptions": [], "advice": []}


def apa_p(p):
    if p is None:
        return "p not available"
    return "p < .001" if p < .001 else "p = " + f"{p:.3f}".lstrip("0")


def run(test: str, params: dict, path=None, data=None, sheet=None, alpha: float = 0.05) -> dict:
    """Run a named test on a file or on inline data ({column: [values]} or a list of rows)."""
    import inspect

    if test not in TESTS:
        raise PhdriError("unknown_test", f"Unknown test '{test}'.", "Available: " + "; ".join(f"{k} ({v})" for k, v in TESTS.items()))
    if not 0 < alpha < 1:
        raise PhdriError("invalid_input", "alpha must be between 0 and 1.")
    if path:
        df = load_data(path, sheet)
    elif data is not None and len(data):
        try:
            df = need("pandas").DataFrame(data)
        except ValueError as exc:
            raise PhdriError("invalid_input", f"The data columns do not line up: {exc}") from exc
    else:
        raise PhdriError("no_data", "No dataset was supplied.", "Results are never invented: give a data file or values.")
    fn = globals()[test]
    try:
        inspect.signature(fn).bind(df, **params)
    except TypeError as exc:
        raise PhdriError("invalid_input", f"{test}: {exc}", f"Parameters: {TESTS[test]}") from exc
    if "alpha" in params:
        raise PhdriError("invalid_input", "Give alpha as its own option, not inside params.")
    res = fn(df, alpha=alpha, **params)
    res["advice"] = [a for a in res.get("advice", []) if a]
    if "p" in res:
        res["p_text"] = apa_p(res["p"])
    if res.get("n") and res["n"] < len(df):
        res["advice"].append(f"{len(df) - res['n']} row(s) with missing values were left out.")
    res["alpha"], res["confidence_level"] = alpha, 1 - alpha
    res["provenance"] = provenance(path, df, test=test, params=params)
    return clean(res)


def adjust_p(pvalues: list[float], method: str = "holm") -> dict:
    if not pvalues or any(p is None or not 0 <= p <= 1 for p in pvalues):
        raise PhdriError("invalid_input", "Give p-values between 0 and 1.")
    multi = need("statsmodels.stats.multitest", "statsmodels")
    names = {"holm": "holm", "bonferroni": "bonferroni", "bh": "fdr_bh"}
    if method not in names:
        raise PhdriError("invalid_input", f"Unknown method '{method}'.", "Use holm, bonferroni or bh.")
    return clean({"method": method, "adjusted": multi.multipletests(pvalues, method=names[method])[1], "tests": len(pvalues)})


EXTRA_POWER = {"regression": "effect f2, tested, predictors", "chi_square": "effect w, df", "two_proportions": "p1, p2", "survival": "hazard_ratio, event_rate (overall share with the event)", "cluster": "effect d, cluster_size, icc"}


def _power_extra(design, effect, alpha, power, x) -> dict:
    """Designs that need more than one effect size. Every assumption comes from the researcher."""
    np, _, st = _np()
    need_ = {"regression": ("tested", "predictors"), "chi_square": ("df",), "two_proportions": ("p1", "p2"), "survival": ("hazard_ratio", "event_rate"), "cluster": ("cluster_size", "icc")}[design]
    if set(x) - set(need_) or any(k not in x for k in need_):
        raise PhdriError("effect_required", f"'{design}' needs {', '.join(need_)}.", f"Settings: {EXTRA_POWER[design]}. Take them from a cited study or the smallest effect that matters.")
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or abs(v) > 1e9 for v in x.values()):
        raise PhdriError("invalid_input", "Every setting must be an ordinary number.")
    if design in ("regression", "chi_square", "cluster") and not effect:
        raise PhdriError("effect_required", "An expected effect size is needed.", "Take it from a meta-analysis, the smallest effect of practical interest, or a cited study. Do not guess.")
    bad = lambda msg: PhdriError("invalid_input", msg)
    z = st.norm.ppf(1 - alpha / 2) + st.norm.ppf(power)
    if design == "regression":
        u, k = int(x["tested"]), int(x["predictors"])
        if not 1 <= u <= k or effect <= 0:
            raise bad("tested must be between 1 and predictors, and f2 above 0.")
        n = k + 2
        while st.ncf.sf(st.f.ppf(1 - alpha, u, n - k - 1), u, n - k - 1, effect * n) < power:
            n += 1
            if n > 10 ** 6:
                raise bad("The effect is too small to plan for.")
        out, metric = {"n_total": n}, "Cohen's f2"
    elif design == "chi_square":
        v = int(x["df"])
        if v < 1 or effect <= 0:
            raise bad("df must be 1 or more, and w above 0.")
        from scipy.optimize import brentq

        n = math.ceil(brentq(lambda m: st.ncx2.sf(st.chi2.ppf(1 - alpha, v), v, m * effect ** 2) - power, 1e-6 / effect ** 2, 1e4 / effect ** 2))
        out, metric = {"n_total": n}, "Cohen's w"
    elif design == "two_proportions":
        a, b = x["p1"], x["p2"]
        if not (0 < a < 1 and 0 < b < 1) or a == b:
            raise bad("p1 and p2 must be different proportions between 0 and 1.")
        m = (a + b) / 2
        n = math.ceil((st.norm.ppf(1 - alpha / 2) * math.sqrt(2 * m * (1 - m)) + st.norm.ppf(power) * math.sqrt(a * (1 - a) + b * (1 - b))) ** 2 / (a - b) ** 2)
        out, metric = {"n_per_group": n, "n_total": 2 * n}, "difference in proportions"
    elif design == "survival":
        h, e = x["hazard_ratio"], x["event_rate"]
        if h <= 0 or h == 1 or not 0 < e <= 1:
            raise bad("hazard_ratio must be above 0 and not 1; event_rate between 0 and 1.")
        ev = math.ceil(4 * z ** 2 / math.log(h) ** 2)  # Schoenfeld, equal groups
        out, metric = {"events": ev, "n_total": math.ceil(ev / e)}, "hazard ratio"
    else:
        m, r = x["cluster_size"], x["icc"]
        if m < 2 or not 0 <= r < 1:
            raise bad("cluster_size must be 2 or more and icc between 0 and 1.")
        single = math.ceil(need("statsmodels.stats.power", "statsmodels").TTestIndPower().solve_power(abs(effect), alpha=alpha, power=power))
        de = 1 + (m - 1) * r
        c = math.ceil(single * de / m)
        out, metric = {"n_per_group": math.ceil(c * m), "clusters_per_group": c, "design_effect": de, "n_per_group_without_clustering": single}, "Cohen's d"
    return {"design": design, **out, "inputs": {"effect": effect, "metric": metric, "alpha": alpha, "power": power, "sides": 2, **x},
            "note": "Add an allowance for drop-out, and cite where each assumption came from." + (" With fewer than about 15 clusters in a group, use a small-sample correction and ask a statistician." if design == "cluster" else "")}


def power(design: str, effect: float | None = None, alpha: float = .05, power: float = .8, groups: int = 2, margin: float | None = None,
          proportion: float = .5, population: int | None = None, extra: dict | None = None) -> dict:
    """Sample size before data collection. The effect size must come from the researcher, with a source."""
    design = {"paired": "t_paired", "independent": "t_independent"}.get(design, design)
    _, _, st = _np()
    pw = need("statsmodels.stats.power", "statsmodels")
    if not 0 < alpha < 1 or not 0 < power < 1:
        raise PhdriError("invalid_input", "alpha and power must be between 0 and 1.")
    if effect is not None and not math.isfinite(effect):
        raise PhdriError("invalid_input", "The effect size must be an ordinary number.")
    if design == "survey_proportion":
        if not margin or not 0 < margin < 1 or not 0 < proportion < 1:
            raise PhdriError("invalid_input", "survey_proportion needs a margin between 0 and 1, for example 0.05.")
        z = st.norm.ppf(1 - alpha / 2)
        n = z ** 2 * proportion * (1 - proportion) / margin ** 2
        if population:
            n = n / (1 + (n - 1) / population)
        return {"design": design, "n_total": math.ceil(n), "inputs": {"margin": margin, "proportion": proportion, "confidence": 1 - alpha, "population": population},
                "note": "Assumes simple random sampling. Inflate for clustering (design effect) and expected non-response."}
    if design in EXTRA_POWER:
        return _power_extra(design, effect, alpha, power, dict(extra or {}))
    if extra:
        raise PhdriError("invalid_input", f"'{design}' takes no extra settings.")
    if effect is None or effect == 0:
        raise PhdriError("effect_required", "An expected effect size is needed.", "Take it from a meta-analysis, the smallest effect of practical interest, or a cited study. Do not guess.")
    e = abs(effect)
    if design == "t_independent":
        n = math.ceil(pw.TTestIndPower().solve_power(e, alpha=alpha, power=power))
        out, metric = {"n_per_group": n, "n_total": 2 * n}, "Cohen's d"
    elif design == "t_paired":
        out, metric = {"n_total": math.ceil(pw.TTestPower().solve_power(e, alpha=alpha, power=power))}, "Cohen's dz"
    elif design == "anova":
        if groups < 3:
            raise PhdriError("invalid_input", "ANOVA needs three or more groups.")
        n = math.ceil(pw.FTestAnovaPower().solve_power(e, k_groups=groups, alpha=alpha, power=power) / groups)
        out, metric = {"n_per_group": n, "n_total": n * groups}, "Cohen's f"
    elif design == "correlation":
        if e >= 1:
            raise PhdriError("invalid_input", "A correlation must be below 1.")
        def reach(n):  # as in Cohen (1988) and the R package pwr
            t = st.t.isf(alpha / 2, n - 2)
            z, crit = math.atanh(e) + e / (2 * (n - 1)), math.atanh(math.sqrt(t * t / (t * t + n - 2)))
            return st.norm.cdf((z - crit) * math.sqrt(n - 3)) + st.norm.cdf((-z - crit) * math.sqrt(n - 3))
        n = 4
        while reach(n) < power:
            n *= 2
        low = max(4, n // 2)
        while low < n:
            mid = (low + n) // 2
            low, n = (low, mid) if reach(mid) >= power else (mid + 1, n)
        out, metric = {"n_total": n}, "r"
    else:
        raise PhdriError("invalid_input", f"Unknown design '{design}'.", "Use t_independent, t_paired, anova, correlation, survey_proportion, " + ", ".join(EXTRA_POWER) + ".")
    return {"design": design, **out, "inputs": {"effect": effect, "metric": metric, "alpha": alpha, "power": power, "sides": 2, **({"groups": groups} if design == "anova" else {})},
            "note": "Add an allowance for drop-out, and cite where the effect size came from. Not applicable to qualitative sampling."}


def ml_evaluate(path=None, data=None, y_true="y_true", y_pred="y_pred", y_pred_b=None, task="classification", seed=0, boot=2000, sheet=None) -> dict:
    """Evaluate saved predictions with bootstrap intervals; optionally compare two models on the same cases."""
    np, pd, st = _np()
    sk = need("sklearn.metrics", "scikit-learn")
    df = load_data(path, sheet) if path else pd.DataFrame(data or {})
    d = _cols(df, y_true, y_pred, y_pred_b)
    if len(d) < 10:
        raise PhdriError("too_few_cases", "At least 10 predictions are needed.")
    rng = np.random.default_rng(seed)
    if task == "classification":
        t, p = d[y_true].astype(str).to_numpy(), d[y_pred].astype(str).to_numpy()
        labels = sorted(set(t) | set(p))
        fns = {"accuracy": sk.accuracy_score, "balanced_accuracy": lambda a, b: np.mean([(b[a == c] == c).mean() for c in np.unique(a)]),
               "macro_f1": lambda a, b: sk.f1_score(a, b, average="macro", labels=labels, zero_division=0), "mcc": sk.matthews_corrcoef}
        extra = {"labels": labels, "confusion_matrix_rows_true": sk.confusion_matrix(t, p, labels=labels),
                 "majority_class_baseline": pd.Series(t).value_counts(normalize=True).iloc[0], "per_class": sk.classification_report(t, p, output_dict=True, zero_division=0)}
    elif task == "regression":
        _numeric(d, y_true, y_pred)
        t, p = d[y_true].to_numpy(float), d[y_pred].to_numpy(float)
        fns = {"mae": sk.mean_absolute_error, "rmse": lambda a, b: math.sqrt(sk.mean_squared_error(a, b)), "r2": sk.r2_score}
        extra = {"baseline_mae_predicting_mean": float(np.abs(t - t.mean()).mean())}
    else:
        raise PhdriError("invalid_input", "task must be classification or regression.")
    idx = rng.integers(0, len(t), (boot, len(t)))
    metrics = {k: {"value": f(t, p), "ci95": np.nanpercentile([f(t[i], p[i]) for i in idx], [2.5, 97.5])} for k, f in fns.items()}
    out = {"task": task, "n": len(t), "metrics": metrics, **extra}
    if y_pred_b:
        if task == "classification":
            b = d[y_pred_b].astype(str).to_numpy()
            only_a, only_b = int(((p == t) & (b != t)).sum()), int(((p != t) & (b == t)).sum())
            out["comparison"] = {"test": "McNemar (exact)", "only_first_correct": only_a, "only_second_correct": only_b, "p": st.binomtest(only_a, only_a + only_b).pvalue if only_a + only_b else 1.0}
        else:
            _numeric(d, y_pred_b)
            diff = np.abs(p - t) - np.abs(d[y_pred_b].to_numpy(float) - t)
            out["comparison"] = {"test": "Paired bootstrap of absolute-error difference (first minus second)", "difference": diff.mean(), "ci95": np.percentile(diff[idx].mean(axis=1), [2.5, 97.5])}
    out["advice"] = ["Confirm that these are held-out predictions with no overlap of people, sites or time between training and test data.",
                     "Intervals cover test-set sampling only, not variation between training runs. Report several seeds.",
                     "Compare with a simple baseline tuned with the same effort."]
    out["provenance"] = provenance(path, df, seed=seed, bootstrap=boot)
    return clean(out)


def equivalent_code(test: str, params: dict, dataset: str = "data.csv") -> dict:
    """Python, R and SPSS code that repeats a test independently."""
    if test not in TESTS:
        raise PhdriError("unknown_test", f"Unknown test '{test}'.", ", ".join(TESTS))
    import json
    import re

    o, g, x, y = (params.get(k) for k in ("outcome", "group", "x", "y"))
    preds = params.get("predictors") or params.get("factors") or params.get("columns") or []
    for v in [dataset, o, g, x, y, *preds]:
        if v is not None and re.search(r"[`\"'\\\n]", str(v)):
            raise PhdriError("invalid_input", f"Rename '{v}': quotes, backticks and backslashes cannot be used in generated code.")
    q = lambda n: f"`{n}`"
    form = lambda sep: f"{q(o)} ~ " + sep.join(q(p) for p in preds)
    r = {
        "t_one_sample": f"t.test(d${q(o)}, mu = {params.get('mu', 0)})", "t_independent": f"t.test({q(o)} ~ {q(g)}, data = d)  # Welch",
        "t_paired": f"t.test(d${q(x)}, d${q(y)}, paired = TRUE)", "anova_oneway": f"m <- aov({q(o)} ~ factor({q(g)}), data = d); summary(m); TukeyHSD(m)\noneway.test({q(o)} ~ factor({q(g)}), data = d)  # Welch",
        "anova_factorial": "options(contrasts = c('contr.sum', 'contr.poly'))\n" + "".join(f"d${q(p)} <- factor(d${q(p)})\n" for p in preds) + f"drop1(lm({form(' * ')}, data = d), . ~ ., test = 'F')  # Type III",
        "chi_square": f"chisq.test(table(d${q(x)}, d${q(y)}), correct = FALSE)", "fisher": f"fisher.test(table(d${q(x)}, d${q(y)}))",
        "mann_whitney": f"wilcox.test({q(o)} ~ {q(g)}, data = d)", "wilcoxon": f"wilcox.test(signif(d${q(x)} - d${q(y)}, 10))  # paired; rounding keeps equal differences equal",
        "kruskal": f"kruskal.test({q(o)} ~ factor({q(g)}), data = d)", "friedman": "friedman.test(as.matrix(na.omit(d[, c(" + ", ".join(json.dumps(p) for p in preds) + ")])))",
        "pearson": f"cor.test(d${q(x)}, d${q(y)})", "spearman": f"cor.test(d${q(x)}, d${q(y)}, method = 'spearman')",
        "linear_regression": f"m <- lm({form(' + ')}, data = d); summary(m); confint(m)", "logistic_regression": f"m <- glm(factor({q(o)}) ~ " + " + ".join(q(p) for p in preds) + ", data = d, family = binomial); summary(m); exp(cbind(OR = coef(m), confint.default(m)))",
        "shapiro": f"shapiro.test(d${q(o)})", "levene": f"z <- abs(d${q(o)} - ave(d${q(o)}, d${q(g)}, FUN = median)); summary(aov(z ~ factor(d${q(g)})))",
    }[test]
    P = " ".join(preds)
    spss = {
        "t_one_sample": f"T-TEST /TESTVAL={params.get('mu', 0)} /VARIABLES={o}.", "t_independent": f"T-TEST GROUPS={g}(<value1> <value2>) /VARIABLES={o}.", "t_paired": f"T-TEST PAIRS={x} WITH {y} (PAIRED).",
        "anova_oneway": f"ONEWAY {o} BY {g} /STATISTICS DESCRIPTIVES HOMOGENEITY WELCH /POSTHOC=TUKEY.", "anova_factorial": f"UNIANOVA {o} BY {P} /METHOD=SSTYPE(3) /PRINT=ETASQ.",
        "chi_square": f"CROSSTABS /TABLES={x} BY {y} /STATISTICS=CHISQ PHI /CELLS=COUNT EXPECTED.", "fisher": f"CROSSTABS /TABLES={x} BY {y} /STATISTICS=CHISQ.",
        "mann_whitney": f"NPAR TESTS /M-W={o} BY {g}(<value1> <value2>).", "wilcoxon": f"NPAR TESTS /WILCOXON={x} WITH {y} (PAIRED).", "kruskal": f"NPAR TESTS /K-W={o} BY {g}(<min> <max>).",
        "friedman": f"NPAR TESTS /FRIEDMAN={P}.", "pearson": f"CORRELATIONS /VARIABLES={x} {y}.", "spearman": f"NONPAR CORR /VARIABLES={x} {y} /PRINT=SPEARMAN.",
        "linear_regression": f"REGRESSION /STATISTICS COEFF CI(95) R ANOVA COLLIN TOL /DEPENDENT {o} /METHOD=ENTER {P}.", "logistic_regression": f"LOGISTIC REGRESSION VARIABLES {o} WITH {P} /PRINT=CI(95).",
        "shapiro": f"EXAMINE VARIABLES={o} /PLOT NPPLOT.", "levene": f"EXAMINE VARIABLES={o} BY {g} /PLOT SPREADLEVEL(1).",
    }[test]
    py = f"python scripts/phd.py stats run --data {json.dumps(dataset)} --test {test} --params '{json.dumps(params)}'"
    return {"python": py, "r": f"d <- read.csv({json.dumps(dataset)}, check.names = FALSE)\n{r}", "spss": spss,
            "note": "Replace <value> marks in SPSS syntax. The SPSS syntax was checked in GNU PSPP, a free program that reads the same syntax; see docs/STATISTICAL_METHODS.md. Categorical predictors must be dummy-coded for SPSS regression."}
