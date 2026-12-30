"""Evaluate machine-learning models: data and leakage checks, splits, nested cross-validation, scores with intervals, groups, comparisons, explanations.

A model is chosen on training data only. The test set is scored once, by a separate command that records that it was used.
"""
from __future__ import annotations

import json
import math
import warnings
from pathlib import Path

from .common import PhdriError, check_path, clean, need, norm_text, now, read_json, sha256, write_atomic, write_table
from .datasets import load_data

LIMIT = "These figures describe this dataset. Performance in another place, period or population has to be measured there."


def _need_cols(df, *names):
    for c in names:
        if c is not None and c not in df.columns:
            raise PhdriError("missing_column", f"There is no column '{c}'.", "Columns: " + ", ".join(map(str, df.columns))[:300])


def _task(y, pd):
    return "regression" if pd.api.types.is_numeric_dtype(y) and not pd.api.types.is_bool_dtype(y) and y.nunique() > 15 else "classification"


# ---- data

def check(path, target, split=None, test_path=None, group=None, time=None, test_value="test") -> dict:
    """Look for leakage and weak points before any model is trained."""
    np, pd = need("numpy"), need("pandas")
    sk = need("sklearn.metrics", "scikit-learn")
    df = load_data(path)
    if test_path:
        te = load_data(test_path)
        if set(te.columns) != set(df.columns):
            raise PhdriError("invalid_input", "The two files have different columns: " + ", ".join(sorted(set(df.columns) ^ set(te.columns)))[:200])
        df, split = pd.concat([df.assign(_part="train"), te.assign(_part="test")], ignore_index=True), "_part"
    _need_cols(df, target, split, group, time)
    feats = [c for c in df.columns if c not in (target, split, group, time)]
    prob = []
    add = lambda level, what, fix, **x: prob.append({"level": level, "problem": what, "do": fix, **x})
    y = df[target]
    if y.isna().any():
        add("error", f"{int(y.isna().sum())} rows have no target.", "Leave them out, and say why they are missing.")
    task = _task(y.dropna(), pd)
    key = df[feats].astype(object).map(str).agg("\x1f".join, axis=1) if feats else pd.Series([], dtype=str)
    d = df[~y.isna()]
    same = key.duplicated(keep=False)
    if same.any():
        clash = int((df[same].groupby(key[same])[target].nunique() > 1).sum())
        add("warning", f"{int(key.duplicated().sum())} rows repeat the features of another row" + (f", and {clash} of these sets have different targets." if clash else "."), "Find out why. Remove copies before splitting.")
    parts = None
    if split:
        s = df[split].astype(str)
        is_te = s.str.lower() == str(test_value).lower()
        if not is_te.any() or is_te.all():
            raise PhdriError("invalid_input", f"The column '{split}' has no '{test_value}' rows, or only those.", "Values: " + ", ".join(s.unique()[:8]))
        parts = {k: int(v) for k, v in s.value_counts().items()}
        both = set(key[is_te]) & set(key[~is_te])
        if both:
            add("error", f"{int(key[is_te].isin(both).sum())} test rows have the same features as a row outside the test set.", "Remove copies, then split again.")
        texts = [c for c in feats if df[c].dtype.kind in "OTU" and df[c].dropna().astype(str).str.len().mean() > 40]
        for c in texts:
            v = df[c].fillna("").astype(str).map(norm_text)
            n = int((v[is_te].isin(set(v[~is_te]) - {""})).sum())
            if n and not both:
                add("error", f"{n} test rows have the same text in '{c}' as a training row, apart from case and punctuation.", "Remove copies, then split again.")
        if group:
            shared = set(df[group][is_te].dropna()) & set(df[group][~is_te].dropna())
            if shared:
                add("error", f"{len(shared)} values of '{group}' are in both the test set and the rest.", "Split by this group, so that no person, site or source is on both sides.", examples=[str(x) for x in list(shared)[:5]])
        if time:
            t = pd.to_datetime(df[time], errors="coerce") if not pd.api.types.is_numeric_dtype(df[time]) else df[time]
            if t[is_te].min() <= t[~is_te].max():
                add("error" if (t[is_te] <= t[~is_te].max()).mean() > .05 else "warning", f"{float((t[is_te] <= t[~is_te].max()).mean()):.0%} of the test rows are not later than the last training row.", "To claim that the model predicts the future, train on the past and test on later data.")
        if task == "classification":
            a, b = y[~is_te].astype(str).value_counts(normalize=True), y[is_te].astype(str).value_counts(normalize=True)
            if set(b.index) - set(a.index):
                add("error", "The test set has classes that are not in the training data: " + ", ".join(sorted(set(b.index) - set(a.index)))[:100], "Split again with stratification, or state that the task is open-set.")
            gap = max(abs(a.get(k, 0) - b.get(k, 0)) for k in {*a.index, *b.index})
            if gap > .1:
                add("warning", f"Class shares differ by up to {gap:.0%} between the test set and the rest.", "Explain why, or stratify.")
        if is_te.sum() < 100:
            add("warning", f"The test set has only {int(is_te.sum())} rows, so its scores will be imprecise.", "Report intervals. Consider repeated or nested cross-validation.")
    elif not split:
        add("note", "No split was given, so overlap between training and test data was not checked.", "Make one with 'ai split', then check again.")
    if group is None:
        ids = [c for c in df.columns if any(w in str(c).lower() for w in ("patient", "subject", "participant", "person", "user", "speaker", "site", "hospital", "school", "farm", "plot")) and 1 < df[c].nunique() < len(df)]
        if ids:
            add("warning", f"'{ids[0]}' repeats, which suggests several rows from one unit.", f"If so, check again with --group {ids[0]} and split by it.")
    lone = []
    for c in feats:
        x = df[c]
        if x.nunique(dropna=False) <= 1:
            add("note", f"'{c}' has one value everywhere.", "Leave it out.")
            continue
        if x.isna().mean() > .3:
            add("warning", f"'{c}' is missing in {x.isna().mean():.0%} of rows.", "Check whether missing values depend on the target.")
        if x.dtype.kind in "OTU" and x.nunique() == len(x) and x.astype(str).str.len().mean() < 40:
            add("warning", f"'{c}' is different in every row, like an identifier.", "Do not use it as a feature.")
            continue
        v = x[d.index]
        s = None
        if task == "classification" and d[target].nunique() == 2:
            t = (d[target].astype(str) == sorted(d[target].astype(str).unique())[1]).astype(int)
            if pd.api.types.is_numeric_dtype(v) and v.notna().sum() > 20 and t[v.notna()].nunique() == 2:
                s = sk.roc_auc_score(t[v.notna()], v.dropna().astype(float))
                s = max(s, 1 - s)
            elif v.nunique() <= 50:
                r = pd.crosstab(v.astype(str), t)
                s = float(r.max(axis=1).sum() / r.values.sum()) if r.shape[1] == 2 else None
                s = s if s and s > t.value_counts(normalize=True).max() + .02 else None
        elif task == "regression" and pd.api.types.is_numeric_dtype(v) and v.notna().sum() > 20:
            s = abs(np.corrcoef(v.dropna().astype(float), d[target][v.notna()].astype(float))[0, 1])
        if s and s > .98:
            lone.append(c)
            add("error", f"'{c}' alone nearly determines the target ({s:.3f}).", "Check when and how it was recorded. If it is known only after the outcome, it leaks the answer: remove it.")
        m = x.isna()
        if 0.01 < m.mean() < .99 and task == "classification":
            from scipy.stats import chi2_contingency

            tab = pd.crosstab(m[d.index], d[target])
            if tab.shape[0] == 2 and tab.shape[1] > 1 and chi2_contingency(tab)[1] < .001:
                add("warning", f"Whether '{c}' is missing depends on the target.", "The model can learn how the data were collected and not the thing itself.")
    if task == "classification":
        n = d[target].astype(str).value_counts()
        if len(n) < 2:
            raise PhdriError("no_variation", "The target has one class.")
        if n.min() / n.sum() < .1:
            add("warning", f"The smallest class has {n.min() / n.sum():.1%} of the rows.", "Do not report accuracy alone. Use average precision, recall and precision for that class.")
        if n.min() < 10 * len(feats):
            add("note", f"There are {n.min() / max(1, len(feats)):.1f} cases of the smallest class for each feature.", "Expect overfitting. Prefer simple models and strong regularisation.")
        tgt = {"classes": n.to_dict()}
    else:
        tgt = {"mean": d[target].mean(), "sd": d[target].std(), "range": [d[target].min(), d[target].max()]}
    return clean({"rows": len(df), "features": len(feats), "task": task, "target": tgt, "parts": parts, "problems": prob, "ready": not any(q["level"] == "error" for q in prob), "sha256": sha256(check_path(path)),
                  "note": "These checks find common leaks. They cannot see preprocessing done earlier: scaling, imputation, feature selection or oversampling fitted on all rows also leak."})


