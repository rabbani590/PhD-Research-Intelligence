"""Recalculate the statistics that a manuscript reports: p-values from test statistics, percentages from counts, and confidence intervals."""
from __future__ import annotations

import re

from .common import PhdriError, clean

_N = r"-?\d*\.?\d+"
_P = r"[;,]?\s*\(?\s*(?:two-tailed |one-tailed |2-tailed )?p(?:[- ]?values?)?\s*(?P<rel>=|<|>|≤|≥)\s*(?P<p>\d?\.\d+(?:\s*[x×]\s*10\s*-\s*\d+)?|\d(?:\.\d+)?e-\d+|0|1)(?![\d%])"
_GAP = r"\s*[,;]\s*(?:[^.;,()]{0,12}=\s*-?\d*\.?\d+\s*[,;]\s*)?"
_TESTS = [
    ("t", re.compile(rf"\bt\s*\(\s*(?:df\s*=\s*)?(?P<d1>\d+(?:\.\d+)?)\s*\)\s*=\s*(?P<v>{_N}){_GAP}{_P}", re.I)),
    ("F", re.compile(rf"\bF\s*\(\s*(?P<d1>\d+(?:\.\d+)?)\s*,\s*(?P<d2>\d+(?:\.\d+)?)\s*\)\s*=\s*(?P<v>{_N}){_GAP}{_P}")),
    ("chi2", re.compile(rf"(?:[χΧ]|\bchi(?:-?square[d]?)?|\bX)\s*[²2]?\s*\(\s*(?:df\s*=\s*)?(?P<d1>\d+)\s*(?:,\s*N\s*=\s*[\d ,]+)?\)\s*=\s*(?P<v>{_N}){_GAP}{_P}", re.I)),
    ("H", re.compile(rf"\bH\s*\(\s*(?:df\s*=\s*)?(?P<d1>\d+)\s*(?:,\s*N\s*=\s*[\d ,]+)?\)\s*=\s*(?P<v>{_N}){_GAP}{_P}")),
    ("r", re.compile(rf"\br\s*\(\s*(?P<d1>\d+)\s*\)\s*=\s*(?P<v>{_N}){_GAP}{_P}")),
    ("z", re.compile(rf"\b[zZ]\s*=\s*(?P<v>{_N}){_GAP}{_P}")),
]
_PCT = re.compile(r"(?<![\d.,/])(?P<n>\d{1,3}(?:,\d{3})+|\d+)\s*(?:/|(?:out )?of(?: the)?)\s*(?P<of>\d{1,3}(?:,\d{3})+|\d+)(?:\s+(?!percent)[a-z-]+){0,3}\s*[(\[]\s*(?P<p>\d+(?:\.\d+)?)\s*%\s*[)\]]")
_OFN = re.compile(r"\b[Oo]f (?:the |these |all |our )?(?P<of>\d{1,3}(?:,\d{3})+|\d+)\b[^.;()%\d]{0,60}?,?\s(?P<n>\d{1,3}(?:,\d{3})+|\d+)\s*[(\[]\s*(?P<p>\d+(?:\.\d+)?)\s*%\s*[)\]]")
_NUM = rf"({_N})"
_CI = re.compile(rf"(?P<name>\b(?:a?OR|a?HR|a?RR|IRR|odds ratio|hazard ratio|risk ratio|relative risk|b|B|β|d|g|MD|SMD|mean difference|difference|estimate)\b)\s*(?:=|:|of|was|,)?\s*(?P<v>{_N})\s*[,;(\[]?\s*[(\[]?\s*(?P<lev>9[059])\s*%\s*(?:CI|confidence interval)s?\s*[:=,]?\s*[(\[]?\s*(?P<lo>{_N})\s*(?:,|to|–|-|;)\s*(?P<hi>{_N})(?:\s*[)\]])?(?:{_P})?")
_RATIO = re.compile(r"ratio|risk|^a?[OHR]R$|^IRR$", re.I)


