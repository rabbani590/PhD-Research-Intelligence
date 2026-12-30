"""Research impact: each effect with its evidence, and wording that keeps what was shown apart from what is hoped for."""
from __future__ import annotations

from collections import Counter

from .common import PhdriError, clean, validate
from .sources import problem, today as _today
from .writer import blank, fill, table, write

STATES = ("demonstrated", "in use, change not shown", "reached people, use not shown", "expected")
KINDS = {"impact": None, "societal": {"societal", "health", "environment", "culture", "education"}, "industry": {"industry", "economic"}, "policy": {"policy"}, "academic": {"academic"}}


def matrix(rec: dict, today=None) -> dict:
    """The strongest state that the evidence allows for each effect. A claim is lowered when evidence is missing and never raised."""
    validate(rec, "impact")
    now, rows = _today(today), []
    known = {r["id"] for r in rec.get("research") or []}
    ids = [e["id"] for e in rec["effects"]]
    if len(set(ids)) < len(ids):
        raise PhdriError("invalid_input", "Each effect needs its own id.")
    for e in rec["effects"]:
        good, out = {}, []
        for v in e.get("evidence") or []:
            why = problem(v, now)
            if why:
                out.append({"what": v["what"], "reason": why})
            else:
                good.setdefault(v["shows"], []).append(v)
        gone = [i for i in e.get("from_research") or [] if i not in known]
        tie = bool(e.get("from_research")) and not gone
        miss = []
        if not tie:
            miss.append("which research output it comes from" + (f" (unknown: {', '.join(gone)})" if gone else ""))
        if not e.get("beneficiaries"):
            miss.append("who benefits")
        for k, t in (("change", "evidence of a change, compared with before or without"), ("link", "evidence that the change comes from this research, such as a citation in the document or a statement by the user"), ("use", "evidence of use")):
            if k not in good and not (k == "use" and "change" in good):
                miss.append(t)
        flat = [v for v in good.get("change", []) if v.get("value") is not None and v.get("baseline") is None]
        if flat:
            miss.append("the value before, or a comparison, for: " + "; ".join(v["what"] for v in flat))
        state = STATES[0] if "change" in good and "link" in good and tie and e.get("beneficiaries") and not flat else STATES[1] if ("use" in good or "change" in good) and tie else STATES[2] if good.get("reach") or "use" in good or "change" in good else STATES[3]
        if not e.get("other_causes"):
            miss.append("what else could have led to it")
        rows.append({"id": e["id"], "effect": e["text"], "area": e["area"], "beneficiaries": e.get("beneficiaries"), "claimed_as": e.get("claimed_as"), "state": state, "lowered": e.get("claimed_as") == "demonstrated" and state != STATES[0], "evidence": {k: [v["what"] for v in vs] for k, vs in good.items()}, "evidence_not_counted": out, "missing": miss, "next_step": e.get("next_step"),
                     "not_for_publication": [v["what"] for vs in good.values() for v in vs if v.get("may_publish") is False]})
    ind = [{**i, "problem": problem(i, now) or (None if i.get("context") else "no context: field, years and database")} for i in rec.get("indicators") or []]
    return clean({"title": rec["title"], "effects": rows, "by_state": dict(Counter(r["state"] for r in rows)), "by_area": dict(Counter(r["area"] for r in rows)), "claims_lowered": [r["id"] for r in rows if r["lowered"]], "indicators": ind,
                  "note": "Citations, downloads, views and news show reach. They do not show use, change or quality. A change that followed the research did not necessarily come from it."})


_SAY = {STATES[0]: "Demonstrated", STATES[1]: "In use; a change has not been shown", STATES[2]: "Reached people; use has not been shown", STATES[3]: "Expected; not yet shown"}