def split(path, target, out, test=.2, valid=0.0, group=None, time=None, seed=0) -> dict:
    """Add a column that says which rows train, validate and test, by group, by time, or stratified by class."""
    np, pd = need("numpy"), need("pandas")
    df = load_data(path)
    _need_cols(df, target, group, time)
    if "split" in df.columns:
        raise PhdriError("invalid_input", "The data already have a 'split' column.")
    if not 0 < test < .6 or not 0 <= valid < .5 or test + valid > .8:
        raise PhdriError("invalid_input", "Use a test share up to 0.6 and leave at least 20 percent for training.")
    if group and time:
        raise PhdriError("invalid_input", "Give either group or time.")
    rng, n = np.random.default_rng(seed), len(df)
    lab = np.array(["train"] * n, dtype=object)
    if time:
        t = df[time] if pd.api.types.is_numeric_dtype(df[time]) else pd.to_datetime(df[time], errors="coerce")
        if t.isna().any():
            raise PhdriError("invalid_input", f"{int(t.isna().sum())} rows have no readable '{time}'.")
        q = t.sort_values().to_list()
        a, b = q[min(n - 1, round(n * (1 - test)))], q[min(n - 1, round(n * (1 - test - valid)))]
        lab[(t >= b).to_numpy()] = "validation" if valid else "train"
        lab[(t >= a).to_numpy()] = "test"
        how = f"by time: test rows are from {a} on"
    elif group:
        if df[group].isna().any():
            raise PhdriError("invalid_input", f"Some rows have no '{group}'.")
        size = df[group].value_counts()
        got = {"test": 0, "validation": 0}
        for g in rng.permutation(size.index.to_numpy(dtype=object)):
            k = next((k for k, s in (("test", test), ("validation", valid)) if s and got[k] + size[g] / 2 <= s * n), None)
            if k:
                got[k] += size[g]
                lab[(df[group] == g).to_numpy()] = k
        how = f"by '{group}', kept whole"
    else:
        y = df[target].astype(str) if _task(df[target].dropna(), pd) == "classification" else pd.qcut(df[target].rank(method="first"), 5).astype(str)
        for _, ix in sorted(df.groupby(y, sort=True).groups.items()):
            ix = rng.permutation(df.index.get_indexer(ix))
            a, b = round(len(ix) * test), round(len(ix) * valid)
            lab[ix[:a]], lab[ix[a:a + b]] = "test", "validation"
        how = "at random, keeping the share of each class" if _task(df[target].dropna(), pd) == "classification" else "at random, within fifths of the target"
    if not (lab == "test").any() or not (lab == "train").any():
        raise PhdriError("too_few_cases", "This split leaves the training or test set empty.", "There may be too few groups or periods.")
    df["split"] = lab
    p = write_table(df.astype(object).where(df.notna(), None).to_dict("records"), out)
    return clean({"file": str(p), "sha256": sha256(p), "rows": {k: int((lab == k).sum()) for k in ("train", "validation", "test") if (lab == k).any()}, "how": how, "seed": seed, "note": "Put the test rows aside now. Do every choice, including scaling, feature selection and thresholds, on the other rows."})


# ---- scores from saved predictions

def _delong(np, y, *S):
    """AUCs and their covariance (DeLong, DeLong and Clarke-Pearson, 1988)."""
    from scipy.stats import rankdata

    P, N = y == 1, y == 0
    m, n = P.sum(), N.sum()
    V10, V01, A = [], [], []
    for s in S:
        r = rankdata(s)
        rp, rn = rankdata(s[P]), rankdata(s[N])
        A.append((r[P].sum() - m * (m + 1) / 2) / (m * n))
        V10.append((r[P] - rp) / n)
        V01.append(1 - (r[N] - rn) / m)
    return np.array(A), np.atleast_2d(np.cov(V10)) / m + np.atleast_2d(np.cov(V01)) / n


def _wilson(k, n, z=1.959964):
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [(p + z * z / (2 * n)) / d - h, (p + z * z / (2 * n)) / d + h]