def _plain(t: str) -> str:
    t = re.sub(r"[−–‐‑‒](?=\s*\.?\d)", "-", t)
    return re.sub(r"\s+", " ", re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", t))


def _dec(s: str) -> int:
    return len(s.split(".")[1]) if "." in s else 0


def _pval(kind, v, d1, d2):
    from scipy import stats as S

    v = abs(v)
    if kind == "t":
        return float(2 * S.t.sf(v, d1))
    if kind == "F":
        return float(S.f.sf(v, d1, d2))
    if kind in ("chi2", "H"):
        return float(S.chi2.sf(v, d1))
    if kind == "z":
        return float(2 * S.norm.sf(v))
    return 0.0 if v >= 1 else float(2 * S.t.sf(v * (d1 / (1 - v * v)) ** .5, d1))


def _fits(rel, said, dec, lo, hi) -> bool:
    """Whether some p between lo and hi, the range left open by rounding, agrees with what is written."""
    half = .5 * 10 ** -dec
    if rel == "=":
        return lo <= said + half * 1.0001 and hi >= said - half * 1.0001
    return lo <= said if rel in "<≤" else hi >= said


def _test(kind, m, alpha):
    raw = m["v"]
    v, half = float(raw), .5 * 10 ** -_dec(raw)
    d1 = float(m["d1"]) if kind != "z" else None
    d2 = float(m["d2"]) if kind == "F" else None
    if (d1 is not None and d1 <= 0) or (d2 is not None and d2 <= 0) or (kind == "r" and abs(v) > 1) or (kind in ("F", "chi2", "H") and v < 0):
        return {"status": "impossible", "why": "This statistic cannot take this value or these degrees of freedom."}
    hi, lo, mid = _pval(kind, max(0, abs(v) - half), d1, d2), _pval(kind, abs(v) + half, d1, d2), _pval(kind, v, d1, d2)
    sci = re.match(r"(.+?)\s*[x×]\s*10\s*-\s*(\d+)", m["p"])
    said = float(sci[1]) * 10 ** -int(sci[2]) if sci else float(m["p"])
    dec = _dec(sci[1]) + int(sci[2]) if sci else _dec(m["p"].split("e")[0]) + (int(m["p"].split("e-")[1]) if "e" in m["p"] else 0)
    out = {"p_from_statistic": float(f"{mid:.4g}")}
    if m["rel"] == "=" and said == 0:
        return {**out, "status": "consistent" if lo < .5 * 10 ** -max(dec, 1) else "inconsistent", "why": "A p-value is never exactly 0. Write p < .001."}
    if _fits(m["rel"], said, dec, lo, hi):
        return {**out, "status": "consistent"}
    if kind in ("t", "z", "r") and _fits(m["rel"], said, dec, lo / 2, hi / 2):
        return {**out, "status": "one_tailed", "why": "It fits only a one-tailed test. The text should say so and give the reason."}
    claims = said < alpha or (m["rel"] in "<≤" and said <= alpha) if m["rel"] not in ">≥" else False
    cross = claims != (mid < alpha)
    return {**out, "status": "decision_error" if cross else "inconsistent", "why": "The written p-value and the test statistic lie on different sides of " + f"{alpha:g}." if cross else "The written p-value does not follow from the test statistic."} | ({"note": "H was compared with the chi-square distribution. In groups of five or fewer an exact p-value can differ."} if kind == "H" else {})


def check_text(pages: list[dict], alpha: float = .05) -> dict:
    rows = []

    def add(kind, m, t, page, res):
        rows.append({"kind": kind, "page": page, "written": m[0].strip(" ,;("), "context": t[max(0, m.start() - 60): m.end() + 40].strip(), **res})

    for pg in pages:
        t = _plain(pg["text"])
        for kind, rx in _TESTS:
            for m in rx.finditer(t):
                add(kind, m, t, pg["page"], _test(kind, m, alpha))
        for m in [*_PCT.finditer(t), *_OFN.finditer(t)]:
            n, of, p = int(m["n"].replace(",", "")), int(m["of"].replace(",", "")), m["p"]
            if not of or n > of:
                continue
            real, half = 100 * n / of, .5 * 10 ** -_dec(p)
            ok = abs(real - float(p)) <= half * 1.0001 + 1e-9
            add("percentage", m, t, pg["page"], {"status": "consistent" if ok else "inconsistent", "percentage_from_counts": round(real, 2), **({} if ok else {"why": f"{n} of {of} is {real:.{_dec(p)}f}%."})})
        for m in _CI.finditer(t):
            v, lo, hi = float(m["v"]), float(m["lo"]), float(m["hi"])
            null = 1.0 if _RATIO.search(m["name"]) else 0.0
            res = {"status": "consistent"}
            if lo > hi or not lo <= v <= hi:
                res = {"status": "impossible", "why": "The estimate is not inside its own interval." if lo <= hi else "The lower limit is above the upper limit."}
            elif m["p"] and m["lev"] == "95" and lo != null != hi:
                try:
                    said = float(m["p"].replace(" ", ""))
                except ValueError:
                    said = None
                sig = None if said is None else said <= .05 if m["rel"] in "<≤" else said < .05 if m["rel"] == "=" else False if said >= .05 else None
                if m["rel"] in "<≤" and said is not None and said > .05:
                    sig = None
                if sig is not None and sig == (lo < null < hi):
                    res = {"status": "decision_error", "why": f"The interval {'includes' if sig else 'excludes'} {null:g}, which does not go with this p-value."}
            add("interval", m, t, pg["page"], res)
    n = {k: sum(r["status"] == k for r in rows) for k in ("consistent", "one_tailed", "inconsistent", "decision_error", "impossible")}
    return clean({"checked": len(rows), "counts": n, "problems": [r for r in rows if r["status"] != "consistent"], "consistent": [{k: r[k] for k in ("kind", "page", "written")} for r in rows if r["status"] == "consistent"],
                  "note": "Only results written in the text in a usual form are read, for example t(48) = 2.10, p = .041. Tables are mostly missed. A difference can come from a typing error, a corrected p-value, a one-tailed test or a misread PDF: look at the page. Nothing found does not mean that the statistics are right."})


def check(path, alpha: float = .05) -> dict:
    from .documents import load

    if not 0 < alpha < 1:
        raise PhdriError("invalid_input", "alpha must lie between 0 and 1.")
    d = load(path)
    return {"file": d["file"], "sha256": d["sha256"], **check_text(d["pages"], alpha)}
