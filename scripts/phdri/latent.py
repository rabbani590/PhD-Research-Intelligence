"""Latent variable models: exploratory factor analysis and structural equation models by maximum likelihood."""
from __future__ import annotations

import math
import re

from .common import PhdriError, need
from .stats import _cols, _np, _numeric


def ml_factor(R, k: int) -> dict:
    """Maximum-likelihood factor extraction from a correlation matrix (Joreskog's method, as in R's factanal)."""
    np, opt = need("numpy"), need("scipy.optimize", "scipy")
    p = len(R)
    if ((p - k) ** 2 - p - k) / 2 < 0:
        raise PhdriError("too_many_factors", f"{k} factor(s) cannot be estimated from {p} items.", "Use fewer factors.")
    try:
        start = (1 - .5 * k / p) / np.diag(np.linalg.inv(R))
    except np.linalg.LinAlgError as exc:
        raise PhdriError("collinear", "An item is an exact combination of others.", "Remove redundant items.") from exc

    def parts(psi):
        s = 1 / np.sqrt(psi)
        w, v = np.linalg.eigh(R * np.outer(s, s))
        return w[::-1], v[:, ::-1]

    def obj(psi):
        w, _ = parts(psi)
        e = w[k:]
        return float(-(np.log(e) - e).sum() - p + k)

    def grad(psi):
        w, v = parts(psi)
        L = np.sqrt(psi)[:, None] * v[:, :k] * np.sqrt(np.clip(w[:k] - 1, 0, None))
        return np.diag(L @ L.T + np.diag(psi) - R) / psi ** 2

    r = opt.minimize(obj, np.clip(start, .01, .99), jac=grad, method="L-BFGS-B", bounds=[(.005, 1)] * p, options={"maxiter": 2000, "ftol": 1e-14, "gtol": 1e-9})
    w, v = parts(r.x)
    L = np.sqrt(r.x)[:, None] * v[:, :k] * np.sqrt(np.clip(w[:k] - 1, 0, None))
    return {"loadings": L, "uniqueness": r.x, "objective": r.fun, "heywood": bool((r.x < .0051).any())}