def _at(np, y, s, t):
    p = s >= t
    tp, fp, fn, tn = int((p & (y == 1)).sum()), int((p & (y == 0)).sum()), int((~p & (y == 1)).sum()), int((~p & (y == 0)).sum())
    r = lambda k, n: {"value": k / n if n else None, "ci95": _wilson(k, n), "cases": n}
    return {"confusion": {"true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn}, "sensitivity": r(tp, tp + fn), "specificity": r(tn, tn + fp), "precision": r(tp, tp + fp), "negative_predictive_value": r(tn, tn + fn), "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None}


def _binary(np, df, target, positive, columns):
    y = df[target].astype(str)
    cl = sorted(y.unique())
    if len(cl) != 2:
        raise PhdriError("invalid_input", f"'{target}' has {len(cl)} classes; two are needed.", "For more classes give one probability column for each class.")
    pos = str(positive) if positive is not None else "1" if set(cl) == {"0", "1"} else "True" if set(cl) == {"True", "False"} else None
    if pos not in cl:
        raise PhdriError("choose_positive", "Say which class is the positive one with --positive.", "Classes: " + ", ".join(cl))
    pd = need("pandas")
    S = []
    for c in columns:
        s = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        if np.isnan(s).any():
            raise PhdriError("invalid_input", f"'{c}' has values that are missing or not numbers.")
        S.append(s)
    return (y == pos).to_numpy(int), S, pos


def scores(path, target, score, other=None, positive=None, threshold=.5, seed=0, boot=1000) -> dict:
    """Ranking, probability and threshold measures for predicted probabilities, with intervals; two models on the same cases when other is given."""
    np, pd = need("numpy"), need("pandas")
    sk = need("sklearn.metrics", "scikit-learn")
    from scipy.stats import norm

    cols = [c.strip() for c in score.split(",")]
    df = load_data(path)
    _need_cols(df, target, *cols, other)
    df = df.dropna(subset=[target])
    if len(df) < 20:
        raise PhdriError("too_few_cases", "At least 20 cases are needed.")
    rng = np.random.default_rng(seed)
    if len(cols) > 1:
        y = df[target].astype(str).to_numpy()
        names = [c.split("_", 1)[-1] for c in cols]
        if set(y) - set(names):
            raise PhdriError("invalid_input", "Name the columns after the classes, such as prob_red,prob_blue.", "Classes: " + ", ".join(sorted(set(y))))
        S = df[cols].to_numpy(float)
        if (abs(S.sum(1) - 1) > .02).any():
            raise PhdriError("invalid_input", "The class probabilities of a row must add up to 1.")

        def f(i):
            return np.mean([sk.roc_auc_score(y[i] == c, S[i, k]) for k, c in enumerate(names) if 0 < (y[i] == c).sum() < len(i)])

        al = np.arange(len(y))
        per = [{"class": c, "cases": int((y == c).sum()), "auc": sk.roc_auc_score(y == c, S[:, k]) if 0 < (y == c).sum() < len(y) else None} for k, c in enumerate(names)]
        bs = [f(rng.integers(0, len(y), len(y))) for _ in range(boot)]
        return clean({"cases": len(y), "macro_auc_one_against_rest": f(al), "ci95": np.percentile(bs, [2.5, 97.5]), "by_class": per, "log_loss": -np.mean(np.log(np.clip(S[al, [names.index(v) for v in y]], 1e-15, 1))), "note": "For accuracy, F1 and the confusion matrix, use 'stats ml' with the predicted classes. " + LIMIT})
    y, S, pos = _binary(np, df, target, positive, [cols[0]] + ([other] if other else []))
    if min(y.sum(), len(y) - y.sum()) < 5:
        raise PhdriError("too_few_cases", "Each class needs at least 5 cases.")
    A, C = _delong(np, y, *S)
    out = []
    for k, s in enumerate(S):
        se = math.sqrt(C[k, k])
        # interval on the logit scale, which stays inside 0 to 1
        if 0 < A[k] < 1 and se:
            L, h = math.log(A[k] / (1 - A[k])), 1.959964 * se / (A[k] * (1 - A[k]))
            ci = [1 / (1 + math.exp(-L + h)), 1 / (1 + math.exp(-L - h))]
        else:
            ci = None
        idx = rng.integers(0, len(y), (boot, len(y)))
        ap = [sk.average_precision_score(y[i], s[i]) for i in idx if y[i].any()]
        r = {"model": ([cols[0], other])[k], "auc": A[k], "auc_ci95": ci, "average_precision": sk.average_precision_score(y, s), "average_precision_ci95": np.percentile(ap, [2.5, 97.5]), "average_precision_of_chance": y.mean()}
        if s.min() >= 0 and s.max() <= 1:
            q = np.clip(s, 1e-6, 1 - 1e-6)
            lo = np.log(q / (1 - q))
            sm = need("statsmodels.api", "statsmodels")
            slope = inter = None
            if lo.std() > 0 and 0 < A[k] < 1:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    slope = float(sm.GLM(y, sm.add_constant(lo), family=sm.families.Binomial()).fit().params[1])
                    inter = float(sm.GLM(y, np.ones(len(y)), family=sm.families.Binomial(), offset=lo).fit().params[0])
            bins = [b for b in np.array_split(np.argsort(s, kind="stable"), min(10, max(2, len(s) // 20)))]
            br = float(((s - y) ** 2).mean())
            r |= {"brier": br, "brier_skill": 1 - br / float(y.mean() * (1 - y.mean())), "log_loss": float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))), "calibration_slope": slope, "calibration_in_the_large": inter,
                  "calibration_table": [{"mean_predicted": s[b].mean(), "observed": y[b].mean(), "cases": len(b)} for b in bins], "expected_calibration_error": sum(len(b) * abs(s[b].mean() - y[b].mean()) for b in bins) / len(y), "at_threshold": {"threshold": threshold, **_at(np, y, s, threshold)}}
        else:
            r["warning"] = "The scores are not probabilities between 0 and 1, so calibration and the threshold were left out."
        out.append(r)
    comp = None
    if other:
        v = C[0, 0] + C[1, 1] - 2 * C[0, 1]
        diff = float(A[0] - A[1])
        comp = {"test": "DeLong, paired", "auc_difference": diff, "ci95": [diff - 1.959964 * math.sqrt(v), diff + 1.959964 * math.sqrt(v)] if v > 0 else None, "p": float(2 * norm.sf(abs(diff) / math.sqrt(v))) if v > 0 else 1.0}
    return clean({"cases": len(y), "positive_class": pos, "positives": int(y.sum()), "models": out, "comparison": comp, "seed": seed, "note": "The threshold must come from training or validation data, never from these cases. A calibration slope below 1 means that predictions are too extreme. Intervals cover the choice of test cases and not the randomness of training. " + LIMIT})


def groups(path, target, prediction, group, positive=None, threshold=.5, seed=0, boot=1000) -> dict:
    """Compare error rates between groups, with intervals for the largest gaps."""
    np = need("numpy")
    df = load_data(path)
    _need_cols(df, target, prediction, group)
    df = df.dropna(subset=[target, prediction])
    y, (s,), pos = _binary(np, df, target, positive, [prediction]) if df[prediction].dtype.kind in "fiub" else (None, (None,), None)
    if y is None:
        cl = sorted(df[target].astype(str).unique())
        pos = str(positive) if positive is not None else None
        if len(cl) != 2 or pos not in cl:
            raise PhdriError("choose_positive", "Say which class is the positive one with --positive.", "Classes: " + ", ".join(cl))
        y, s = (df[target].astype(str) == pos).to_numpy(int), (df[prediction].astype(str) == pos).to_numpy(float)
    g = df[group].fillna("not stated").astype(str).to_numpy()
    prob = len(np.unique(s)) > 2
    p = (s >= threshold).astype(int)
    M = {"selection_rate": lambda i: p[i].mean() if len(i) else np.nan, "true_positive_rate": lambda i: p[i][y[i] == 1].mean() if y[i].any() else np.nan, "false_positive_rate": lambda i: p[i][y[i] == 0].mean() if (y[i] == 0).any() else np.nan, "precision": lambda i: y[i][p[i] == 1].mean() if p[i].any() else np.nan}
    names = sorted(set(g), key=lambda v: -(g == v).sum())
    rows, use = [], []
    for v in names:
        i = np.flatnonzero(g == v)
        a = _at(np, y[i], s[i], threshold)
        small = min(y[i].sum(), len(i) - y[i].sum()) < 10
        rows.append({"group": v, "cases": len(i), "positives": int(y[i].sum()), "base_rate": y[i].mean(), **{k: f(i) for k, f in M.items()}, "true_positive_rate_ci95": a["sensitivity"]["ci95"], "false_positive_rate_ci95": [1 - x for x in reversed(a["specificity"]["ci95"])] if a["specificity"]["ci95"] else None,
                     "mean_predicted": s[i].mean() if prob else None, "auc": _delong(np, y[i], s[i])[0][0] if prob and not small else None, "too_small": small})
        if not small:
            use.append(v)
    if len(use) < 2:
        raise PhdriError("too_few_cases", "At least two groups need 10 or more cases of each class.", "Groups: " + ", ".join(f"{r['group']} ({r['positives']} of {r['cases']})" for r in rows)[:300])
    rng, ix, gaps = np.random.default_rng(seed), {v: np.flatnonzero(g == v) for v in use}, []
    for k, f in M.items():
        now_ = {v: f(ix[v]) for v in use}
        hi, lo = max(use, key=lambda v: np.nan_to_num(now_[v], nan=-1)), min(use, key=lambda v: np.nan_to_num(now_[v], nan=2))
        d = [f(rng.choice(ix[hi], len(ix[hi]))) - f(rng.choice(ix[lo], len(ix[lo]))) for _ in range(boot)]
        ci = np.nanpercentile(d, [2.5, 97.5])
        gaps.append({"measure": k, "highest": hi, "lowest": lo, "gap": now_[hi] - now_[lo], "ci95": ci, "ratio": now_[lo] / now_[hi] if now_[hi] else None, "shown": bool(ci[0] > 0)})
    base = {r["base_rate"] for r in rows if not r["too_small"]}
    return clean({"cases": len(y), "positive_class": pos, "threshold": threshold, "groups": rows, "gaps": gaps, "left_out_as_small": [r["group"] for r in rows if r["too_small"]], "seed": seed,
                  "note": ("Base rates differ, so precision, true positive rate and false positive rate cannot all be equal unless prediction is perfect: say which matters here, and why. " if max(base) - min(base) > .02 else "") + "The highest and lowest group were picked after looking, which makes the gap look larger than it is. The recorded target can itself be biased. No gap shown is not proof of fairness, above all in small groups, and combinations of groups were not examined."})


# ---- comparing repeated runs

def runs(path, metric="score", model="model", block="fold", train_share=None, reference=None, lower_is_better=False) -> dict:
    """Compare models over the same folds, seeds or datasets, with a test that allows for overlapping training sets; use reference for an ablation."""
    np, pd = need("numpy"), need("pandas")
    from scipy import stats as st

    df = load_data(path)
    _need_cols(df, metric, model, block)
    if df.duplicated([model, block]).any():
        raise PhdriError("invalid_input", f"Some model has two rows for one '{block}'.", "Average them first, or name repeats separately.")
    T = df.pivot(index=block, columns=model, values=metric)
    if T.isna().any().any():
        raise PhdriError("invalid_input", "Every model needs a score for every " + block + ".", f"{int(T.isna().sum().sum())} scores are missing.")
    n, k = T.shape
    if n < 3 or k < 2:
        raise PhdriError("too_few_cases", "At least two models and three runs are needed.")
    sgn = -1 if lower_is_better else 1
    best = (T.mean() * sgn).idxmax()
    ref = reference if reference is not None else best
    if ref not in T.columns:
        raise PhdriError("invalid_input", f"There is no model '{ref}'.", ", ".join(map(str, T.columns)))
    if train_share is not None and not 0 < train_share < 1:
        raise PhdriError("invalid_input", "train_share lies between 0 and 1: .8 for five folds.")
    corr = (1 - train_share) / train_share if train_share else 0
    rows, ps = [], []
    for m in T.columns:
        r = {"model": m, "mean": T[m].mean(), "sd": T[m].std(), "min": T[m].min(), "max": T[m].max()}
        if m != ref:
            d = (T[m] - T[ref]).to_numpy(float)
            se = d.std(ddof=1) * math.sqrt(1 / n + corr)
            h = st.t.ppf(.975, n - 1) * se
            p = float(2 * st.t.sf(abs(d.mean()) / se, n - 1)) if se > 0 else (1.0 if d.mean() == 0 else 0.0)
            r |= {"difference_from_reference": d.mean(), "ci95": [d.mean() - h, d.mean() + h], "p": p, "runs_better_than_reference": int((d * sgn > 0).sum())}
            ps.append((m, p))
        rows.append(r)
    from .stats import adjust_p

    if ps:
        adj = adjust_p([p for _, p in ps], "holm")
        adj = dict(zip([m for m, _ in ps], adj.get("adjusted") or adj.get("adjusted_p") or [None] * len(ps)))
        for r in rows:
            if r["model"] in adj:
                r["p_holm"] = adj[r["model"]]
    fr = None
    if k > 2 and n >= 5:
        f = st.friedmanchisquare(*[T[c] for c in T.columns])
        fr = {"chi2": f.statistic, "p": f.pvalue, "mean_ranks": (T * -sgn).rank(axis=1).mean().to_dict()}
    return clean({"runs": n, "models": sorted(rows, key=lambda r: -sgn * r["mean"]), "reference": ref, "test": "corrected resampled t test (Nadeau and Bengio, 2003)" if train_share else "paired t test", "friedman": fr,
                  "note": ("" if train_share else "If the runs are cross-validation folds, give --train-share, because folds share training data and the plain test finds differences too easily. ") + ("The reference was picked as the best after looking, so differences from it are optimistic. " if reference is None else "") + "A difference can be real and too small to matter. Give every model the same tuning effort."})


# ---- training and testing

def _models(task, seed):
    from sklearn.dummy import DummyClassifier, DummyRegressor
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.svm import SVC, SVR

    c = task == "classification"
    # scikit-learn 1.10 renames C to alpha = 1 / C
    pen = {"model__alpha": [100, 10, 1, .1]} if "alpha" in LogisticRegression().get_params() else {"model__C": [.01, .1, 1, 10]}
    return {"baseline": (DummyClassifier(strategy="prior") if c else DummyRegressor(), {}),
            "linear": (LogisticRegression(max_iter=5000), pen) if c else (Ridge(), {"model__alpha": [.1, 1, 10, 100]}),
            "forest": ((RandomForestClassifier if c else RandomForestRegressor)(n_estimators=300, random_state=seed), {"model__max_features": ["sqrt", .5], "model__min_samples_leaf": [1, 5, 20]}),
            "boosting": ((HistGradientBoostingClassifier if c else HistGradientBoostingRegressor)(random_state=seed), {"model__learning_rate": [.03, .1], "model__max_leaf_nodes": [7, 31]}),
            "svm": (SVC(random_state=seed) if c else SVR(), {"model__C": [.1, 1, 10], "model__gamma": ["scale", .01]})}


def _prepare(df, target, drop, pd):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    X = df.drop(columns=[c for c in {target, *drop} if c in df.columns])
    num = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])]
    cat = [c for c in X.columns if c not in num]
    free = [c for c in cat if X[c].nunique() > 50]
    if free:
        raise PhdriError("invalid_input", f"'{free[0]}' has more than 50 different text values.", "Leave it out with --drop, or turn it into features first.")
    X = X.copy()
    X[num] = X[num].astype(float)
    for c in cat:
        X[c] = X[c].astype(object).where(X[c].notna(), "missing").astype(str)
    return X, ColumnTransformer([("num", make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), num), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat)])


