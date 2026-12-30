"""Conferences and collaboration: dated records, evidence-based checks, deadlines, shortlist and possible partners."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from .common import PhdriError, clean, norm_text, validate
from .sources import day, deadlines as _deadlines, problem, today as _today, weigh
from .writer import blank, fill, table, write

CHECKS = {
    "organiser_identified": ("Is a real organisation responsible, with an address that can be verified?", "no", 3, "the organisation's own site, not only the conference page"),
    "committee_confirmed": ("Do committee members confirm the role on their own pages or by reply?", "no", 3, "pages of two or three members"),
    "earlier_editions": ("Can earlier editions and their proceedings be found?", "no", 1, "library catalogue, publisher, DBLP"),
    "society_or_institution": ("Does a known society or institution in the field support it?", "no", 0, "the society's own calendar"),
    "review_described": ("Is the review process described, with realistic times?", "no", 2, "call for papers"),
    "proceedings_verified": ("Does the named publisher or index confirm the proceedings on its own site?", "no", 3, "the publisher's or index's own list"),
    "fees_transparent": ("Are fees, deadlines and refund rules stated?", "no", 2, "registration page"),
    "venue_confirmed": ("Is the venue named and does it exist?", "no", 2, "the venue's own site"),
    "scope_coherent": ("Is the scope one field, and not a list of everything?", "no", 2, "call for papers"),
    "unsolicited_pressure": ("Did it send flattering or urgent invitations?", "yes", 1, "the message received"),
    "rapid_acceptance_promise": ("Does it promise acceptance, or accept within days?", "yes", 3, "message or call"),
    "name_imitates": ("Does the name imitate an established conference?", "yes", 3, "the established conference's own site"),
    "many_events_one_place": ("Does the organiser hold many unrelated conferences at one place and time?", "yes", 3, "the organiser's list of events"),
}
_SEQ = ("abstract", "paper", "notification", "final_version", "start", "end")


def assess(rec: dict) -> dict:
    """Verdict from dated answers with sources. No list of bad conferences is used."""
    con, fav, open_, rej = weigh(rec.get("checks"), CHECKS)
    real = [c for c in con if c["weight"]]
    strong, score, done = sum(c["weight"] == 3 for c in real), sum(c["weight"] for c in real), len(CHECKS) - len(open_)
    if len(real) >= 2 and strong >= 1 and score >= 5 or len(real) >= 4:
        v = "serious_concerns"
    elif real:
        v = "caution"
    elif done < 6 or not {f["check"] for f in fav} & {"committee_confirmed", "proceedings_verified"}:
        v = "insufficient_evidence"
    else:
        v = "no_concerns_found"
    return {"conference": rec.get("name"), "verdict": v, "concerns": con, "in_favour": fav, "still_to_check": open_, "evidence_rejected": rej, "checks_completed": f"{done} of {len(CHECKS)}",
            "note": "This describes the evidence recorded on the dates shown. It is not a finding of fraud. New and regional meetings can lack formal signs and still be honest. See also thinkcheckattend.org."}


def _dates(c, now):
    w, D = [], {k: day(v, k) for k, v in (c.get("dates") or {}).items()}
    seq = [(k, D[k]) for k in _SEQ if D.get(k)]
    w += [f"'{b}' ({y}) is before '{a}' ({x})." for (a, x), (b, y) in zip(seq, seq[1:]) if y < x]
    if D.get("start") and D.get("registration") and D["registration"] > D["start"]:
        w.append("Registration closes after the start.")
    if (D.get("paper") or D.get("abstract")) and D.get("notification") and (D["notification"] - (D.get("paper") or D["abstract"])).days < 14:
        w.append("Less than two weeks lie between submission and decision. Ask how papers are reviewed.")
    p = problem(c, now, 30)
    if p:
        w.append(f"The dates cannot be relied on: {p}.")
    if not c.get("timezone") and (D.get("paper") or D.get("abstract")):
        w.append("The time zone of the deadline is not recorded. 'Anywhere on Earth' is UTC-12.")
    return D, w


def shortlist(data: dict, abstract=None, today=None, out=None) -> dict:
    """Which conferences are still open, how their scope words fit, what the evidence says, and what is unknown."""
    validate(data, "conference")
    now, C, fit = _today(today), data["conferences"], {}
    if len({c["name"] for c in C}) < len(C):
        raise PhdriError("invalid_input", "Two conferences have the same name.", "Add the edition to the name.")
    if abstract:
        from .journals import match

        m = match(abstract, [{"name": c["name"], "scope": c.get("scope")} for c in C])
        fit = {r["journal"]: r for r in m["ranking"]}
    rows = []
    for c in C:
        D, w = _dates(c, now)
        first = min((D[k] for k in ("abstract", "paper") if D.get(k)), default=None)
        a = assess(c)
        rows.append({"name": c["name"], "state": "no submission date recorded" if not first else "closed" if (D.get("paper") or first) < now else "abstract deadline has passed" if first < now else "open", "next_deadline": str(min((d for k, d in D.items() if k in ("abstract", "paper") and d >= now), default="")) or None,
                     "days_left": min(((d - now).days for k, d in D.items() if k in ("abstract", "paper") and d >= now), default=None), "scope_overlap": fit.get(c["name"], {}).get("overlap_score"), "shared_terms": (fit.get(c["name"], {}).get("shared_terms") or [])[:6], "evidence": a["verdict"], "checks": a["checks_completed"], "place": c.get("place"), "format": c.get("format"), "fee": c.get("fee"), "proceedings": c.get("proceedings"), "source": c.get("source"), "checked_on": c.get("checked_on"), "warnings": w})
    rank = {"open": 0, "abstract deadline has passed": 1, "no submission date recorded": 2, "closed": 3}
    rows.sort(key=lambda r: (rank[r["state"]], r["evidence"] == "serious_concerns", -(r["scope_overlap"] or 0), r["next_deadline"] or "9"))
    res = {"as_of": str(now), "conferences": rows, "deadlines": _deadlines(C, now), "note": "The order uses open deadlines, the evidence and shared words. It is not a ranking of quality. Read each date again on the official page before you plan travel or submit."}
    if out:
        L = [f"# Conference shortlist, {now}", "", *table([{**r, "fit": r["scope_overlap"], "next deadline": r["next_deadline"] or r["state"]} for r in rows], ["name", "next deadline", "fit", "evidence", "place", "fee", "checked_on"]), res["note"], ""]
        for r in rows:
            L += [f"## {r['name']}", "", f"Official page: {r['source'] or blank('link')}", "", f"Why this one: {blank('audience, people to meet, feedback you need')}", "", *[f"- {x}" for x in r["warnings"]], ""]
        res |= write(L, out)
    return clean(res)


def checklist(data: dict, name: str, out, today=None) -> dict:
    """Submission checklist for one conference, with dates counted back from the deadline."""
    validate(data, "conference")
    c = next((x for x in data["conferences"] if x["name"] == name), None)
    if not c:
        raise PhdriError("not_found", f"There is no conference '{name}'.", ", ".join(x["name"] for x in data["conferences"]))
    now = _today(today)
    D, w = _dates(c, now)
    due = min((d for k, d in D.items() if k in ("abstract", "paper") and d >= now), default=None)
    if not due:
        raise PhdriError("no_open_deadline", "No submission date in the future is recorded.")
    left = (due - now).days
    steps = [(1.0, "Read the call again: topics, length, format, anonymity, use of AI tools, dual submission"), (.85, "All authors agree to submit, to the order of names and to who presents"), (.7, "Ethics, permissions and confidentiality cleared; patent question asked before a public talk"), (.5, "Complete draft to co-authors"), (.3, "References verified, figures readable, limits stated"), (.2, "Template, page limit, metadata, anonymous version if asked"), (.1, "Final reading by a person who did not write it"), (.05, "Submit, and save the confirmation")]
    rows = [{"date": str(due - dt.timedelta(days=int(left * f))), "step": s, "done": ""} for f, s in steps]
    after = [(k, D[k]) for k in ("notification", "final_version", "registration", "start", "end") if D.get(k)]
    L = [f"# Submission checklist: {name}", "", f"Submission: {due} ({left} days from {now}). Time zone: {fill(c.get('timezone'), 'time zone')}. Official page: {fill(c.get('source'), 'link')}, read on {fill(c.get('checked_on'), 'date')}.", "", *table(rows, ["date", "step", "done"]), "## After submission", "", *table([{"date": str(d), "event": k.replace("_", " ")} for k, d in after] or [{"date": blank("date"), "event": "decision"}], ["date", "event"]),
         "## Cost and travel", "", f"Fee: {fill(c.get('fee'), 'fee and currency')}. Covers: {fill(c.get('fee_covers'), 'what the fee covers')}.", "", blank("visa time, funding, insurance, access needs, online option"), "", "## People to meet", "", *table([{"name": blank("name"), "why": blank("shared question"), "contact before": "", "after": ""}], ["name", "why", "contact before", "after"])]
    return {**write(L, out), "days_left": left, "warnings": w}


def partners(data: dict, mine: dict | None = None, me: list[str] | None = None, top=25, today=None) -> dict:
    """People who work on the topic in a set of records, with recent activity and links to one's own work. Not a ranking of merit."""
    from .biblio import _name

    now, A = _today(today).year, defaultdict(lambda: {"n": 0, "years": [], "terms": defaultdict(int), "refs": set(), "countries": set(), "with": set(), "titles": []})
    for r in data["records"]:
        ns = list(dict.fromkeys(map(_name, r.get("authors") or [])))
        for a in ns if len(ns) <= 50 else []:
            x = A[a]
            x["n"] += 1
            x["years"] += [r["year"]] if r["year"] else []
            x["refs"] |= set(r["refs"])
            x["with"] |= set(ns) - {a}
            x["titles"].append(r["title"])
            x["countries"] |= set(r["countries"]) if len(r["countries"]) == 1 else set()
            for t in r["terms"]:
                x["terms"][t] += 1
    if not A:
        raise PhdriError("empty_file", "The records have no authors.")
    own = mine["records"] if mine else []
    ot, oref = {t for r in own for t in r["terms"]}, {x for r in own for x in r["refs"]}
    us = {_name(x) for x in me or []}
    known = {a for r in [*own, *data["records"]] for ns in [set(map(_name, r.get("authors") or []))] if ns & us for a in ns}
    rows = []
    for a, x in A.items():
        if a in us:
            continue
        st, sr = sorted(set(x["terms"]) & ot), len(x["refs"] & oref)
        rows.append({"author": a, "records_in_set": x["n"], "last_year": max(x["years"], default=None), "topics": [t for t, _ in sorted(x["terms"].items(), key=lambda k: -k[1])[:6]], "shared_with_your_work": st[:8], "shared_references": sr, "already_co_author": a in known, "countries_seen": sorted(x["countries"]), "examples": x["titles"][:3], "_s": (len(st) * 2 + min(sr, 20) / 4 + min(x["n"], 10) / 2 + (max(x["years"], default=0) >= now - 3))})
    rows.sort(key=lambda r: (r["already_co_author"], -r["_s"], r["author"]))
    for r in rows:
        r.pop("_s")
    return clean({"authors_in_set": len(A), "candidates": rows[:top], "existing_co_authors_found": len([1 for r in rows if r["already_co_author"]]), "note": "Order: shared topics, shared references, records in this set and recent activity. It says nothing about quality or willingness, and it favours people whom this database covers well. Names are joined by surname and initial: open a profile before you write to anyone. Use contact details that people publish for work, and write to each one personally."})