def efa(df, items, factors=None, rotation="oblimin", seed=0, alpha=.05):
    """Exploratory factor analysis with sampling checks and parallel analysis."""
    np, pd, st = _np()
    if len(items) < 4:
        raise PhdriError("invalid_input", "Factor analysis needs at least four items.")
    if rotation not in ("oblimin", "varimax", "none"):
        raise PhdriError("invalid_input", "rotation must be oblimin, varimax or none.")
    d = _cols(df, *items)
    _numeric(d, *items)
    X = d.to_numpy(float)
    n, p = X.shape
    if n < max(50, 3 * p):
        raise PhdriError("too_few_cases", f"{n} complete rows are too few for {p} items.", "Plan several hundred cases; 50 rows and three per item is the least this tool accepts.")
    if (X.std(axis=0) == 0).any():
        raise PhdriError("no_variation", "An item has the same answer in every row.")
    R = np.corrcoef(X.T)
    sign, logdet = np.linalg.slogdet(R)
    if sign <= 0 or logdet < -60:
        raise PhdriError("collinear", "Some items repeat each other, so the correlation matrix cannot be used.", "Remove redundant items.")
    inv = np.linalg.inv(R)
    Q = -inv / np.sqrt(np.outer(np.diag(inv), np.diag(inv)))
    off = ~np.eye(p, dtype=bool)
    r2, q2 = R ** 2 * off, Q ** 2 * off
    kmo, each = r2.sum() / (r2.sum() + q2.sum()), r2.sum(0) / (r2.sum(0) + q2.sum(0))
    chi = -(n - 1 - (2 * p + 5) / 6) * logdet
    eig = np.sort(np.linalg.eigvalsh(R))[::-1]
    rng = np.random.default_rng(seed)
    sim = np.percentile([np.sort(np.linalg.eigvalsh(np.corrcoef(rng.standard_normal((n, p)).T)))[::-1] for _ in range(500)], 95, axis=0)
    over = eig > sim
    suggested = p if over.all() else int(np.argmin(over))
    k = factors if factors is not None else max(1, suggested)
    if not isinstance(k, int) or k < 1:
        raise PhdriError("invalid_input", "factors must be a whole number of 1 or more.")
    f = ml_factor(R, k)
    L, phi = f["loadings"], np.eye(k)
    if k > 1 and rotation != "none":
        rot = need("statsmodels.multivariate.factor_rotation", "statsmodels").rotate_factors
        if rotation == "oblimin":
            L, T = rot(L, "oblimin", 0, "oblique")
            phi = T.T @ T
        else:  # with Kaiser's normalisation, as in SPSS and R's factanal
            h = np.sqrt((L ** 2).sum(1))[:, None]
            L = rot(L / h, "varimax")[0] * h
    s = np.sign(L.sum(0))
    s[s == 0] = 1
    L, phi = L * s, phi * np.outer(s, s)
    order = np.argsort(-(L ** 2).sum(0))
    L, phi = L[:, order], phi[np.ix_(order, order)]
    dfree = ((p - k) ** 2 - p - k) // 2
    c2 = (n - 1 - (2 * p + 5) / 6 - 2 * k / 3) * f["objective"]
    cross = [items[i] for i in range(p) if (np.abs(L[i]) >= .3).sum() > 1]
    none = [items[i] for i in range(p) if np.abs(L[i]).max() < .3]
    adv = ([f"The number of factors was taken from parallel analysis ({suggested}). Confirm it from theory."] if factors is None else [f"Parallel analysis suggests {suggested} factor(s); {k} were asked for."] if k != suggested else [])
    adv += (["Sampling adequacy is low (KMO below .6). Factor analysis may not suit these items."] if kmo < .6 else []) + (["A uniqueness reached its limit (Heywood case). Treat the solution with caution."] if f["heywood"] else [])
    adv += ([f"Load on more than one factor: {', '.join(cross)}."] if cross else []) + ([f"Load on no factor: {', '.join(none)}."] if none else [])
    return {"test": f"Exploratory factor analysis (maximum likelihood, {rotation if k > 1 else 'one factor'})", "factors": k, "kmo": {"overall": kmo, "items": dict(zip(items, each))}, "bartlett": {"chi2": chi, "df": p * (p - 1) // 2, "p": st.chi2.sf(chi, p * (p - 1) / 2)},
            "eigenvalues": eig, "parallel_analysis": {"random_95th_percentile": sim, "suggested_factors": suggested, "seed": seed}, "loadings": [{"item": nm, "loadings": L[i], "uniqueness": f["uniqueness"][i]} for i, nm in enumerate(items)],
            "factor_correlations": phi if k > 1 and rotation == "oblimin" else None, "statistic": {"chi2": c2} if dfree else None, "df": dfree, **({"p": st.chi2.sf(c2, dfree)} if dfree else {}), "n": n, "assumptions": [],
            "advice": adv + ["Naming a factor is an interpretation. Confirm the structure with a new sample (sem).", "Answers on scales with fewer than five points are not continuous; polychoric correlations suit them better."]}


# ---- Structural equation models

def parse_model(text: str) -> list[tuple[str, str, str, float | None]]:
    """Lines of 'lhs op rhs + rhs' with op =~ (measured by), ~ (regressed on) or ~~ (covaries). A number and * fixes a value."""
    out = []
    for raw in re.split(r"[\n;]", text or ""):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"([A-Za-z_][\w.]*)\s*(=~|~~|~)\s*(.+)", line)
        if not m:
            raise PhdriError("bad_model", f"Cannot read the line '{line}'.", "Use lines such as 'f =~ a + b + c', 'y ~ f + x' or 'a ~~ b'.")
        for t in m[3].split("+"):
            r = re.fullmatch(r"\s*(?:(-?\d+(?:\.\d+)?)\s*\*\s*)?([A-Za-z_][\w.]*)\s*", t)
            if not r:
                raise PhdriError("bad_model", f"Cannot read '{t.strip()}' in '{line}'.", "Labels, constraints, interactions and intercepts are not supported. Use lavaan in R for them.")
            out.append((m[1], m[2], r[2], float(r[1]) if r[1] else None))
    if not out:
        raise PhdriError("bad_model", "The model is empty.")
    return out