def _load(path, target, split, group, time, drop, part):
    pd = need("pandas")
    need("sklearn", "scikit-learn")
    df = load_data(path)
    _need_cols(df, target, split, group, time, *drop)
    df = df.dropna(subset=[target]).reset_index(drop=True)
    aside = 0
    if split:
        te = df[split].astype(str).str.lower() == "test"
        if not te.any():
            raise PhdriError("invalid_input", f"'{split}' has no 'test' rows.")
        aside = int(te.sum())
        df = {"train": df[~te], "all": df}[part].reset_index(drop=True)
    task = _task(df[target], pd)
    y = df[target].astype(str).to_numpy() if task == "classification" else df[target].to_numpy(float)
    X, pre = _prepare(df, target, [split, group, time, *drop], pd)
    if len(df) > 100_000:
        raise PhdriError("too_large", "This command is limited to 100,000 rows.", "Train in your own script and evaluate the saved predictions.")
    return df, X, y, pre, task, aside


def _folds(task, group, time, df, folds, seed):
    from sklearn.model_selection import GroupKFold, KFold, StratifiedGroupKFold, StratifiedKFold, TimeSeriesSplit

    if group:
        if df[group].nunique() < folds:
            raise PhdriError("too_few_cases", f"There are only {df[group].nunique()} groups for {folds} folds.")
        return (StratifiedGroupKFold(folds, shuffle=True, random_state=seed) if task == "classification" else GroupKFold(folds)), f"grouped by '{group}'"
    if time:
        return TimeSeriesSplit(folds), f"in order of '{time}', always testing on later rows"
    return (StratifiedKFold if task == "classification" else KFold)(folds, shuffle=True, random_state=seed), "random" + (", stratified by class" if task == "classification" else "")


