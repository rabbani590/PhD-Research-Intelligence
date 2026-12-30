"""Bayesian estimates with stated priors. Exact or numerical integration, no sampling chains to diagnose."""
from __future__ import annotations

import math

from .common import PhdriError, need
from .stats import _cols, _design, _groups, _np, _numeric, _pair, _varied

WIDTHS = (0.5, math.sqrt(.5), 1.0, math.sqrt(2))


def bf10(t: float, n: float, df: float, scale: float = math.sqrt(.5)) -> float:
    """JZS Bayes factor for a t statistic (Rouder and others, 2009). n is the effective sample size."""
    quad, np = need("scipy.integrate", "scipy").quad, need("numpy")
    c = (df + 1) / 2
    null = -c * math.log1p(t * t / df)

    def f(g):
        if g <= 0:
            return 0.0
        a = 1 + n * g * scale ** 2
        return math.exp(-.5 * math.log(a) - c * math.log1p(t * t / (a * df)) - .5 * math.log(2 * math.pi) - 1.5 * math.log(g) - 1 / (2 * g) - null)

    return float(quad(f, 0, 1, limit=200)[0] + quad(f, 1, np.inf, limit=200)[0])


def _read(b):
    side, x = ("a difference", b) if b >= 1 else ("no difference", 1 / b)
    level = "hardly any" if x < 3 else "moderate" if x < 10 else "strong" if x < 100 else "very strong"
    return f"The data are {x:.3g} times as likely under {side}: {level} evidence for {side}."


def bayes_t(df, outcome=None, group=None, x=None, y=None, scale=math.sqrt(.5), alpha=.05):
    """Bayesian t-test with a Cauchy prior on the standardised effect."""
    np, _, st = _np()
    if not 0 < scale <= 5:
        raise PhdriError("invalid_input", "scale is the width of the prior, between 0 and 5. The usual value is 0.707.")
    if x and y and not (outcome or group):
        a, b = _pair(df, x, y)
        d = a - b
        _varied(d)
        n, v, t, eff, what = len(d), len(d) - 1, d.mean() / (d.std(ddof=1) / math.sqrt(len(d))), len(d), f"{x} minus {y}"
        nn, obs = n, d.mean() / d.std(ddof=1)
    elif outcome and group and not (x or y):
        g = _groups(df, outcome, group, exact=2)
        (ka, a), (kb, b) = g.items()
        _varied(a, b)
        n1, n2 = len(a), len(b)
        v = n1 + n2 - 2
        sp = math.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / v)
        eff, obs = n1 * n2 / (n1 + n2), (a.mean() - b.mean()) / sp
        t, nn, what = obs * math.sqrt(eff), n1 + n2, f"{ka} minus {kb}"
    else:
        raise PhdriError("invalid_input", "Give outcome and group, or x and y for pairs.")
    grid = np.linspace(obs - 8 / math.sqrt(eff), obs + 8 / math.sqrt(eff), 4001)
    lik = st.nct.pdf(t, v, grid * math.sqrt(eff))
    post = np.nan_to_num(lik) * st.cauchy.pdf(grid, 0, scale)
    cdf = np.cumsum(post)
    cdf /= cdf[-1]
    at = lambda p: float(np.interp(p, cdf, grid))
    b = bf10(t, eff, v, scale)
    return {"test": "Bayesian t-test (JZS prior)", "comparison": what, "bayes_factor_10": b, "reading": _read(b), "prior": f"standardised effect ~ Cauchy(0, {scale:.4g})", "statistic": {"t": t}, "df": v,
            "effect_size": {"posterior_median": at(.5), "credible_interval": [at(alpha / 2), at(1 - alpha / 2)], "observed": obs}, "probability_effect_above_zero": 1 - float(np.interp(0, grid, cdf)),
            "prior_sensitivity": [{"scale": round(s, 4), "bayes_factor_10": bf10(t, eff, v, s)} for s in WIDTHS], "n": nn, "assumptions": [],
            "advice": ["Fix the prior before seeing the data, and report the result for other widths.", "A Bayes factor compares two models. It is not the probability that one of them is true.", "Labels such as 'moderate' are conventions, not thresholds for a decision."]}