def sem(df, model, alpha=.05):
    """Confirmatory factor analysis, path analysis and SEM by normal-theory maximum likelihood, with lavaan's defaults."""
    np, pd, st = _np()
    opt = need("scipy.optimize", "scipy")
    rel = parse_model(model)
    if len({r[:3] for r in rel}) < len(rel):
        raise PhdriError("bad_model", "A relationship is written twice.")
    latent = list(dict.fromkeys(l for l, op, _, _ in rel if op == "=~"))
    clash = [l for l in latent if l in df.columns]
    if clash:
        raise PhdriError("bad_model", f"{clash} are both factors and columns.", "Give each factor a name that is not a column.")
    seen = list(dict.fromkeys(v for l, _, r, _ in rel for v in (l, r)))
    obs = [v for v in seen if v not in latent]
    d = _cols(df, *obs)
    _numeric(d, *obs)
    n, p = len(d), len(obs)
    V = obs + latent
    ix, q = {v: i for i, v in enumerate(V)}, len(V)
    preds, outs, ind = {r for _, op, r, _ in rel if op == "~"}, list(dict.fromkeys(l for l, op, _, _ in rel if op == "~")), {r for _, op, r, _ in rel if op == "=~"}
    endo = set(outs) | ind
    exo_obs = [v for v in obs if v not in endo]
    for v in exo_obs:
        if any(op == "~~" and v in (l, r) for l, op, r, _ in rel):
            raise PhdriError("bad_model", f"'{v}' is an observed predictor; its variance and covariances are taken from the data.", "Leave it out of ~~ lines.")
    S = np.cov(d.to_numpy(float).T, ddof=0).reshape(p, p)
    if (np.diag(S) <= 0).any():
        raise PhdriError("no_variation", "A variable does not vary.")
    sg, ldS = np.linalg.slogdet(S)
    if sg <= 0 or np.linalg.cond(S / np.sqrt(np.outer(np.diag(S), np.diag(S)))) > 1e10:
        raise PhdriError("collinear", "Some variables are exact combinations of others.")
    A0, P0, free = np.zeros((q, q)), np.zeros((q, q)), []  # free: (matrix, i, j, name, op, start)

    def cov(a, b, value=None):
        i, j = ix[a], ix[b]
        if value is not None:
            P0[i, j] = P0[j, i] = value
        else:
            start = 0.0 if a != b else (.5 * S[i, i] if a in obs else .1 * S[ix[marker[a]], ix[marker[a]]])
            free.append(("P", i, j, a, "~~", b, start))

    marker = {}
    for l, op, r, val in rel:
        if op == "=~":
            if l not in marker:
                marker[l] = r if r in obs else next((x for a, o, x, _ in rel if a == r and o == "=~"), r)
                if val is None and not any(a == l and o == "=~" and v == 1 for a, o, _, v in rel):
                    val = 1.0
            if val is None:
                m0 = ix[marker[l]]
                free.append(("A", ix[r], ix[l], l, op, r, float(np.sign(S[m0, ix[r]]) or 1) * math.sqrt(S[ix[r], ix[r]] / S[m0, m0]) if r in obs and marker[l] in obs else 1.0))
            else:
                A0[ix[r], ix[l]] = val
        elif op == "~":
            free.append(("A", ix[l], ix[r], l, op, r, 0.0)) if val is None else A0.__setitem__((ix[l], ix[r]), val)
    given = {frozenset((l, r)) for l, op, r, _ in rel if op == "~~"}
    for l, op, r, val in rel:
        if op == "~~":
            cov(l, r, val)
    for v in V:
        if v not in exo_obs and frozenset((v,)) not in given:
            cov(v, v)
    for i, a in enumerate(exo_obs):
        for b in exo_obs[i:]:
            P0[ix[a], ix[b]] = P0[ix[b], ix[a]] = S[ix[a], ix[b]]
    auto = [[v for v in latent if v not in endo], [v for v in outs if v not in preds and v not in ind]]  # factors covary; so do the residuals of final outcomes
    for g in auto:
        for i, a in enumerate(g):
            for b in g[i + 1:]:
                if frozenset((a, b)) not in given:
                    cov(a, b)
    px, k = len(exo_obs), len(free)
    dfree = p * (p + 1) // 2 - px * (px + 1) // 2 - k
    if dfree < 0:
        raise PhdriError("not_identified", f"The model has {k} free values and only {k + dfree} pieces of information.", "Add indicators or remove relationships.")
    if n < max(50, 2 * k):
        raise PhdriError("too_few_cases", f"{n} complete rows are too few for {k} free values.")
    I = np.eye(q)

    def build(t):
        A, P = A0.copy(), P0.copy()
        for x, (m, i, j, *_) in zip(t, free):
            if m == "A":
                A[i, j] = x
            else:
                P[i, j] = P[j, i] = x
        B = np.linalg.inv(I - A)
        return B, P, B @ P @ B.T

    def derivs(B, E):
        out = []
        for m, i, j, *_ in free:
            D = np.outer(B[:, i], E[j]) if m == "A" else np.outer(B[:, i], B[:, j])
            D = D + D.T if m == "A" or i != j else D
            out.append(D[:p, :p])
        return out

    def loss(t):
        try:
            B, P, E = build(t)
        except np.linalg.LinAlgError:
            return 1e10, np.zeros(k)
        G = E[:p, :p]
        s, ld = np.linalg.slogdet(G)
        if s <= 0 or not np.isfinite(ld):
            return 1e10, np.zeros(k)
        W = np.linalg.inv(G)
        M = W - W @ S @ W
        return float(ld + (S * W).sum() - ldS - p), np.array([(M * D).sum() for D in derivs(B, E)])

    def info(t):
        B, P, E = build(t)
        W = np.linalg.inv(E[:p, :p])
        WD = [W @ D for D in derivs(B, E)]
        return .5 * n * np.array([[(a * b.T).sum() for b in WD] for a in WD])

    t = np.array([f[-1] for f in free], float)
    scale = np.array([math.sqrt(S[min(i, p - 1), min(i, p - 1)]) if m == "P" else 1.0 for m, i, *_ in free]) ** 2
    if k:
        r = opt.minimize(lambda u: (lambda f, g: (f, g * scale))(*loss(u * scale)), t / scale, jac=True, method="BFGS", options={"maxiter": 5000, "gtol": 1e-7})
        t = r.x * scale
        for _ in range(100):  # Fisher scoring settles the last digits
            f, g = loss(t)
            try:
                step = np.linalg.solve(info(t), -.5 * n * g)
            except np.linalg.LinAlgError as exc:
                raise PhdriError("not_identified", "Some values cannot be told apart from the data.", "Each factor needs three indicators, or two and a link to something else.") from exc
            h = 1.0
            while h > 1e-6 and loss(t + h * step)[0] > f + 1e-12:
                h /= 2
            if h <= 1e-6:
                break
            t = t + h * step
            if np.abs(h * step / scale).max() < 1e-9:
                break
        f, g = loss(t)
        N = info(t)
        dn = np.sqrt(np.abs(np.diag(N)))
        if (dn == 0).any() or np.linalg.cond(N / np.outer(dn, dn)) > 1e12:
            raise PhdriError("not_identified", "Some values cannot be told apart from the data.", "Each factor needs three indicators, or two and a link to something else.")
        if f >= 1e9 or np.abs(g * scale).max() > 1e-4:
            raise PhdriError("no_convergence", "The estimation did not converge, so no result is given.", "Check the model, or put the variables on similar scales.")
        se = np.sqrt(np.diag(np.linalg.inv(N)))
    else:
        f, se = loss(t)[0], np.zeros(0)
    B, P, E = build(t)
    G, sd, z = E[:p, :p], np.sqrt(np.clip(np.diag(E), 1e-300, None)), st.norm.ppf(1 - alpha / 2)
    rows, params = [], {(m, i, j): c for c, (m, i, j, *_) in enumerate(free)}

    def std(m, i, j, v):
        if m == "A":
            return v * sd[j] / sd[i]
        return v / math.sqrt(P[i, i] * P[j, j]) if i != j and P[i, i] > 0 and P[j, j] > 0 else v / sd[i] ** 2
    for c, (m, i, j, a, op, b, _) in enumerate(free):
        rows.append({"lhs": a, "op": op, "rhs": b, "estimate": t[c], "se": se[c], "z": t[c] / se[c], "p": 2 * st.norm.sf(abs(t[c] / se[c])), "ci": [t[c] - z * se[c], t[c] + z * se[c]], "standardised": std(m, i, j, t[c])})
    for l, op, r, val in rel:
        i, j = (ix[r], ix[l]) if op == "=~" else (ix[l], ix[r])
        m = "P" if op == "~~" else "A"
        if (m, i, j) not in params:
            v = (P if m == "P" else A0)[i, j]
            rows.append({"lhs": l, "op": op, "rhs": r, "estimate": float(v), "fixed": True, "standardised": std(m, i, j, v)})
    rank = {"=~": 0, "~": 1, "~~": 2}
    rows.sort(key=lambda r: rank[r["op"]])
    ox = [ix[v] for v in exo_obs]
    ldx = np.linalg.slogdet(S[np.ix_(ox, ox)])[1] if ox else 0.0
    chi, base, bdf = n * max(f, 0.0), n * (np.log(np.diag(S)).sum() - (np.log(np.diag(S))[ox].sum() - ldx if ox else 0) - ldS), p * (p - 1) // 2 - px * (px - 1) // 2
    dm, db = max(chi - dfree, 0), max(base - bdf, chi - dfree, 0)
    cfi = 1 - dm / db if db > 0 else 1.0
    tli = ((base / bdf) - (chi / dfree)) / ((base / bdf) - 1) if dfree and bdf and base != bdf else 1.0
    nc = lambda pr: 0.0 if st.chi2.cdf(chi, dfree) < pr else opt.brentq(lambda l: st.ncx2.cdf(chi, dfree, l) - pr if l else st.chi2.cdf(chi, dfree) - pr, 0, 10 * chi + 100)
    rm = lambda l: math.sqrt(max(l, 0) / (n * dfree))
    dS = np.sqrt(np.diag(S))
    res = (S - G) / np.outer(dS, dS)
    low = np.tril_indices(p)
    ll = lambda L, tr, m: -.5 * n * (m * math.log(2 * math.pi) + L + tr)
    logl = ll(np.linalg.slogdet(G)[1], (S * np.linalg.inv(G)).sum(), p) - (ll(ldx, px, px) if px else 0)
    neg = [r["lhs"] for r in rows if r["op"] == "~~" and r["lhs"] == r["rhs"] and r["estimate"] < 0]
    big = sorted(((abs(res[i, j]), obs[i], obs[j], res[i, j]) for i, j in zip(*low) if i != j), reverse=True)[:5]
    adv = ([f"Negative variance for {', '.join(neg)}: the solution is not proper. Do not interpret it."] if neg else []) + (["Fewer than 200 cases: fit indices and standard errors are uncertain."] if n < 200 else [])
    r2 = {v: 1 - P[ix[v], ix[v]] / E[ix[v], ix[v]] for v in V if v in endo}
    return {"test": "Structural equation model (maximum likelihood)", "statistic": {"chi2": chi}, "df": dfree, **({"p": st.chi2.sf(chi, dfree)} if dfree else {}), "parameters": rows, "r_squared": r2,
            "fit": {"cfi": cfi, "tli": tli, "rmsea": rm(chi - dfree) if dfree else 0.0, "rmsea_ci90": [rm(nc(.95)), rm(nc(.05))] if dfree else None, "srmr": math.sqrt((res[low] ** 2).mean()), "aic": -2 * logl + 2 * k, "bic": -2 * logl + k * math.log(n), "log_likelihood": logl},
            "largest_residual_correlations": [{"between": [a, b], "residual": v} for _, a, b, v in big], "free_values": k, "n": n, "assumptions": [{"test": "Multivariate normality", "note": "assumed; robust corrections are not computed"}],
            "added_by_default": [f"{a} ~~ {b}" for m, i, j, a, op, b, _ in free if op == "~~" and frozenset((a, b)) not in given and a != b],
            "advice": adv + ["Cut-offs such as CFI .95 or RMSEA .06 are rough guides, not tests.", "Good fit does not show that the arrows are right. Other models can fit as well.", "If you change the model after seeing the fit, call it exploratory and test it on new data."] + (["The model has no spare information (df = 0), so its fit cannot be tested."] if not dfree else [])}