def _metric(task, y, name):
    opts = {"classification": ["roc_auc", "average_precision", "balanced_accuracy", "f1_macro", "neg_log_loss"], "regression": ["neg_mean_absolute_error", "neg_root_mean_squared_error", "r2"]}[task]
    if name and name not in opts:
        raise PhdriError("invalid_input", f"'{name}' is not available for {task}.", "Use: " + ", ".join(opts))
    if not name:
        return {"classification": "roc_auc" if len(set(y)) == 2 else "roc_auc_ovr", "regression": "neg_mean_absolute_error"}[task]
    return "roc_auc_ovr" if name == "roc_auc" and len(set(y)) > 2 else name


def _positive(y, positive):
    np = need("numpy")
    cl = sorted(set(y))
    if len(cl) == 2 and positive is not None:
        if str(positive) not in cl:
            raise PhdriError("choose_positive", f"There is no class '{positive}'.", ", ".join(cl))
        return (y == str(positive)).astype(int)
    return (y == cl[1]).astype(int) if len(cl) == 2 else np.array(y)


def cross_validate(path, target, models=("baseline", "linear", "forest"), split=None, group=None, time=None, drop=(), metric=None, positive=None, folds=5, inner=3, seed=0, out=None) -> dict:
    """Nested cross-validation: settings are chosen inside each training fold, and every step is fitted there."""
    np = need("numpy")
    df, X, y, pre, task, aside = _load(path, target, split, group, time, list(drop), "train")
    from sklearn.base import clone
    from sklearn.metrics import get_scorer
    from sklearn.model_selection import GridSearchCV
    from sklearn.pipeline import Pipeline

    if time:
        o = df[time].argsort(kind="stable").to_numpy()
        df, X, y = df.iloc[o].reset_index(drop=True), X.iloc[o].reset_index(drop=True), y[o]
    if task == "classification":
        y = _positive(y, positive)
        if min((y == c).sum() for c in set(y)) < folds * 2:
            raise PhdriError("too_few_cases", f"Each class needs at least {folds * 2} cases for {folds} folds.")
    elif len(y) < 30:
        raise PhdriError("too_few_cases", "At least 30 cases are needed.")
    have = _models(task, seed)
    wrong = [m for m in models if m not in have]
    if wrong:
        raise PhdriError("invalid_input", f"Unknown model '{wrong[0]}'.", "Use: " + ", ".join(have))
    m = _metric(task, y, metric)
    sc = get_scorer(m)
    cv, how = _folds(task, group, time, df, folds, seed)
    g = df[group].to_numpy() if group else None
    cuts = list(cv.split(X, y, g))
    rows, chosen = [], {}
    with warnings.catch_warnings(record=True) as W:
        warnings.simplefilter("always")
        for name in dict.fromkeys(["baseline", *models]):
            est, grid = have[name]
            for i, (a, b) in enumerate(cuts, 1):
                pipe = Pipeline([("prepare", clone(pre)), ("model", clone(est))])
                if grid:
                    icv, _ = _folds(task, group, time, df.iloc[a], inner, seed)
                    s = GridSearchCV(pipe, grid, scoring=m, cv=list(icv.split(X.iloc[a], y[a], g[a] if group else None)), n_jobs=1, error_score="raise").fit(X.iloc[a], y[a])
                    pipe = s.best_estimator_
                    chosen.setdefault(name, []).append({k.removeprefix("model__"): v for k, v in s.best_params_.items()})
                else:
                    pipe.fit(X.iloc[a], y[a])
                rows.append({"model": name, "fold": i, "score": float(sc(pipe, X.iloc[b], y[b])), "train_score": float(sc(pipe, X.iloc[a], y[a])), "train_rows": len(a), "test_rows": len(b)})
    res = []
    for name in dict.fromkeys(r["model"] for r in rows):
        v, t = np.array([r["score"] for r in rows if r["model"] == name]), np.array([r["train_score"] for r in rows if r["model"] == name])
        same = {json.dumps(c, sort_keys=True) for c in chosen.get(name, [])}
        res.append({"model": name, "mean": v.mean(), "sd": v.std(ddof=1), "folds": v, "mean_on_training_data": t.mean(), "gap_training_minus_test": t.mean() - v.mean(), "settings_chosen": chosen.get(name), "settings_stable": len(same) == 1 if same else None})
    files = None
    if out:
        p = write_table(rows, out)
        files = {"folds": str(p), "script": str(write_atomic(p.with_name(p.stem + "-repeat.py"), _script(path, target, models, split, group, time, drop, metric, positive, folds, inner, seed)))}
    import sklearn

    return clean({"task": task, "metric": m, "higher_is_better": True, "rows": len(y), "test_rows_kept_aside": aside, "folds": how, "models": sorted(res, key=lambda r: -r["mean"]), "files": files, "seed": seed, "scikit_learn": sklearn.__version__, "data_sha256": sha256(check_path(path)), "warnings": sorted({str(w.message).split("\n")[0][:160] for w in W})[:5],
                  "next": f"Compare the models with 'ai runs' on the fold file, with --train-share {1 - 1 / folds:.2f}." if out else "Give --out to keep the fold scores and a script that repeats this.",
                  "note": "Scores that start with neg_ are errors with the sign turned, so higher is still better. The spread of folds is not a confidence interval. " + ("" if split else "No test set was set aside, so report these as cross-validated scores and not as test performance. ") + LIMIT})