def proposal(d: dict, out) -> dict:
    """A partnership proposal of about two pages, with gaps for what both sides must settle."""
    if not isinstance(d, dict) or not d.get("title"):
        raise PhdriError("invalid_input", 'Give at least {"title"}. Also used: partner, question, why_together, we_bring, they_bring, work, products, funding.')
    known = {"title", "partner", "question", "why_together", "we_bring", "they_bring", "work", "products", "funding"}
    if set(d) - known:
        raise PhdriError("invalid_input", f"Unknown field(s): {sorted(set(d) - known)}", "Use: " + ", ".join(sorted(known)))
    L = [f"# Partnership proposal: {d['title']}", "", f"To: {fill(d.get('partner'), 'person and institution')}", "", "Draft for discussion. It binds nobody.", "", "## Shared question", "", fill(d.get("question"), "one question both sides care about"), "", "## Why together", "", fill(d.get("why_together"), "what neither side can do alone"), "",
         *table([{"we bring": fill(d.get("we_bring"), "data, method, access, time"), "you bring": fill(d.get("they_bring"), "to be confirmed by the partner")}], ["we bring", "you bring"]), "## First step", "", fill(d.get("work"), "small piece of work of three to six months, with an end"), "", "## Products", "", fill(d.get("products"), "paper, dataset, application"), "", "## Funding", "", fill(d.get("funding"), "who pays for what; calls with dates"), "",
         "## To agree before the work begins", "", *table([{"topic": t, "agreement": blank(t.lower())} for t in ("Authorship and order", "Ownership and use of data", "Ethics approval at each site", "Patents and confidentiality", "Research security and export rules", "Public statements", "What happens if one side stops")], ["topic", "agreement"])]
    return {**write(L, out), "note": "What the partner brings is a guess until they confirm it. Contracts go through the research office."}