def report(rec: dict, out, kind="impact", today=None) -> dict:
    """A draft report or case study. The heading of each part says what has been shown."""
    if kind not in KINDS and kind != "case-study":
        raise PhdriError("invalid_input", f"Unknown kind '{kind}'.", "Use: " + ", ".join([*KINDS, "case-study"]))
    m = matrix(rec, today)
    area = KINDS.get(kind)
    rows = [r for r in m["effects"] if area is None or r["area"] in area]
    if not rows:
        raise PhdriError("nothing_to_report", f"The record has no effect in the area of a {kind} report.", "Areas: " + ", ".join(m["by_area"]))
    names = {"impact": "Research impact report", "societal": "Societal impact report", "industry": "Industry impact report", "policy": "Policy impact report", "academic": "Academic impact report", "case-study": "Impact case study"}
    L = [f"# {names[kind]}: {rec['title']}", "", f"Draft of {_today(today)}. Marked gaps are for the research team.", ""]
    res = [f"- {r['id']}: {r['text']}" + (f" https://doi.org/{r['doi']}" if r.get("doi") else "") for r in rec.get("research") or []] or [blank("outputs behind the effects, with DOI")]
    if kind == "case-study":
        L += ["## Summary", "", fill(rec.get("summary"), "100 words: who changed what because of this research"), "", "## The research", "", *res, "", f"People and period: {fill(rec.get('people'), 'names and roles')}, {fill(rec.get('period'), 'years')}. Funding: {fill(rec.get('funding'), 'funder and number')}.", "", "## The way to the effect", "", blank("steps from output to user: who heard of it, how, when, who decided")]
    else:
        L += ["## Research", "", *res]
    for s in STATES:
        part = [r for r in rows if r["state"] == s]
        if not part:
            continue
        L += ["", f"## {_SAY[s]}", ""]
        for r in part:
            ev = [f"{k}: {w}" for k, ws in r["evidence"].items() for w in ws if w not in r["not_for_publication"]]
            verb = "" if s == STATES[0] else "The aim is: " if s == STATES[3] else "Reported effect: "
            L += [f"### {r['id']} ({r['area']})", "", f"{verb}{r['effect']}", "", f"Who benefits: {fill(r['beneficiaries'], 'group and size')}", "", *([f"- {x}" for x in ev] or ["- No evidence yet."]), *([f"- [TO COMPLETE: {x}]" for x in r["missing"]]), ""]
    if m["indicators"]:
        L += ["## Indicators of reach", "", *table([{"indicator": i["name"], "value": i["value"], "context": i.get("context") or blank("field, years, database"), "source and date": f"{i.get('source') or blank('link')}, {i.get('checked_on') or blank('date')}"} for i in m["indicators"]], ["indicator", "value", "context", "source and date"]), m["note"], ""]
    if kind == "case-study":
        L += ["## Sources that support the case", "", blank("people or documents an assessor can contact, with their agreement"), ""]
    hidden = [w for r in rows for w in r["not_for_publication"]]
    return {**write(L, out), "effects": len(rows), "by_state": dict(Counter(r["state"] for r in rows)), "claims_lowered": [r["id"] for r in rows if r["lowered"]], "left_out_as_confidential": hidden, "note": "Read the rules of the scheme: length, period, and what counts as impact differ between assessors."}


def plan(rec: dict, out, today=None) -> dict:
    """What evidence to collect next, for whom and by when."""
    m = matrix(rec, today)
    rows = [{"effect": r["id"], "now": r["state"], "needed": x, "who": blank("name"), "by": blank("date")} for r in m["effects"] for x in r["missing"]]
    L = [f"# Evidence to collect: {rec['title']}", "", *(table(rows, ["effect", "now", "needed", "who", "by"]) if rows else ["Nothing is missing for the present claims."]), "## Dissemination", "", *table([{"audience": a, "what they need": blank("decision or problem"), "form": f, "date": blank("date")} for a, f in (("Researchers", "paper, data, talk"), ("Practice or industry", "two-page guide, demonstration"), ("Policy", "short brief with one request"), ("Public or participants", "plain summary, meeting"))], ["audience", "what they need", "form", "date"]),
         "Measure the state before the work reaches people. Without it a later change cannot be shown.", ""]
    return {**write(L, out), "gaps": len(rows)}


def indicators(data: dict, database: str, source: str, exported_on: str, field: str | None = None, today=None) -> dict:
    """Citation indicators for the impact record, counted from an export of the person's or project's own papers. They show reach."""
    from .biblio import h_index
    from .sources import day

    if day(exported_on, "exported_on") > _today(today):
        raise PhdriError("invalid_input", "The day of the export is in the future.")
    R = data["records"]
    c = [r["cited_by"] for r in R if r.get("cited_by") is not None]
    if not c:
        raise PhdriError("no_citations", "The export has no citation counts.", "Export the citation counts with the records.")
    y = sorted(r["year"] for r in R if r["year"])
    ctx = f"{field or 'field not given'}; {y[0]}-{y[-1]}; {database}" if y else f"{field or 'field not given'}; {database}"
    one = lambda n, v: {"name": n, "value": v, "source": source, "checked_on": exported_on, "context": ctx}
    return clean({"indicators": [one("Papers in the export", len(R)), one("Citations, all papers together", sum(c)), one("Papers cited at least once", sum(x > 0 for x in c)), one("h index within the export", h_index(c))], "without_count": len(R) - len(c), "field_given": bool(field),
                  "note": "Copy these into 'indicators' of the impact record. They show reach among scholars and not quality or benefit. Self-citations are included. Do not compare fields or career stages with them."})