def _script(path, target, models, split, group, time, drop, metric, positive, folds, inner, seed):
    a = dict(path=Path(path).name, target=target, models=list(models), split=split, group=group, time=time, drop=list(drop), metric=metric, positive=positive, folds=folds, inner=inner, seed=seed)
    return f'''"""Repeats the nested cross-validation. Run beside the data file, with the plugin's scripts folder on PYTHONPATH.
Data SHA-256: {sha256(check_path(path))}
"""
import json

from phdri.aieval import cross_validate

print(json.dumps(cross_validate(**{a!r}), indent=1))
'''


def final_test(path, target, model, split="split", group=None, time=None, drop=(), metric=None, positive=None, inner=5, seed=0, out=None, explain=False, noise=False, log=None) -> dict:
    """Tune one model on the training rows, score it once on the test rows, and record that the test set was used."""
    np, pd = need("numpy"), need("pandas")
    df, X, y, pre, task, _ = _load(path, target, split, group, time, list(drop), "all")
    from sklearn.base import clone
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import get_scorer
    from sklearn.model_selection import GridSearchCV
    from sklearn.pipeline import Pipeline

    have = _models(task, seed)
    if model not in have:
        raise PhdriError("invalid_input", f"Unknown model '{model}'.", "Use: " + ", ".join(have))
    P = check_path(path)
    lp = check_path(log, must_exist=False) if log else P.with_name(P.stem + "-test-log.json")
    used = read_json(lp) if lp.exists() else []
    te = (df[split].astype(str).str.lower() == "test").to_numpy()
    if group and set(df[group][te]) & set(df[group][~te]):
        raise PhdriError("leakage", f"Some values of '{group}' are in both the training and the test rows.", "Split again by group.")
    if time and df[time][te].min() < df[time][~te].max():
        raise PhdriError("leakage", "Some test rows are earlier than the last training row.", "Split again by time.")
    raw = y
    if task == "classification":
        y = _positive(y, positive)
    m = _metric(task, y, metric)
    a, b = np.flatnonzero(~te), np.flatnonzero(te)
    if time:
        a = a[df[time].iloc[a].argsort(kind="stable")]
    icv, how = _folds(task, group, time, df.iloc[a], inner, seed)
    pipe = Pipeline([("prepare", clone(pre)), ("model", clone(have[model][0]))])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        s = GridSearchCV(pipe, have[model][1], scoring=m, cv=list(icv.split(X.iloc[a], y[a], df[group].iloc[a] if group else None)), n_jobs=1).fit(X.iloc[a], y[a]) if have[model][1] else None
        fit = s.best_estimator_ if s else pipe.fit(X.iloc[a], y[a])
    sc = get_scorer(m)
    base = Pipeline([("prepare", clone(pre)), ("model", clone(have["baseline"][0]))]).fit(X.iloc[a], y[a])
    pred = fit.predict(X.iloc[b])
    rng = np.random.default_rng(seed)
    XB, yb = X.iloc[b].reset_index(drop=True), y[b]
    ci = []
    for _ in range(300):
        i = rng.integers(0, len(b), len(b))
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ci.append(sc(fit, XB.iloc[i], yb[i]))
        except ValueError:
            continue
    res = {"task": task, "metric": m, "model": model, "settings": {k.removeprefix("model__"): v for k, v in s.best_params_.items()} if s else {}, "training_rows": len(a), "test_rows": len(b),
           "score_in_tuning": s.best_score_ if s else None, "score_on_training_rows": sc(fit, X.iloc[a], y[a]), "test_score": sc(fit, XB, yb), "test_ci95": np.nanpercentile(ci, [2.5, 97.5]) if len(ci) > 100 else None, "baseline_test_score": sc(base, XB, yb), "times_this_test_set_was_used": len(used) + 1}
    if out:
        o = df.iloc[b][[c for c in (group, time) if c]].reset_index(drop=True)
        o.insert(0, "row", b + 1)
        o["y_true"], o["y_pred"] = raw[b], pred
        if task == "classification" and len(set(raw)) == 2:
            pos = str(positive) if positive is not None else sorted(set(raw))[1]
            neg = next(c for c in set(raw) if c != pos)
            o["y_pred"] = np.where(pred == 1, pos, neg)
        if hasattr(fit, "predict_proba"):
            pr = fit.predict_proba(XB)
            if pr.shape[1] == 2:
                o["prob"] = pr[:, 1]
            else:
                for k, c in enumerate(fit.classes_):
                    o[f"prob_{c}"] = pr[:, k]
        res["predictions"] = str(write_table(clean(o.astype(object).to_dict("records")), out))
    if explain:
        r = permutation_importance(fit, XB, yb, scoring=m, n_repeats=20, random_state=seed)
        num = XB.select_dtypes("number")
        co = num.corr("spearman").abs().to_numpy(copy=True)
        np.fill_diagonal(co, 0)
        twin = {c: num.columns[int(np.nanargmax(v))] for c, v in zip(num.columns, co) if len(v) and np.nanmax(np.nan_to_num(v)) > .7}
        res["importance"] = {"method": "loss in test score when one feature is shuffled, 20 times", "features": sorted(({"feature": c, "loss": u, "sd": v, **({"closely_related_to": twin[c]} if c in twin else {})} for c, u, v in zip(X.columns, r.importances_mean, r.importances_std)), key=lambda q: -q["loss"])[:30],
                             "note": "This says what the model relies on, not what causes the outcome. Related features share or hide importance."}
        res["shap"] = _shap(fit, X.iloc[a], XB, seed)
    if noise:
        num = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c])]
        sd = X.iloc[a][num].std()
        rb = []
        for lev in (.1, .25, .5, 1.0) if num else ():
            v = []
            for _ in range(5):
                Z = XB.copy()
                Z[num] = Z[num] + rng.normal(size=(len(Z), len(num))) * sd.to_numpy() * lev
                v.append(sc(fit, Z, yb))
            rb.append({"change": f"noise of {lev:g} standard deviations", "score": np.mean(v), "loss": res["test_score"] - np.mean(v)})
        for sh in (.1, .3):
            v = []
            for _ in range(5):
                Z = XB.copy()
                h = rng.random(Z.shape) < sh
                for j, c in enumerate(Z.columns):
                    Z.loc[h[:, j], c] = np.nan if c in num else "missing"
                v.append(sc(fit, Z, yb))
            rb.append({"change": f"{sh:.0%} of values missing", "score": np.mean(v), "loss": res["test_score"] - np.mean(v)})
        res["robustness"] = rb
    write_atomic(lp, json.dumps(clean([*used, {"date": now(), "model": model, "metric": m, "test_score": res["test_score"], "data_sha256": sha256(P)}]), indent=1))
    note = [f"The test set has now been scored {len(used) + 1} times. Choosing between results on it makes the best one optimistic: report every use."] if used else []
    if s and res["score_on_training_rows"] - res["test_score"] > .1 and m in ("roc_auc", "roc_auc_ovr", "average_precision", "balanced_accuracy", "f1_macro", "r2"):
        note.append("The score on the training rows is much higher than on the test rows, which is a sign of overfitting. Only the test score describes new cases.")
    if explain or noise:
        note.append("Do not change the model in response to these test-set results and then test it again.")
    return clean({**res, "log": str(lp), "seed": seed, "data_sha256": sha256(P), "note": " ".join([*note, LIMIT])})


