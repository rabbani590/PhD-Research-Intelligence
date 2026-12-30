"""Simulation: models written as equations, with solver checks, calibration, sensitivity, uncertainty, validation and grid convergence.

Every table written here is marked as simulated, and simulated values are refused where measured data are needed.
"""
from __future__ import annotations

import ast
import math
import time
import operator

from .common import PhdriError, check_path, clean, need, read_json, validate, write_atomic, write_table
from .writer import blank, fill, table, write

NOTE = "These values are simulated. They follow from the equations and the inputs and are not observations. Agreement with data in one range does not show that the model holds elsewhere."
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod}
_CMP = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
_FUN = ("sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "exp", "log", "log10", "sqrt", "abs", "where", "minimum", "maximum", "sign", "floor")

LIMIT = 120  # seconds for one run


def load(path) -> dict:
    return check(read_json(path))


def compile_expr(text: str, names: set):
    """Turn an expression into a function of a dict. Only arithmetic, comparisons and the listed functions are possible."""
    np = need("numpy")
    if len(str(text)) > 2000:
        raise PhdriError("bad_expression", "The expression is longer than 2,000 characters.", "Split it into states or outputs.")
    try:
        tree = ast.parse(str(text).replace("^", "**").strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise PhdriError("bad_expression", f"'{text}' is not a valid expression.", "Write for example: r*N*(1 - N/K)") from exc

    def go(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            v = float(n.value)
            return lambda e: v
        if isinstance(n, ast.Name):
            if n.id in ("pi", "e") and n.id not in names:
                v = getattr(math, n.id)
                return lambda e: v
            if n.id not in names:
                raise PhdriError("unknown_name", f"'{n.id}' in '{text}' is not defined.", "Names known here: " + ", ".join(sorted(names)))
            return lambda e, k=n.id: e[k]
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            f, a, b = _OPS[type(n.op)], go(n.left), go(n.right)
            if f is operator.pow:
                return lambda e: np.power(np.asarray(a(e), float), b(e))
            return lambda e: f(np.asarray(a(e))[()], b(e))  # a numpy number, so that x/0 gives inf
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            a, s = go(n.operand), -1 if isinstance(n.op, ast.USub) else 1
            return lambda e: s * a(e)
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _CMP:
            f, a, b = _CMP[type(n.ops[0])], go(n.left), go(n.comparators[0])
            return lambda e: f(a(e), b(e))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in (*_FUN, "min", "max") and not n.keywords:
            nm = {"min": "minimum", "max": "maximum"}.get(n.func.id, n.func.id)
            if len(n.args) != {"where": 3, "minimum": 2, "maximum": 2}.get(nm, 1):
                raise PhdriError("bad_expression", f"{n.func.id} has the wrong number of values in '{text}'.")
            f, xs = getattr(np, nm), [go(a) for a in n.args]
            return lambda e: f(*(x(e) for x in xs))
        raise PhdriError("bad_expression", f"'{ast.unparse(n)}' is not allowed in '{text}'.", "Use numbers, names, + - * / ^ %, comparisons inside where(), and: " + ", ".join(_FUN))
    return go(tree)


def check(m: dict) -> dict:
    validate(m, "simulation")
    st, pa = set(m.get("states") or {}), set(m["parameters"])
    if m["kind"] != "formula" and (not st or not m.get("time")):
        raise PhdriError("invalid_input", f"A model of kind '{m['kind']}' needs states and time.")
    if m["kind"] == "formula" and st:
        raise PhdriError("invalid_input", "A formula has no states.", "Use kind 'ode' or 'map'.")
    clash = (st & pa) | ((st | pa) & {"t", *_FUN, "min", "max"})
    if clash:
        raise PhdriError("invalid_input", f"These names are used twice or are reserved: {sorted(clash)}")
    t = m.get("time") or {}
    if t and t["end"] <= t.get("start", 0):
        raise PhdriError("invalid_input", "The end time must be after the start.")
    for k, p in m["parameters"].items():
        if "low" in p and "high" in p and not p["low"] < p["high"]:
            raise PhdriError("invalid_input", f"{k}: low must be below high.")
    _Model(m)
    return m


class _Model:
    def __init__(self, m):
        self.m, self.np = m, need("numpy")
        self.states, self.pars = list(m.get("states") or {}), list(m["parameters"])
        every = {*self.states, *self.pars, "t"}
        self.f = [compile_expr(m["states"][s]["equation"], every) for s in self.states]
        self.start = [compile_expr(m["states"][s]["initial"], set(self.pars)) for s in self.states]
        self.out = {k: compile_expr(v, every) for k, v in m["outputs"].items()}
        t = m.get("time") or {"end": 0}
        if t["end"] - t.get("start", 0) > 1e6 and m["kind"] == "map":
            raise PhdriError("invalid_input", "A map is limited to a million steps.")
        self.t = self.np.linspace(t.get("start", 0), t["end"], t.get("points", 101)) if m["kind"] == "ode" else self.np.arange(int(t.get("start", 0)), int(t["end"]) + 1).astype(float) if m["kind"] == "map" else self.np.array([0.0])

    def run(self, over=None, tight=1.0, times=None):
        """Outputs over time. over replaces parameter values; tight divides the solver tolerances."""
        np = self.np
        p = {k: float(v["value"]) for k, v in self.m["parameters"].items()} | (over or {})
        T = self.t if times is None else np.asarray(times, float)
        with np.errstate(all="ignore"):
            if self.m["kind"] == "formula":
                Y = np.empty((0, len(T)))
            else:
                y0 = np.array([float(f(p)) for f in self.start])
                if self.m["kind"] == "ode":
                    s = self.m.get("solver") or {}
                    from scipy.integrate import solve_ivp

                    stop, lost = time.monotonic() + LIMIT, 0

                    def rhs(t, y):
                        nonlocal lost
                        d = [float(f({**p, "t": t, **dict(zip(self.states, y))})) for f in self.f]
                        lost += not all(map(math.isfinite, d))
                        if lost > 200:  # a solver can try such steps for ever
                            raise PhdriError("not_finite", f"The equations give no finite number near t = {t:.4g}.", "Check units, signs and starting values.")
                        if time.monotonic() > stop:
                            raise PhdriError("solver_failed", f"One run took longer than {LIMIT} seconds and stopped at t = {t:.4g}.", "Try method BDF or Radau, or a shorter time.")
                        return d

                    r = solve_ivp(rhs, (min(self.t[0], T[0]), max(T[-1], self.t[0] + 1e-12)), y0, t_eval=T, method=s.get("method", "LSODA"), rtol=max(s.get("rtol", 1e-6) / tight, 3e-14), atol=s.get("atol", 1e-9) / tight)
                    if not r.success or r.y.shape[1] != len(T):
                        raise PhdriError("solver_failed", f"The solver stopped: {r.message}", "Look for a division by zero, a stiff model (try method BDF or Radau) or values that grow without limit.")
                    Y = r.y
                else:
                    Y, y = [], y0
                    for k in range(int(T[-1] - self.t[0]) + 1):
                        Y.append(y)
                        e = {**p, "t": self.t[0] + k, **dict(zip(self.states, y))}
                        y = np.array([float(f(e)) for f in self.f])
                    Y = np.array(Y).T[:, (T - self.t[0]).astype(int)]
            e = {**p, "t": T, **{s: Y[i] for i, s in enumerate(self.states)}}
            O = {k: np.broadcast_to(np.asarray(f(e), float), T.shape) for k, f in self.out.items()}
        bad = [k for k, v in O.items() if not np.isfinite(v).all()]
        if bad:
            raise PhdriError("not_finite", f"The output {bad} is not a finite number everywhere.", "Check units, signs and starting values.")
        return T, O


def run(m: dict, out=None) -> dict:
    """Solve the model once and repeat with far stricter tolerances to see whether the solver error matters."""
    check(m)
    M = _Model(m)
    np = M.np
    T, O = M.run()
    ver = None
    if m["kind"] == "ode":
        _, S = M.run(tight=1000)
        ver = {k: float(np.max(np.abs(O[k] - S[k])) / max(np.max(np.abs(S[k])), 1e-300)) for k in O}
    pars = m["parameters"]
    r = {"title": m["title"], "kind": m["kind"], "points": len(T), "outputs": {k: {"first": v[0], "last": v[-1], "minimum": v.min(), "maximum": v.max(), "mean": v.mean()} for k, v in O.items()},
         "solver_check": None if ver is None else {"largest_relative_change_with_tolerances_1000_times_stricter": ver, "passed": max(ver.values()) < 1e-3}, "parameters_without_a_source": [k for k, p in pars.items() if not p.get("source")], "assumed_parameters": [k for k, p in pars.items() if "assum" in (p.get("source") or "").lower()],
         "missing_in_the_description": [w for k, w in (("purpose", "purpose"), ("assumptions", "assumptions")) if not m.get(k)], "data_kind": "simulated", "note": NOTE}
    if out:
        r["file"] = str(write_table([{"t": T[i], **{k: v[i] for k, v in O.items()}, "data_kind": "simulated"} for i in range(len(T))], out))
    return clean(r)


# ---- one number out of a run

def _target(m, output, at):
    if output is None:
        if len(m["outputs"]) > 1:
            raise PhdriError("invalid_input", "Name one output.", "Outputs: " + ", ".join(m["outputs"]))
        output = next(iter(m["outputs"]))
    if output not in m["outputs"]:
        raise PhdriError("invalid_input", f"No output '{output}'.", "Outputs: " + ", ".join(m["outputs"]))
    how = {"last": lambda v: v[-1], "maximum": lambda v: v.max(), "minimum": lambda v: v.min(), "mean": lambda v: v.mean()}
    if at not in how:
        raise PhdriError("invalid_input", "at must be last, maximum, minimum or mean.")
    return output, how[at]


def _spread(m, need_all=False):
    """Parameters that vary, with a function from (0, 1) to a value."""
    from scipy import stats as st

    out = {}
    for k, p in m["parameters"].items():
        d = p.get("distribution") or ("uniform" if "low" in p and "high" in p else None)
        if not d:
            continue
        if d in ("uniform", "triangular") and not ("low" in p and "high" in p) or d in ("normal", "lognormal") and "sd" not in p:
            raise PhdriError("invalid_input", f"{k}: '{d}' needs " + ("low and high." if d in ("uniform", "triangular") else "sd."))
        if d == "lognormal" and p["value"] <= 0 or d == "triangular" and not p["low"] <= p["value"] <= p["high"]:
            raise PhdriError("invalid_input", f"{k}: the value does not fit a {d} distribution.")
        out[k] = {"uniform": lambda u, p=p: p["low"] + u * (p["high"] - p["low"]), "triangular": lambda u, p=p: st.triang.ppf(u, (p["value"] - p["low"]) / (p["high"] - p["low"]), p["low"], p["high"] - p["low"]),
                  "normal": lambda u, p=p: st.norm.ppf(u, p["value"], p["sd"]), "lognormal": lambda u, p=p: st.lognorm.ppf(u, p["sd"], scale=p["value"])}[d]
    if not out:
        raise PhdriError("invalid_input", "No parameter has a range or distribution.", "Give low and high, or a distribution with sd, for each uncertain parameter.")
    return out


def _many(M, names, X, output, pick, limit=200000):
    np = M.np
    if len(X) > limit:
        raise PhdriError("invalid_input", f"{len(X)} runs were asked for.", "Lower samples.")
    if M.m["kind"] == "formula":  # all runs in one step
        p = {k: float(v["value"]) for k, v in M.m["parameters"].items()} | {k: X[:, i] for i, k in enumerate(names)}
        with np.errstate(all="ignore"):
            y = np.broadcast_to(np.asarray(M.out[output]({**p, "t": 0.0}), float), (len(X),)).copy()
    else:
        y = np.array([pick(M.run(dict(zip(names, map(float, x))))[1][output]) for x in X])
    if not np.isfinite(y).all():
        raise PhdriError("not_finite", f"{int((~np.isfinite(y)).sum())} runs gave no finite value.", "Narrow the ranges to values for which the model holds.")
    return y


def sensitivity(m: dict, method="sobol", output=None, at="last", samples=1024, seed=0, boot=500) -> dict:
    """Which inputs matter. morris: screening by one-at-a-time steps. sobol: share of variance, alone (first) and with interactions (total)."""
    check(m)
    M, (output, pick), sp = _Model(m), _target(m, output, at), _spread(m)
    np, names, k = M.np, list(sp), len(sp)
    if method == "morris":
        R, L = max(10, min(samples, 500)), 4
        rng, step = np.random.default_rng(seed), L / (2 * (L - 1))
        X, order = [], []
        for _ in range(R):
            x = rng.integers(0, L // 2, k) / (L - 1)
            perm = rng.permutation(k)
            X.append(x.copy())
            for j in perm:
                x = x.copy()
                x[j] += step
                X.append(x)
            order.append(perm)
        U = np.clip(np.array(X), 0, 1)
        U = np.where((U == 0) | (U == 1), np.clip(U, 1e-3, 1 - 1e-3), U) if any((m["parameters"][n].get("distribution") or "uniform") in ("normal", "lognormal") for n in names) else U
        Y = _many(M, names, np.column_stack([sp[n](U[:, i]) for i, n in enumerate(names)]), output, pick).reshape(R, k + 1)
        E = np.zeros((R, k))
        for r in range(R):
            for s, j in enumerate(order[r]):
                E[r, j] = (Y[r, s + 1] - Y[r, s]) / step
        rows = [{"parameter": n, "mu_star": np.abs(E[:, i]).mean(), "mu": E[:, i].mean(), "sigma": E[:, i].std(ddof=1)} for i, n in enumerate(names)]
        rows.sort(key=lambda r: -r["mu_star"])
        return clean({"method": "Morris screening", "output": output, "at": at, "runs": R * (k + 1), "seed": seed, "parameters": rows, "data_kind": "simulated", "note": "mu_star ranks influence over the given ranges. A large sigma means interactions or a curved effect. The ranking depends on the ranges. " + NOTE})
    if method != "sobol":
        raise PhdriError("invalid_input", "method must be sobol or morris.")
    from scipy.stats import qmc

    n = 2 ** max(6, math.ceil(math.log2(samples)))
    U = np.clip(qmc.Sobol(2 * k, seed=seed).random(n), 1e-9, 1 - 1e-9)
    sc = lambda V: np.column_stack([sp[nm](V[:, i]) for i, nm in enumerate(names)])
    A, B = U[:, :k], U[:, k:]
    blocks = [A, B] + [np.column_stack([B[:, j] if j == i else A[:, j] for j in range(k)]) for i in range(k)]
    Y = _many(M, names, np.vstack([sc(b) for b in blocks]), output, pick).reshape(k + 2, n)
    ya, yb, yi = Y[0], Y[1], Y[2:]
    if np.var(np.concatenate([ya, yb])) <= 1e-24 * max(1, np.mean(ya) ** 2):
        raise PhdriError("no_variation", "The output does not change over the given ranges.")

    def idx(s):
        v = np.var(np.concatenate([ya[s], yb[s]]))
        return np.array([[np.mean(yb[s] * (yi[i][s] - ya[s])) / v, .5 * np.mean((ya[s] - yi[i][s]) ** 2) / v] for i in range(k)])  # Saltelli 2010; Jansen 1999

    mu = np.mean(np.concatenate([ya, yb]))
    ya, yb, yi = ya - mu, yb - mu, yi - mu
    S, rng = idx(slice(None)), np.random.default_rng(seed)
    bs = np.array([idx(rng.integers(0, n, n)) for _ in range(boot)])
    lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
    rows = [{"parameter": nm, "first": S[i, 0], "first_ci95": [lo[i, 0], hi[i, 0]], "total": S[i, 1], "total_ci95": [lo[i, 1], hi[i, 1]]} for i, nm in enumerate(names)]
    rows.sort(key=lambda r: -r["total"])
    wide = max(hi[:, 1] - lo[:, 1]) > .2
    return clean({"method": "Sobol indices", "output": output, "at": at, "runs": n * (k + 2), "seed": seed, "parameters": rows, "sum_of_first": S[:, 0].sum(), "precise_enough": not wide, "data_kind": "simulated",
                  "note": "First is the share of variance explained alone, total includes interactions. Inputs are treated as independent. The shares depend on the ranges you gave. " + ("The intervals are wide: raise samples. " if wide else "") + NOTE})


def uncertainty(m: dict, output=None, at="last", samples=2000, seed=0, threshold=None, out=None) -> dict:
    """Spread of the output when uncertain inputs vary together (Latin hypercube)."""
    check(m)
    from scipy.stats import qmc

    M, (output, pick), sp = _Model(m), _target(m, output, at), _spread(m)
    np, names = M.np, list(sp)
    samples = max(100, min(samples, 50000))
    U = np.clip(qmc.LatinHypercube(len(names), seed=seed).random(samples), 1e-9, 1 - 1e-9)
    X = np.column_stack([sp[n](U[:, i]) for i, n in enumerate(names)])
    y = _many(M, names, X, output, pick)
    r = {"output": output, "at": at, "runs": samples, "seed": seed, "varied": names, "fixed": [k for k in m["parameters"] if k not in names], "mean": y.mean(), "sd": y.std(ddof=1), "median": np.median(y), "interval_90": np.quantile(y, [.05, .95]), "interval_95": np.quantile(y, [.025, .975]), "minimum": y.min(), "maximum": y.max(), "data_kind": "simulated",
         "note": "The interval holds the uncertainty of the inputs that you described. It leaves out errors in the equations and links between inputs. " + NOTE}
    if threshold is not None:
        r["share_above_threshold"] = {"threshold": threshold, "share": float((y > threshold).mean())}
    if out:
        r["file"] = str(write_table([{**dict(zip(names, x)), output: v, "data_kind": "simulated"} for x, v in zip(X, y)], out))
    return clean(r)


# ---- against measured data

def _measured(path, columns, sheet=None):
    from .datasets import load_data, provenance

    df = load_data(path, sheet)
    if "data_kind" in df.columns and df["data_kind"].astype(str).str.lower().str.contains("simulat").any():
        raise PhdriError("simulated_data", "This file holds simulated values.", "Calibration and validation need measurements. To test the method on known answers, remove the mark on purpose and say so in the report.")
    bad = [c for c in columns if c not in df.columns]
    if bad:
        raise PhdriError("unknown_column", f"No such column(s): {bad}", f"Columns: {list(df.columns)}")
    return df, provenance(path, df)


def fit_metrics(obs, sim) -> dict:
    np = need("numpy")
    o, s = np.asarray(obs, float), np.asarray(sim, float)
    e, ss = s - o, ((o - o.mean()) ** 2).sum()
    return {"n": len(o), "rmse": math.sqrt((e ** 2).mean()), "mae": np.abs(e).mean(), "bias": e.mean(), "largest_error": np.abs(e).max(), "nash_sutcliffe": 1 - (e ** 2).sum() / ss if ss else None, "correlation": np.corrcoef(o, s)[0, 1] if len(o) > 2 and o.std() and s.std() else None, "rmse_relative_to_range": math.sqrt((e ** 2).mean()) / np.ptp(o) if np.ptp(o) else None}


def calibrate(m: dict, path, output=None, free=None, time="t", observed=None, holdout=0.0, starts=8, seed=0, sheet=None, out=None) -> dict:
    """Fit chosen parameters to measurements by least squares from several starting points."""
    check(m)
    if m["kind"] == "formula":
        raise PhdriError("invalid_input", "Calibration over time needs an ode or map model.", "For a formula use a regression: stats model.")
    M, (output, _) = _Model(m), _target(m, output, "last")
    np, obs = M.np, observed or output
    df, prov = _measured(path, [time, obs], sheet)
    d = df[[time, obs]].dropna().sort_values(time)
    T, y = d[time].to_numpy(float), d[obs].to_numpy(float)
    free = free or [k for k, p in m["parameters"].items() if "low" in p and "high" in p]
    bad = [k for k in free if k not in m["parameters"] or not {"low", "high"} <= set(m["parameters"][k])]
    if bad or not free:
        raise PhdriError("invalid_input", f"Parameters to fit need low and high: {bad or 'none given'}")
    if T[0] < M.t[0] or m["kind"] == "map" and (T % 1).any():
        raise PhdriError("invalid_input", "Measurement times lie before the start of the model" if T[0] < M.t[0] else "A step model needs whole-number times.")
    cut = len(T) - int(round(holdout * len(T)))
    if not 0 <= holdout < .6 or cut <= len(free) + 1:
        raise PhdriError("too_few_cases", f"{cut} measurements are too few for {len(free)} parameter(s).")
    from scipy.optimize import least_squares
    from scipy.stats import qmc, t as tdist

    uT, inv = np.unique(T, return_inverse=True)
    sim = lambda p, rows: M.run(dict(zip(free, map(float, p))), times=np.concatenate([[M.t[0]], uT[uT > M.t[0]]]))[1][output][(inv + (0 if uT[0] == M.t[0] else 1))[rows]]
    tr, te = np.arange(cut), np.arange(cut, len(T))
    lo, hi = (np.array([m["parameters"][k][w] for k in free], float) for w in ("low", "high"))
    S = lo + qmc.LatinHypercube(len(free), seed=seed).random(max(1, min(starts, 100))) * (hi - lo)
    S[0] = np.clip([m["parameters"][k]["value"] for k in free], lo, hi)
    fits, broke = [], 0
    for s in S:
        try:
            fits.append(least_squares(lambda p: sim(p, tr) - y[tr], s, bounds=(lo, hi), x_scale=hi - lo))
        except PhdriError:
            broke += 1
    if not fits:
        raise PhdriError("solver_failed", "No starting point could be solved.", "Narrow the ranges.")
    best = min(fits, key=lambda f: f.cost)
    n, k = cut, len(free)
    J, s2 = best.jac, 2 * best.cost / (n - k)
    H = J.T @ J
    warn, cov = [], None
    if np.linalg.cond(H / np.outer(np.sqrt(np.diag(H)) + 1e-300, np.sqrt(np.diag(H)) + 1e-300)) > 1e8:
        warn.append("The data cannot tell the parameters apart. Fix one of them from another source, or measure something else.")
    else:
        cov = np.linalg.inv(H) * s2
    se = np.sqrt(np.diag(cov)) if cov is not None else [None] * k
    q = tdist.ppf(.975, n - k)
    rows = [{"parameter": nm, "estimate": best.x[i], "standard_error": se[i], "ci95": [best.x[i] - q * se[i], best.x[i] + q * se[i]] if cov is not None else None, "at_limit": bool(min(best.x[i] - lo[i], hi[i] - best.x[i]) < 1e-4 * (hi[i] - lo[i]))} for i, nm in enumerate(free)]
    warn += [f"'{r['parameter']}' ended at the edge of its range. The range or the model may be wrong." for r in rows if r["at_limit"]]
    if cov is not None:
        c = cov / np.outer(se, se)
        warn += [f"'{free[i]}' and '{free[j]}' are strongly linked (r = {c[i, j]:.2f}): different pairs fit nearly as well." for i in range(k) for j in range(i) if abs(c[i, j]) > .95]
    near = [f for f in fits if f.cost <= best.cost * 1.01 + 1e-12]
    if any(np.max(np.abs(f.x - best.x) / (hi - lo)) > .05 for f in near):
        warn.append("Clearly different values fit equally well.")
    e = y[tr] - sim(best.x, tr)
    dw = float((np.diff(e) ** 2).sum() / (e ** 2).sum()) if (e ** 2).sum() > 0 else None
    if dw is not None and dw < 1 and n >= 10:
        warn.append("Errors run in long stretches above or below zero, so the model misses a pattern and the intervals are too narrow.")
    r = {"output": output, "fitted_to": prov, "measurements_used": n, "parameters": rows, "fit": fit_metrics(y[tr], sim(best.x, tr)), "kept_back": {**fit_metrics(y[te], sim(best.x, te)), "times": [T[te[0]], T[te[-1]]]} if len(te) > 1 else None, "aic": n * math.log(max(2 * best.cost, 1e-300) / n) + 2 * (k + 1), "starts": len(S), "starts_failed": broke, "starts_reaching_best": len(near), "durbin_watson": dw, "warnings": warn,
         "note": "A good fit to the data used for fitting is not validation. " + ("" if len(te) > 1 else "Nothing was kept back. Use holdout, or better an independent experiment. ") + "Intervals assume independent errors of equal size. " + NOTE}
    if out:
        import copy
        import json

        new = copy.deepcopy(m)
        for x in rows:
            new["parameters"][x["parameter"]] |= {"value": float(x["estimate"]), "source": f"Fitted to {prov['dataset']} (sha256 {prov['dataset_sha256'][:12]})"}
        dst = check_path(out, must_exist=False)
        if dst.exists():
            raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
        r["file"] = str(write_atomic(dst, json.dumps(new, indent=2, ensure_ascii=False)))
    return clean(r)


def validate_model(m: dict, path, output=None, time="t", observed=None, tolerance=None, sheet=None) -> dict:
    """Compare the model as it stands with measurements that were not used to build it."""
    check(m)
    M, (output, _) = _Model(m), _target(m, output, "last")
    np, obs = M.np, observed or output
    df, prov = _measured(path, [time, obs], sheet)
    d = df[[time, obs]].dropna().sort_values(time)
    if len(d) < 3:
        raise PhdriError("too_few_cases", "At least three measurements are needed.")
    T, y = d[time].to_numpy(float), d[obs].to_numpy(float)
    if m["kind"] == "map" and (T % 1).any() or T[0] < M.t[0]:
        raise PhdriError("invalid_input", "The measurement times do not fit the time steps of the model.")
    u, inv = np.unique(T, return_inverse=True)
    s = M.run(times=np.concatenate([[M.t[0]], u[u > M.t[0]]]))[1][output][inv + (0 if u[0] == M.t[0] else 1)]
    reused = [k for k, p in m["parameters"].items() if prov["dataset_sha256"][:12] in (p.get("source") or "")]
    r = {"output": output, "measured": prov, **fit_metrics(y, s), "same_data_as_calibration": reused, "outside_model_time": int((T > M.t[-1]).sum())}
    if tolerance is not None:
        r["within_tolerance"] = {"tolerance": tolerance, "share": float((np.abs(s - y) <= tolerance).mean())}
    r["note"] = ("This is not a validation: the model was fitted to this file. " if reused else "") + "Set the acceptable error before you look, from the purpose of the model. A Nash-Sutcliffe value of 1 is perfect, and 0 is no better than the mean of the data. " + NOTE
    return clean(r)


def compare(candidates: list[dict]) -> dict:
    """Rank models by AICc and BIC. candidates: [{"name", "n", "parameters", "sse"}] fitted to the same data."""
    if not isinstance(candidates, list) or len(candidates) < 2 or len({c.get("n") for c in candidates}) != 1:
        raise PhdriError("invalid_input", "Give at least two models fitted to the same measurements: name, n, parameters (how many were fitted) and sse.")
    rows = []
    for c in candidates:
        n, k, sse = c["n"], c["parameters"] + 1, c["sse"]
        if n - k - 1 <= 0 or sse <= 0:
            raise PhdriError("too_few_cases", f"{c['name']}: too few measurements for this many parameters, or no error at all.")
        ll = n * math.log(sse / n)
        rows.append({"name": c["name"], "aicc": ll + 2 * k + 2 * k * (k + 1) / (n - k - 1), "bic": ll + k * math.log(n), "rmse": math.sqrt(sse / n)})
    a = min(r["aicc"] for r in rows)
    w = [math.exp(-(r["aicc"] - a) / 2) for r in rows]
    rows = sorted(({**r, "aicc_difference": r["aicc"] - a, "weight": x / sum(w)} for r, x in zip(rows, w)), key=lambda r: r["aicc"])
    return clean({"models": rows, "note": "These criteria rank the models given. They do not show that the best one is right. A difference below about 2 is weak. Prediction of new data is the stronger test."})


def grid(sizes: list[float], values: list[float], dimensions=2, theoretical_order=None, safety=1.25) -> dict:
    """Grid convergence index from three meshes, by the procedure of Celik and others (2008), for FEA and CFD results."""
    if len(sizes) != 3 or len(values) != 3 or min(sizes) <= 0 or len(set(sizes)) < 3 or dimensions not in (1, 2, 3):
        raise PhdriError("invalid_input", "Give the number of cells of three different meshes and the result on each, and 1, 2 or 3 dimensions.")
    o = sorted(range(3), key=lambda i: -sizes[i])  # finest first
    (n1, n2, n3), (f1, f2, f3) = [sizes[i] for i in o], [values[i] for i in o]
    r21, r32 = (n1 / n2) ** (1 / dimensions), (n2 / n3) ** (1 / dimensions)
    e21, e32 = f2 - f1, f3 - f2
    if e21 == 0 or e32 == 0:
        raise PhdriError("no_variation", "Two meshes gave exactly the same value.", "Check that the result was read with enough digits and that the mesh really changed.")
    s = 1 if e32 / e21 > 0 else -1
    p = 1.0
    for _ in range(200):
        try:
            q = math.log((r21 ** p - s) / (r32 ** p - s))
            new = abs(math.log(abs(e32 / e21)) + q) / math.log(r21)
        except (ValueError, ZeroDivisionError, OverflowError):
            new = None
            break
        if abs(new - p) < 1e-10:
            break
        p = .5 * p + .5 * new
    else:
        new = None
    warn = []
    if s < 0:
        warn.append("The results go up and down between meshes (oscillation), so the estimate is weak.")
    if min(r21, r32) < 1.3:
        warn.append("The meshes differ by a factor below 1.3 in cell size. Use a larger step.")
    if new is None or not .1 < p < 20:
        return clean({"converging": False, "refinement": [r21, r32], "warnings": warn + ["No order of convergence could be found. Refine further before relying on the result."], "note": NOTE})
    if theoretical_order and p > 1.5 * theoretical_order or theoretical_order and p < .5 * theoretical_order:
        warn.append(f"The observed order {p:.2f} is far from the expected {theoretical_order}. The meshes are not yet in the range where the estimate holds.")
    ext = (r21 ** p * f1 - f2) / (r21 ** p - 1)
    g21, g32 = safety * abs(e21 / f1) / (r21 ** p - 1) if f1 else None, safety * abs(e32 / f2) / (r32 ** p - 1) if f2 else None
    return clean({"converging": abs(e21) < abs(e32), "refinement": [r21, r32], "observed_order": p, "extrapolated_value": ext, "relative_error_finest": abs(e21 / f1) if f1 else None, "gci_fine": g21, "gci_coarse": g32, "asymptotic_ratio": g32 / (r21 ** p * g21) if g21 and g32 else None, "warnings": warn,
                  "reads": f"The value on the finest mesh, {f1:g}, has an estimated numerical uncertainty of {100 * g21:.2f}%." if g21 is not None else None, "note": "This covers the error of the mesh only, not the equations, the boundary conditions or the turbulence model. " + NOTE})


# ---- code and plan

def code(m: dict, language: str) -> dict:
    """The same model as a script for Python, MATLAB or R, to repeat the run independently."""
    import re

    check(m)
    lang = language.lower()
    if lang not in ("python", "matlab", "r"):
        raise PhdriError("invalid_input", "language must be python, matlab or r.")
    st, pa, t = m.get("states") or {}, m["parameters"], m.get("time") or {}
    py = lang == "python"

    def e(x, pre=""):
        x = str(x).replace("^", "**")
        tree = ast.unparse(ast.parse(x.strip(), mode="eval"))
        if py:
            return re.sub(r"\b(" + "|".join((*_FUN, "min", "max", "pi")) + r")\b(?=\(|\b)", lambda k: "np." + {"min": "minimum", "max": "maximum"}.get(k[1], k[1]), tree)
        ren = {"matlab": {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "minimum": "min", "maximum": "max"}, "r": {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "minimum": "pmin", "maximum": "pmax", "min": "pmin", "max": "pmax", "where": "ifelse", "%": "%%"}}[lang]
        out = tree.replace("**", ".^" if lang == "matlab" else "^")
        if lang == "matlab":
            out = re.sub(r"(?<!\.)([*/])", r".\1", out)
            out = re.sub(r"\be\b", "exp(1)", out) if "e" not in {*st, *pa} else out
        for a, b in ren.items():
            out = out.replace(a, b) if a == "%" else re.sub(rf"\b{a}\b(?=\()", b, out)
        return out

    c = {"python": "#", "r": "#", "matlab": "%"}[lang]
    head = [f"{c} {re.sub(chr(10), ' ', m['title'])}", f"{c} Written from the model description. Output is simulated, not measured.", ""]
    ps = [f"{k} = {v['value']!r}" + {"matlab": ";"}.get(lang, "") + (f"  {c} {re.sub(r'[^ -~]', '', v.get('unit', ''))} {re.sub(r'[^ -~]', '', v.get('source', ''))}".rstrip() if v.get("unit") or v.get("source") else "") for k, v in pa.items()]
    S = list(st)
    if m["kind"] == "formula":
        L = head + (["import numpy as np", ""] if py else []) + ps + [""] + [f"{k} = {e(v)}" + (";" if lang == "matlab" else "") for k, v in m["outputs"].items()] + [f"print({k})" if lang != "matlab" else f"disp({k})" for k in m["outputs"]]
    elif lang == "python":
        s = m.get("solver") or {}
        body = [f"    {', '.join(S)}{',' if len(S) == 1 else ''} = y", f"    return [{', '.join(e(v['equation']) for v in st.values())}]"]
        L = head + ["import numpy as np"] + (["from scipy.integrate import solve_ivp"] if m["kind"] == "ode" else []) + [""] + ps + ["", "", "def f(t, y):", *body, "", "", f"y0 = [{', '.join(e(v['initial']) for v in st.values())}]"]
        L += [f"t = np.linspace({t.get('start', 0)!r}, {t['end']!r}, {t.get('points', 101)})", f"r = solve_ivp(f, (t[0], t[-1]), y0, t_eval=t, method={s.get('method', 'LSODA')!r}, rtol={s.get('rtol', 1e-6)!r}, atol={s.get('atol', 1e-9)!r})", "assert r.success, r.message", f"{', '.join(S)}{',' if len(S) == 1 else ''} = r.y"] if m["kind"] == "ode" else \
             [f"t = np.arange({int(t.get('start', 0))}, {int(t['end']) + 1})", "Y = [np.array(y0, float)]", "for k in t[:-1]:", "    Y.append(np.array(f(k, Y[-1]), float))", f"{', '.join(S)}{',' if len(S) == 1 else ''} = np.array(Y).T"]
        L += [f"{k}_out = np.broadcast_to({e(v)}, t.shape)" for k, v in m["outputs"].items()] + ["print('t," + ",".join(m["outputs"]) + "')", "for row in zip(t, " + ", ".join(f"{k}_out" for k in m["outputs"]) + "):", "    print(','.join(f'{float(v):.10g}' for v in row))"]
    elif lang == "matlab":
        un = [f"  {s} = y({i});" for i, s in enumerate(S, 1)]
        names = ", ".join(["t", "y", *pa])
        L = head + ps + ["", f"y0 = [{'; '.join(e(v['initial']) for v in st.values())}];"]
        L += [f"t = linspace({t.get('start', 0)}, {t['end']}, {t.get('points', 101)});", f"[t, Y] = ode15s(@(t, y) rhs({names}), t, y0, odeset('RelTol', 1e-6, 'AbsTol', 1e-9));"] if m["kind"] == "ode" else [f"t = ({int(t.get('start', 0))}:{int(t['end'])})';", "Y = zeros(numel(t), numel(y0)); Y(1, :) = y0;", "for k = 1:numel(t) - 1", f"  Y(k + 1, :) = rhs({names.replace('t, y', 't(k), Y(k, :)', 1)});", "end"]
        L += [f"{s} = Y(:, {i});" for i, s in enumerate(S, 1)] + [f"{k}_out = {e(v)} + 0 .* t;" for k, v in m["outputs"].items()] + ["disp(table(t, " + ", ".join(f"{k}_out" for k in m["outputs"]) + "));", "", f"function d = rhs({names})", *un, f"  d = [{'; '.join(e(v['equation']) for v in st.values())}];", "end"]
    else:
        un = [f"  {s} <- y[[{i}]]" for i, s in enumerate(S, 1)]
        L = head + [x.replace(" = ", " <- ", 1) for x in ps] + ["", "f <- function(t, y, parms) {", *un, f"  list(c({', '.join(e(v['equation']) for v in st.values())}))", "}", f"y0 <- c({', '.join(e(v['initial']) for v in st.values())})"]
        L += [f"t <- seq({t.get('start', 0)}, {t['end']}, length.out = {t.get('points', 101)})", "Y <- deSolve::ode(y0, t, f, NULL, rtol = 1e-6, atol = 1e-9)[, -1, drop = FALSE]"] if m["kind"] == "ode" else [f"t <- {int(t.get('start', 0))}:{int(t['end'])}", "Y <- matrix(0, length(t), length(y0)); Y[1, ] <- y0", "for (k in seq_len(length(t) - 1)) Y[k + 1, ] <- f(t[k], Y[k, ])[[1]]"]
        L += [f"{s} <- Y[, {i}]" for i, s in enumerate(S, 1)] + ["print(data.frame(t = t, " + ", ".join(f"{k} = {e(v)}" for k, v in m["outputs"].items()) + "), digits = 10)"]
    return {"language": lang, "code": "\n".join(L) + "\n", "note": "Run it in the other program and compare a few values: agreement between two solvers is a check of the calculation, not of the model."}


def plan(m: dict, out) -> dict:
    """Model specification with parameter table, assumptions and the checks still to do."""
    check(m)
    st, pa = m.get("states") or {}, m["parameters"]
    L = [f"# Model specification: {m['title']}", "", NOTE, "", "## Purpose", "", fill(m.get("purpose"), "the question the model must answer, and the accuracy it needs"), "", "## Assumptions", "", *([f"- {a}" for a in m.get("assumptions") or []] or [blank("each simplification and why it is acceptable")]), "", "## Boundary and starting conditions", "", *([f"- {a}" for a in m.get("boundary_conditions") or []] or [blank("boundary conditions, or not applicable")]), ""]
    L += ["## Equations", "", *(table([{"s": k, "eq": ("d" + k + "/dt = " if m["kind"] == "ode" else k + "(next) = ") + v["equation"], "i": v["initial"], "u": v.get("unit") or blank("unit"), "m": v.get("meaning")} for k, v in st.items()], {"s": "State", "eq": "Equation", "i": "Start", "u": "Unit", "m": "Meaning"}) if st else []), *(f"- {k} = {v}" for k, v in m["outputs"].items()), "",
          "## Parameters", "", *table([{"k": k, "v": v["value"], "u": v.get("unit") or blank("unit"), "r": f"{v['low']} to {v['high']}" if "low" in v and "high" in v else f"sd {v['sd']}" if "sd" in v else blank("range"), "s": v.get("source") or blank("source"), "m": v.get("meaning")} for k, v in pa.items()], {"k": "Parameter", "v": "Value", "u": "Unit", "r": "Range", "s": "Source", "m": "Meaning"}),
          "## Checks", "", *(f"- [ ] {x}" for x in ("Units agree on both sides of each equation", "A case with a known exact answer is reproduced", "Solver or mesh error is small compared with the accuracy needed", "Parameters were fitted to one dataset and tested on another", "Sensitivity and uncertainty were calculated over justified ranges", "Results are used only inside the range that was tested")), ""]
    return write(L, out) | {"note": NOTE}