def bayes_proportion(df, outcome, success, group=None, prior=(1, 1), seed=0, alpha=.05):
    """Proportion, or difference between two proportions, with a beta prior."""
    np, _, st = _np()
    if len(prior) != 2 or min(prior) <= 0:
        raise PhdriError("invalid_input", "prior is [a, b] of a beta distribution, both above 0. [1, 1] is flat.")
    d = _cols(df, outcome, group)
    hit = d[outcome].astype(str) == str(success)
    if not hit.any() and str(success) not in set(df[outcome].astype(str)):
        raise PhdriError("invalid_input", f"'{success}' does not occur in '{outcome}'.", "Check the spelling of the success value.")
    a, b = map(float, prior)
    parts = {str(k): hit[ix] for k, ix in d.groupby(group, sort=True).groups.items()} if group else {"all": hit}
    if group and len(parts) != 2:
        raise PhdriError("wrong_groups", f"'{group}' has {len(parts)} groups; this comparison needs two.")
    post, out = {}, {}
    for k, h in parts.items():
        s, n = int(h.sum()), len(h)
        q = post[k] = st.beta(a + s, b + n - s)
        out[k] = {"successes": s, "n": n, "posterior_mean": q.mean(), "credible_interval": [q.ppf(alpha / 2), q.ppf(1 - alpha / 2)]}
    res = {"test": "Bayesian proportion (beta-binomial)", "prior": f"Beta({a:g}, {b:g})", "groups": out, "n": len(d), "assumptions": [], "advice": ["State where the prior comes from. Show the result under another reasonable prior."]}
    if group:
        (ka, p), (kb, q) = post.items()
        rng = np.random.default_rng(seed)
        diff = p.rvs(200000, random_state=rng) - q.rvs(200000, random_state=rng)
        g = np.linspace(0, 1, 20001)
        above = float(np.sum(p.pdf(g[1:-1]) * q.cdf(g[1:-1])) * (g[1] - g[0]))
        res |= {"comparison": f"{ka} minus {kb}", "difference": {"mean": p.mean() - q.mean(), "credible_interval": np.percentile(diff, [100 * alpha / 2, 100 * (1 - alpha / 2)])}, "probability_first_is_higher": min(1.0, above), "seed": seed}
    return res


def bayes_regression(df, outcome, predictors, prior_scale=1.0, alpha=.05):
    """Linear regression on standardised variables with independent normal priors scaled by the residual SD (conjugate, exact)."""
    np, _, st = _np()
    patsy = need("patsy")
    if not 0 < prior_scale <= 100:
        raise PhdriError("invalid_input", "prior_scale must be above 0 and at most 100. 1 is mildly sceptical of large effects.")
    d = _cols(df, outcome, *predictors)
    _numeric(d, outcome)
    r, f, label = _design(d, outcome, predictors)
    X = patsy.dmatrix(f.split("~")[1], r, return_type="dataframe").drop(columns="Intercept")
    names, X, y = list(X.columns), X.to_numpy(float), d[outcome].to_numpy(float)
    n, k = X.shape
    if n < k + 5:
        raise PhdriError("too_few_cases", "There are not enough cases for this many predictors.")
    sx, sy = X.std(axis=0, ddof=1), y.std(ddof=1)
    if (sx == 0).any() or sy == 0:
        raise PhdriError("no_variation", "A variable does not vary.")

    def fit(scale):
        Z, z = (X - X.mean(0)) / sx, (y - y.mean()) / sy
        P = Z.T @ Z + np.eye(k) / scale ** 2
        V = np.linalg.inv(P)
        m = V @ Z.T @ z
        nu = n - 1  # flat prior on the intercept, 1/variance prior on the residual variance
        s2 = (z @ z - m @ P @ m) / nu
        return m, np.sqrt(np.diag(V) * s2), nu

    m, se, nu = fit(prior_scale)
    q = st.t.ppf(1 - alpha / 2, nu)
    other = {s: fit(s)[0] for s in (prior_scale / 4, prior_scale * 4)}
    return {"test": "Bayesian linear regression (conjugate normal prior)", "prior": f"standardised coefficient ~ Normal(0, {prior_scale:g} x residual SD)", "coefficients": [
        {"term": label(nm), "standardised_mean": m[i], "credible_interval": [m[i] - q * se[i], m[i] + q * se[i]], "raw_mean": m[i] * sy / sx[i], "raw_credible_interval": [(m[i] - q * se[i]) * sy / sx[i], (m[i] + q * se[i]) * sy / sx[i]],
         "probability_above_zero": float(st.t.sf(-m[i] / se[i], nu)), "standardised_mean_other_priors": {f"{s:g}": v[i] for s, v in other.items()}} for i, nm in enumerate(names)], "n": n, "assumptions": [],
        "advice": ["If the means under the other priors differ much, the data are not strong enough to outweigh the prior. Say so.", "For hierarchical or other models use a sampler such as Stan (brms) or PyMC, and report its diagnostics."]}