def _shap(fit, Xa, Xb, seed):
    try:
        import shap
    except ImportError:
        return {"computed": False, "why": "The shap package is not installed.", "do": "pip install shap, then run again."}
    np = need("numpy")
    pre, mod = fit.named_steps["prepare"], fit.named_steps["model"]
    names = list(pre.get_feature_names_out())
    A, B = pre.transform(Xa), pre.transform(Xb.iloc[:500])
    rng = np.random.default_rng(seed)
    bg = A[rng.choice(len(A), min(100, len(A)), replace=False)]
    f = mod.predict_proba if hasattr(mod, "predict_proba") else mod.predict
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v = shap.Explainer(f, bg, feature_names=names, seed=seed)(B[:200], max_evals=max(500, 2 * B.shape[1] + 1), silent=True).values
    except Exception as exc:
        return {"computed": False, "why": f"shap could not explain this model: {str(exc)[:150]}"}
    v = v[..., 1] if v.ndim == 3 and v.shape[2] == 2 else np.abs(v).mean(-1) if v.ndim == 3 else v
    return {"computed": True, "version": shap.__version__, "cases": len(v), "mean_absolute": sorted(({"feature": n.split("__", 1)[-1], "value": x} for n, x in zip(names, np.abs(v).mean(0))), key=lambda q: -q["value"])[:30], "note": "SHAP values divide one prediction among the features, compared with 100 training rows. They explain the model and not the world."}


