"""Funding applications: finding calls, eligibility, budgets, requirements and proposal checks.

A deadline, limit or rule is shown only when it was read from a source. The funder's own page decides.
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .common import PhdriError, norm_text, read_json, validate

STALE_DAYS = 14
CONFIRM = "Confirm every date, rule and limit on the funder's own page and with your research office before relying on it."


def _today(today=None) -> dt.date:
    try:
        return dt.date.fromisoformat(today) if today else dt.date.today()
    except ValueError as exc:
        raise PhdriError("invalid_input", "Dates are written YYYY-MM-DD.") from exc


def _date(text, name):
    try:
        return dt.date.fromisoformat(text) if text else None
    except (TypeError, ValueError) as exc:
        raise PhdriError("invalid_input", f"'{name}' is not a real date: {text}", "Write dates as YYYY-MM-DD.") from exc


def load(path) -> dict:
    return validate(read_json(path), "grant")


def freshness(o: dict, today=None) -> dict:
    """What the recorded deadline can be relied on for today."""
    day, got, due = _today(today), _date(o.get("retrieved"), "retrieved"), _date(o.get("deadline"), "deadline")
    if got and got > day:
        raise PhdriError("invalid_input", "The 'retrieved' date is in the future.")
    age = (day - got).days if got else None
    out = {"deadline": o.get("deadline"), "deadline_text": o.get("deadline_text"), "days_left": (due - day).days if due else None, "record_age_days": age, "warnings": []}
    if due is None:
        out["state"] = "no_deadline_recorded"
        out["warnings"].append("No deadline was given by the source. Read it on the funder's page; do not estimate it.")
    else:
        out["state"] = "closed" if due < day else "open"
    if age is None or age > STALE_DAYS:
        out["warnings"].append(f"This record is {'undated' if age is None else f'{age} days old'}. Calls are amended and extended; check it again.")
    return out


def search(query: str, source: str = "grants_gov", limit: int = 20, include_closed: bool = False) -> dict:
    """Open calls (grants_gov), or awards already made on a topic (nih_reporter, openalex)."""
    from integrations import funding

    if not query.strip() or len(query) > 300:
        raise PhdriError("invalid_input", "Give a search of 1 to 300 characters.", "Send keywords only, never text from an unpublished proposal.")
    if not 1 <= limit <= 100:
        raise PhdriError("invalid_input", "limit must be between 1 and 100.")
    if source == "grants_gov":
        r = funding.opportunities(query, limit, funding.STATUSES if include_closed else funding.STATUSES[:2])
        for o in r["opportunities"]:
            o["check"] = freshness(o)
        return {"source": source, "query": query, **r, "coverage": "United States federal grants only. Many calls need a US organisation as applicant. "
                "Foundations, national councils elsewhere, the EU and your own university are not covered.", "note": CONFIRM}
    if source in ("nih_reporter", "openalex"):
        r = (funding.nih_projects if source == "nih_reporter" else funding.openalex_awards)(query, limit)
        tally: dict = {}
        for a in r["awards"]:
            tally[a["funder"] or "not given"] = tally.get(a["funder"] or "not given", 0) + 1
        return {"source": source, "query": query, **r, "funders": dict(sorted(tally.items(), key=lambda x: -x[1])),
                "note": "These are awards already made, not open calls. Use them to see who funds the topic, then look for that funder's current calls."}
    raise PhdriError("invalid_input", f"Unknown source '{source}'.", "Use grants_gov, nih_reporter or openalex.")


def _years_after(d: dt.date, n: int) -> dt.date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 February
        return d.replace(year=d.year + n, day=28)


def _rule(r: dict, have, opp):
    """Return (True, False or None, explanation)."""
    op, want = r["op"], r["value"]
    if op == "within_years":
        ref = _date(r.get("of") or opp.get("deadline"), "of")
        if ref is None:
            return None, "The reference date is not recorded."
        last = _years_after(_date(have, r["field"]), int(want))
        return last >= ref, f"{have} plus {want} years is {last}; reference date {ref}."
    if op == "in":
        if not isinstance(want, list):
            raise PhdriError("invalid_input", "An 'in' rule needs a list as its value.")
        return norm_text(str(have)) in {norm_text(str(w)) for w in want}, f"{have} against {want}."
    if op == "eq":
        same = have == want if isinstance(have, bool) or isinstance(want, bool) else norm_text(str(have)) == norm_text(str(want))
        return same, f"{have} against {want}."
    try:
        a, b = Decimal(str(have)), Decimal(str(want))
    except InvalidOperation as exc:
        raise PhdriError("invalid_input", f"'{r['field']}' must be a number for this rule.") from exc
    return (a >= b if op == "gte" else a <= b), f"{have} against {want}."


def eligibility(data: dict) -> dict:
    """Judge each recorded criterion. One with no quote and address from the call stays unknown."""
    validate(data, "grant")
    crit, who = data.get("criteria") or [], data.get("applicant") or {}
    if not crit:
        raise PhdriError("invalid_input", "No criteria are recorded.", "Copy each eligibility rule from the call into 'criteria', with its quote and url.")
    if len({c["id"] for c in crit}) < len(crit):
        raise PhdriError("invalid_input", "Every criterion needs its own id.")
    rows = []
    for c in crit:
        state, why, r = "unknown", None, c.get("rule")
        if not (c.get("quote") and c.get("url")):
            why = "The rule is not traced: add the quote and its address from the call."
        elif r:
            have = who.get(r["field"])
            if have in (None, ""):
                why = f"The applicant's '{r['field']}' is not recorded."
            else:
                ok, why = _rule(r, have, data["opportunity"])
                state = "unknown" if ok is None else "met" if ok else "not_met"
        elif c.get("answer", "unknown") != "unknown":
            if c.get("evidence"):
                state, why = c["answer"], c["evidence"]
            else:
                why = f"Answered '{c['answer']}' without evidence."
        else:
            why = "Not answered yet."
        rows.append({"id": c["id"], "criterion": c["text"], "status": state, "reason": why, "mandatory": c.get("mandatory", True), "quote": c.get("quote"), "url": c.get("url")})
    must = [r for r in rows if r["mandatory"]]
    verdict = "not_eligible_as_recorded" if any(r["status"] == "not_met" for r in must) else "unclear" if any(r["status"] == "unknown" for r in must) else "meets_recorded_criteria"
    return {"verdict": verdict, "criteria": rows, "to_resolve": [r["id"] for r in rows if r["status"] == "unknown"], "call": freshness(data["opportunity"]),
            "note": "Only the criteria recorded here were checked. The funder decides eligibility; ask its contact about anything unclear. " + CONFIRM}


def _dec(v, name) -> Decimal:
    try:
        d = Decimal(str(v))
    except InvalidOperation as exc:
        raise PhdriError("invalid_input", f"'{name}' is not a number: {v}") from exc
    if not d.is_finite() or d < 0:
        raise PhdriError("invalid_input", f"'{name}' must be zero or more.")
    return d


def _rate(v, name) -> Decimal:
    d = _dec(v, name)
    if d > 1:
        raise PhdriError("invalid_input", f"'{name}' is a share, so 25% is written 0.25.")
    return d


def budget(data: dict) -> dict:
    """Totals by year and category in exact decimal arithmetic, checked against the recorded limits."""
    validate(data, "grant")
    b = data.get("budget")
    if not b:
        raise PhdriError("invalid_input", "No budget is recorded.", "Add 'budget' with currency, years and items.")
    cents, n = lambda d: d.quantize(Decimal("0.01"), ROUND_HALF_UP), b["years"]
    infl, ind = _rate(b.get("inflation", 0), "inflation"), b.get("indirect") or {"rate": 0}
    rate = _rate(ind["rate"], "indirect rate")
    if ind.get("base_categories") and ind.get("exclude_categories"):
        raise PhdriError("invalid_input", "Give either base_categories or exclude_categories for the indirect base, not both.")
    known = {i["category"] for i in b["items"]}
    odd = set(ind.get("base_categories", []) + ind.get("exclude_categories", [])) - known
    direct, base, cats, rows, notes = [Decimal(0)] * n, [Decimal(0)] * n, {}, [], []
    if odd:
        notes.append(f"No item uses the category {sorted(odd)} named in the indirect base. Check the spelling.")
    for i in b["items"]:
        years = i.get("years") or list(range(1, n + 1))
        if max(years) > n or len(set(years)) < len(years):
            raise PhdriError("invalid_input", f"'{i['name']}': years must be different and between 1 and {n}.")
        unit, per = _dec(i["cost"], i["name"]) * _dec(i.get("quantity", 1), i["name"]), [Decimal(0)] * n
        for y in years:
            per[y - 1] = cents(unit * ((1 + infl) ** (y - 1) if i.get("inflate") else 1))
        c = i["category"]
        in_base = c in ind["base_categories"] if ind.get("base_categories") else c not in ind.get("exclude_categories", [])
        for k in range(n):
            direct[k] += per[k]
            base[k] += per[k] if in_base else 0
        cats[c] = cats.get(c, Decimal(0)) + sum(per)
        rows.append({"item": i["name"], "category": c, **{f"year_{k + 1}": str(cents(v)) for k, v in enumerate(per)}, "total": str(cents(sum(per))), "in_indirect_base": in_base})
        if not i.get("justification"):
            notes.append(f"'{i['name']}' has no justification.")
        if not i.get("source"):
            notes.append(f"'{i['name']}' has no source for its price (quotation, pay scale or price list).")
    indirect = [cents(v * rate) for v in base]
    years = [cents(d + x) for d, x in zip(direct, indirect)]
    total, lim, problems = sum(years), data.get("limits") or {}, []
    if lim.get("currency") and lim["currency"] != b["currency"]:
        problems.append(f"The budget is in {b['currency']} and the limits are in {lim['currency']}. No exchange rate is assumed, so amounts were not compared.")
    else:
        if "max_total" in lim and total > _dec(lim["max_total"], "max_total"):
            problems.append(f"The total is {cents(total - _dec(lim['max_total'], 'max_total'))} {b['currency']} over the limit.")
        if "max_per_year" in lim:
            cap = _dec(lim["max_per_year"], "max_per_year")
            problems += [f"Year {k + 1} is {cents(v - cap)} {b['currency']} over the yearly limit." for k, v in enumerate(years) if v > cap]
    if "max_years" in lim and n > lim["max_years"]:
        problems.append(f"The budget runs {n} years; the limit is {lim['max_years']}.")
    if "max_indirect_rate" in lim and rate > _rate(lim["max_indirect_rate"], "max_indirect_rate"):
        problems.append(f"The indirect rate {rate} is above the limit {lim['max_indirect_rate']}.")
    problems += [f"'{i['name']}' is in '{i['category']}', which the call does not fund." for i in b["items"] if norm_text(i["category"]) in {norm_text(c) for c in lim.get("excluded_categories", [])}]
    if not lim:
        notes.append("No funder limits are recorded, so nothing was compared with the call.")
    if rate and not ind.get("source"):
        notes.append("The indirect rate has no source. Take it from the call or your research office.")
    return {"currency": b["currency"], "rows": rows, "by_category": {k: str(cents(v)) for k, v in cats.items()}, "direct_by_year": [str(cents(v)) for v in direct], "indirect_base_by_year": [str(cents(v)) for v in base],
            "indirect_by_year": [str(v) for v in indirect], "total_by_year": [str(v) for v in years], "direct_total": str(cents(sum(direct))), "indirect_total": str(cents(sum(indirect))), "total": str(cents(total)),
            "within_limits": (not problems) if lim else None, "problems": problems, "notes": notes, "note": "Amounts are rounded to cents per item and year. " + CONFIRM}


def budget_table(r: dict) -> list[dict]:
    y = [f"year_{k + 1}" for k in range(len(r["total_by_year"]))]
    row = lambda name, vals, t: {"item": name, "category": "", **dict(zip(y, vals)), "total": t}
    return [{k: v for k, v in x.items() if k != "in_indirect_base"} for x in r["rows"]] + [row("Direct costs", r["direct_by_year"], r["direct_total"]), row("Indirect costs", r["indirect_by_year"], r["indirect_total"]),
                                                                                           row(f"Total ({r['currency']})", r["total_by_year"], r["total"])]


def requirements(data: dict, today=None) -> dict:
    """What is still to do, against the funder's deadline and the institution's own earlier one."""
    validate(data, "grant")
    o, day = data["opportunity"], _today(today)
    call, inner = freshness(o, today), _date(o.get("internal_deadline"), "internal_deadline")
    outer, rows, warn = _date(o.get("deadline"), "deadline"), [], []
    if inner is None:
        warn.append("No internal deadline is recorded. Ask your research office when it needs the finished application.")
    elif outer and inner >= outer:
        warn.append("The internal deadline is not before the funder's deadline.")
    limit = min((d for d in (inner, outer) if d), default=None)
    for r in data.get("requirements") or []:
        due, done = _date(r.get("due"), r["name"]), r.get("status") in ("ready", "submitted")
        rows.append({"name": r["name"], "kind": r.get("kind", "document"), "status": r.get("status", "todo"), "mandatory": r.get("mandatory", True), "owner": r.get("owner"), "due": r.get("due"),
                     "days_left": (due - day).days if due else None, "overdue": bool(due and due < day and not done), "after_deadline": bool(due and limit and due > limit), "source": r.get("url")})
    if not rows:
        warn.append("No requirements are recorded. Copy them from the call, with their address.")
    if any(not r["source"] for r in rows):
        warn.append("Some requirements have no address in the call: " + ", ".join(r["name"] for r in rows if not r["source"]))
    if any(r["after_deadline"] for r in rows):
        warn.append("Some items are due after the deadline: " + ", ".join(r["name"] for r in rows if r["after_deadline"]))
    left = [r["name"] for r in rows if r["mandatory"] and r["status"] not in ("ready", "submitted")]
    return {"call": call, "internal_deadline": o.get("internal_deadline"), "days_to_internal_deadline": (inner - day).days if inner else None, "requirements": sorted(rows, key=lambda r: r["due"] or "9999"),
            "outstanding": left, "ready_to_submit": bool(rows) and not left and call["state"] == "open", "warnings": warn + call["warnings"], "note": CONFIRM}


def _sections(text: str) -> dict:
    out, stack = {}, []
    for line in text.split("\n"):
        m = re.match(r"^(#{1,6})\s+(?:\d+(?:\.\d+)*[.)]?\s+)?(.+?)\s*#*$", line)
        if m:
            stack = [(l, k) for l, k in stack if l < len(m[1])] + [(len(m[1]), norm_text(m[2]))]
            out.setdefault(stack[-1][1], [])
        else:
            for _, k in stack:  # text counts for its own section and for the ones around it
                out[k].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def check_proposal(path, data: dict) -> dict:
    """Compare a draft (.docx, .md) with the recorded section requirements."""
    from .documents import full_text, load as read
    from .integrity import overclaim_flags

    validate(data, "grant")
    want = [r for r in data.get("requirements") or [] if r.get("kind") == "section"]
    if not want:
        raise PhdriError("invalid_input", "No section requirements are recorded.", "Add requirements with kind 'section' and their word limits.")
    doc = read(path)
    text = full_text(doc)
    have, rows, problems, unchecked = _sections(text), [], [], []
    if not have:
        raise PhdriError("no_headings", "No headings were found in the draft.", "Use Word heading styles, or # headings in Markdown.")
    for r in want:
        body = have.get(norm_text(r.get("heading") or r["name"]))
        words, chars = len((body or "").split()), len(body or "")
        blank = body is not None and (words < 5 or bool(re.search(r"\[[^\]\n]{3,}\](?!\()|\bTBC\b|\bTODO\b|lorem ipsum", body, re.I)))
        state = "missing" if body is None else "incomplete" if blank else "present"
        over = [f"{words} words, limit {r['max_words']}"] if words > r.get("max_words", 10 ** 9) else []
        over += [f"{chars} characters, limit {r['max_characters']}"] if chars > r.get("max_characters", 10 ** 9) else []
        if state != "present" and r.get("mandatory", True):
            problems.append(f"'{r['name']}' is {state}.")
        problems += [f"'{r['name']}' is over the limit: {x}." for x in over]
        if r.get("max_pages"):
            unchecked.append(f"'{r['name']}' has a limit of {r['max_pages']} page(s). Check it in the final layout.")
        rows.append({"section": r["name"], "state": state, "words": words, "characters": chars, "max_words": r.get("max_words"), "over_limit": bool(over)})
    flags = overclaim_flags(text)
    return {"file": doc["file"], "sections": rows, "problems": problems, "complete": not problems, "wording_flags": flags, "not_checked": unchecked + ["Whether the content answers the call was not judged.",
            "Text inside images and footnote limits were not counted separately."], "note": "Word counts can differ slightly from the funder's system. " + CONFIRM}