def explain_case(path, target, model, row, split="split", drop=(), positive=None, seed=0, samples=3000) -> dict:
    """A local linear explanation of one prediction, in the manner of LIME, with its fit and its stability over seeds."""
    np = need("numpy")
    df, X, y, pre, task, _ = _load(path, target, split, None, None, list(drop), "all")
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import Pipeline

    if task == "classification":
        if len(set(y)) != 2:
            raise PhdriError("invalid_input", "Two classes or a numeric target are needed.")
        y = _positive(y, positive)
    have = _models(task, seed)
    if model not in have or model in ("baseline",) or (model == "svm" and task == "classification"):
        raise PhdriError("invalid_input", f"'{model}' cannot be explained here.", "Use linear, forest or boosting.")
    te = (df[split].astype(str).str.lower() == "test").to_numpy()
    if not 1 <= row <= len(df):
        raise PhdriError("invalid_input", f"There are {len(df)} rows.")
    a = np.flatnonzero(~te)
    fit = Pipeline([("prepare", pre), ("model", have[model][0])]).fit(X.iloc[a], y[a])
    f = (lambda Z: fit.predict_proba(Z)[:, 1]) if task == "classification" else fit.predict
    x0, base, cols = X.iloc[[row - 1]], X.iloc[a], list(X.columns)
    runs_ = []
    for sd in range(seed, seed + 5):
        rng = np.random.default_rng(sd)
        keep = rng.random((samples, len(cols))) < .5
        keep[0] = True
        Z = base.iloc[rng.integers(0, len(base), samples)].reset_index(drop=True)
        for j, c in enumerate(cols):
            Z.loc[keep[:, j], c] = x0[c].iloc[0]
        K, v = keep.astype(float), f(Z)
        dist = 1 - np.sqrt(K.mean(1))
        w = np.exp(-(dist ** 2) / .25 ** 2 / 2)
        r = Ridge(alpha=1).fit(K, v, sample_weight=w)
        runs_.append((r.coef_, r.score(K, v, sample_weight=w)))
    C = np.array([r[0] for r in runs_])
    o = np.argsort(-np.abs(C.mean(0)))
    tops = [tuple(np.argsort(-np.abs(c))[:3]) for c in C]
    return clean({"row": row, "in_test_set": bool(te[row - 1]), "prediction": f(x0)[0], "average_prediction": f(base).mean(), "contributions": [{"feature": cols[i], "value": x0[cols[i]].iloc[0], "effect": C[:, i].mean(), "sd_over_seeds": C[:, i].std()} for i in o[:15]], "fit_r2": float(np.mean([r[1] for r in runs_])), "same_top_three_in_every_run": len(set(map(frozenset, tops))) == 1,
                  "note": "The effect is the change when the feature has this case's value and not one drawn from the training rows. The simple model is only an approximation: do not use it when fit_r2 is low. It explains the model's output, not the cause of the outcome."})


def report(out, title, cv=None, test=None, scores_=None, groups_=None, data=None) -> dict:
    """Gather saved results into a draft report, with gaps for what only the researcher knows."""
    from .writer import blank, table, write

    g = lambda f: (lambda d: d.get("result", d))(read_json(f)) if f else None
    c, t, s, b, d = map(g, (cv, test, scores_, groups_, data))
    if not any((c, t, s, b, d)):
        raise PhdriError("invalid_input", "Give at least one saved result.")
    n = lambda v: "" if v is None else f"{v:.3f}" if isinstance(v, float) else str(v)
    r = lambda v: f"{n(v[0])} to {n(v[1])}" if v else ""
    L = [f"# {title}", "", f"Draft of {now()[:10]}. Figures come from saved results. The researcher completes the marked gaps.", "", "## Purpose", "", blank("what the model is for, who uses it, and what it must not be used for"), "", "## Data", ""]
    if d:
        L += [f"{d['rows']} rows, {d['features']} features, {d['task']}."] + ([""] + table([{"level": p["level"], "problem": p["problem"], "do": p["do"]} for p in d["problems"]], ["level", "problem", "do"]) if d["problems"] else ["No problem was found by the checks."])
    L += ["", blank("source, period, inclusion rules, how the target was measured, consent or licence"), "", "## Model selection", ""]
    if c:
        L += [f"Nested cross-validation, folds {c['folds']}, metric {c['metric']}, {c['rows']} rows. {c['test_rows_kept_aside']} test rows were kept aside.", "", *table([{"model": m["model"], "test folds": n(m["mean"]), "sd": n(m["sd"]), "training data": n(m["mean_on_training_data"])} for m in c["models"]], ["model", "test folds", "sd", "training data"])]
    else:
        L += [blank("how the model and its settings were chosen"), ""]
    L += ["## Performance on the independent test set", ""]
    if t:
        L += [f"Model: {t['model']}. Metric: {t['metric']}. {t['test_rows']} test rows.", "", *table([{"set": "Training rows", "score": n(t["score_on_training_rows"]), "95% interval": ""}, {"set": "Test rows", "score": n(t["test_score"]), "95% interval": r(t["test_ci95"])}, {"set": "Baseline on test rows", "score": n(t["baseline_test_score"]), "95% interval": ""}], ["set", "score", "95% interval"]), f"The test set was used {t['times_this_test_set_was_used']} time(s).", ""]
    else:
        L += ["No independent test result was given. Cross-validated scores are not test performance.", ""]
    for m in (s or {}).get("models") or []:
        a = m.get("at_threshold") or {}
        L += [f"**{m['model']}**: AUC {n(m['auc'])} ({r(m['auc_ci95'])}); average precision {n(m['average_precision'])}, chance {n(m['average_precision_of_chance'])}" + (f"; Brier {n(m['brier'])}; calibration slope {n(m['calibration_slope'])}; at {a['threshold']}: sensitivity {n(a['sensitivity']['value'])}, specificity {n(a['specificity']['value'])}" if a else "") + ".", ""]
    if t and t.get("importance"):
        L += ["## What the model relies on", "", *table([{"feature": f["feature"], "loss when shuffled": n(f["loss"])} for f in t["importance"]["features"][:10]], ["feature", "loss when shuffled"]), t["importance"]["note"], ""]
    if t and t.get("robustness"):
        L += ["## Robustness", "", *table([{"change": f["change"], "score": n(f["score"])} for f in t["robustness"]], ["change", "score"])]
    L += ["## Groups", ""]
    if b:
        L += [*table([{"group": x["group"], "cases": x["cases"], "true positive rate": n(x["true_positive_rate"]), "false positive rate": n(x["false_positive_rate"]), "precision": n(x["precision"])} for x in b["groups"]], ["group", "cases", "true positive rate", "false positive rate", "precision"]), b["note"], "", blank("which of these measures matters for the people affected, and why")]
    else:
        L += [blank("performance for groups that could be harmed, or why this could not be examined")]
    L += ["", "## Limits", "", LIMIT, "", blank("known failure cases, external validation, changes over time"), "", "## To repeat this work", "", *[f"- {k}: `{v['data_sha256']}`" for k, v in (("Data for selection, SHA-256", c), ("Data for the test, SHA-256", t)) if v], *([f"- scikit-learn {c['scikit_learn']}, seed {c['seed']}"] if c else []), "- " + blank("address of the code and the environment file")]
    return write(L, out)
