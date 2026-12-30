"""Pre-submission peer review: four reviewers in the roles that journals use, one shared record with Defence Mode, and an editorial summary.

It is preparation by an AI. It is not a journal's review and holds no decision.
"""
from __future__ import annotations

import re

from .common import PhdriError, clean
from .defence import PEERS, SEVERITY, _load, spot, status
from .writer import cell, table, write

ROLES = {"methodology": "Reviewer 1: methodology and ethics", "literature": "Reviewer 2: literature, citations and originality", "statistics": "Reviewer 3: statistics and results", "presentation": "Reviewer 4: writing, figures and publication quality"}
NOTE = "This is a rehearsal by an AI before submission. No journal, editor or independent expert took part. Do not present it as peer review, and do not send it to a journal as a review."

# Statements that journals commonly ask for, and words that show they are there.
STATEMENTS = {
    "ethics": ("Ethics approval, exemption or a line that none was needed", r"ethic\w* (?:approv|committee|review|board|statement|exempt)|institutional review board|\bIRB\b|declaration of helsinki|animal (?:care|ethics)"),
    "consent": ("Consent of participants", r"informed consent|consent (?:was|to participate|form|obtained|waive)"), "data_availability": ("Data availability", r"data (?:and (?:code|materials) )?(?:availability|are available|is available|sharing)|available (?:from|on|upon) (?:the|request|reasonable)|zenodo|figshare|dryad|osf\.io"),
    "code_availability": ("Code availability, if code produced the results", r"code (?:availability|is available|and data)|github\.com|gitlab"), "funding": ("Funding", r"\bfund(?:ed|ing|er)\b|financial support|grant (?:number|no)"),
    "interests": ("Competing interests", r"(?:conflicts?|competing|declaration) (?:of )?(?:financial )?interests?"), "contributions": ("Author contributions", r"author(?:s'|s’|'s|’s)? contributions?|\bCRediT\b|contributed (?:to|equally)"),
    "ai_use": ("Use of AI tools, if any were used", r"generative ai|large language model|chatgpt|claude|ai[- ]assisted|use of ai"), "limitations": ("Limitations", r"\blimitations?\b"),
}


def _leads(refs=None):
    def run(parts):
        text = "\n".join(p["text"] for p in parts)
        at = lambda ex: next((p["n"] for p in parts if ex in p["text"]), None)
        out = {r: [] for r in PEERS}
        for k, (name, rx) in STATEMENTS.items():
            if not re.search(rx, text, re.I):
                out["methodology" if k in ("ethics", "consent", "limitations") else "presentation"].append({"page": None, "text": name, "why": "No such statement was found by its usual words. It may not be needed for this kind of work."})
        for kind, rx in (("Figure", r"\bfig(?:ure|\.)?\s*(\d+)"), ("Table", r"\btable\s*(\d+)")):
            caps, uses = set(), {}
            for p in parts:
                for line in p["text"].splitlines():
                    m = re.match(rf"\s*\W{{0,3}}{rx}\W", line, re.I)
                    if m and len(line.split()) > 3 and not re.match(rf"\s*{rx}\s+(?:shows?|presents?|gives?|lists?|summari[sz]es|illustrates?|displays?|reports?|and)\b", line, re.I):
                        caps.add(int(m[1]))
                        line = line[m.end():]
                    for m in re.finditer(rx, line, re.I):
                        uses.setdefault(int(m[1]), p["n"])
            for n in sorted(caps - set(uses)):
                out["presentation"].append({"page": None, "text": f"{kind} {n}", "why": "It has a caption, but the text does not seem to refer to it."})
            for n in sorted(set(uses) - caps):
                out["presentation"].append({"page": uses[n], "text": f"{kind} {n}", "why": "The text refers to it, but no caption was found."})
        long = [s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) > 45][:5]
        out["presentation"] += [{"page": at(s[:60]), "text": s[:160], "why": f"A sentence of {len(s.split())} words."} for s in long]
        if refs:
            from .citations import check_citations, find_duplicates, load_references

            rs = load_references(refs)
            c = check_citations(text, rs)
            for x in c["missing_from_list"] + c["year_mismatches"]:
                out["literature"].append({"page": None, "text": x["citation"], "why": x["problem"]})
            for x in c["ambiguous"]:
                out["literature"].append({"page": None, "text": x["citation"], "why": f"fits {len(x['matches'])} references"})
            out["literature"] += [{"page": None, "text": str(x), "why": "in the reference list, but no citation was found"} for x in c["not_cited"][:15]]
            out["literature"] += [{"page": None, "text": str(d), "why": "possible duplicate references"} for d in find_duplicates(rs)[:5]]
        return out
    return run


def start(folder, files, title=None, refs=None) -> dict:
    from . import defence

    return defence.start(folder, files, title, kind="peer_review", extra=_leads(refs))


def _own(folder) -> dict:
    d = _load(folder)
    if d.get("kind", "defence") != "peer_review":
        raise PhdriError("wrong_record", "This folder holds a Defence Mode record.", "Use the defence commands, or start a peer review in another folder.")
    return d


def assess(folder) -> dict:
    """What the open points mean for submission, by a fixed rule."""
    d = _own(folder)
    s = status(folder)
    u, missing = s["unresolved"], s["not_reviewed_yet"]
    if missing:
        level, why = "review_incomplete", f"Not reviewed: {', '.join(missing)}."
    elif s["pages_read_by_nobody"]:
        level, why = "review_incomplete", f"Nobody read page(s) {', '.join(map(str, s['pages_read_by_nobody']))}."
    elif u["critical"]:
        level, why = "not_ready", "A main conclusion is in question."
    elif u["major"]:
        level, why = "major_revision_first", "A conclusion must be limited, or more work is needed."
    elif u["minor"]:
        level, why = "minor_changes_first", "Only points of clarity are open."
    else:
        level, why = "no_open_point", "Every point was answered and judged."
    groups = {}
    for f in d["findings"]:
        if f["state"] != "resolved":
            groups.setdefault(f["same_text_as"] or f["id"], []).append(f)
    points = [{"ids": [f["id"] for f in g], "raised_by": sorted({f["reviewer"] for f in g}), "severity": min((f["severity"] for f in g), key=SEVERITY.index), "title": g[0]["title"], "page": g[0].get("page"), "place": spot(g[0]), "to_resolve": [f["to_resolve"] for f in g]} for g in groups.values()]
    points.sort(key=lambda p: (SEVERITY.index(p["severity"]), -len(p["raised_by"])))
    return clean({"title": d["title"], "readiness": level, "because": why, "rule": "Any open critical point: not ready. Any open major point: major revision first. Only minor points: minor changes first. Every reviewer must have reported and every page must have been read.",
                  "open_points": points, "raised_by_several": [p["ids"] for p in points if len(p["raised_by"]) > 1], "reviewed_apart": s["reviewed_apart"], "refused": s["refused"], "decision_of_a_journal": None, "note": NOTE})


def report(folder, out) -> dict:
    """The four reviewer reports, an editorial summary and the two revision checklists in one document."""
    d, a = _own(folder), assess(folder)
    L = [f"# Rehearsal review: {cell(d['title'])}", "", NOTE, "", "## Editorial summary", "", f"**Readiness:** {a['readiness'].replace('_', ' ')}. {a['because']}", "", a["rule"], ""]
    L += ["The reviewers worked apart." if a["reviewed_apart"] else "The reviews were not all made apart from each other, so agreement between them counts for less.", ""]
    if a["refused"]["count"]:
        L += [f"{a['refused']['count']} of {a['refused']['of']} proposed points were refused because the text did not bear them out.", ""]
    if a["open_points"]:
        L += table([{**p, "ids": ", ".join(p["ids"]), "raised_by": ", ".join(p["raised_by"])} for p in a["open_points"]], {"ids": "Point", "severity": "Weight", "title": "Subject", "place": "Place", "raised_by": "Raised by"})
    for who in PEERS:
        L += [f"## {ROLES[who]}", ""]
        r = [x for x in d["reviews"] if x["reviewer"] == who]
        if not r:
            L += ["This review has not been made.", ""]
            continue
        L += [f"Pages read: {len(set(p for x in r for p in x['pages_read']))} of {d['rounds'][-1]['pages']}.", ""]
        fs = sorted((f for f in d["findings"] if f["reviewer"] == who), key=lambda f: SEVERITY.index(f["severity"]))
        L += [] if fs else ["No points raised.", ""]
        for f in fs:
            L += [f"### {f['id']}. {cell(f['title'])}", "", f"Weight: {f['severity']}. State: {f['state']}." + (f" Place: {spot(f)}." if spot(f) else ""), "", *([f"> {cell(f['quote'])}", ""] if f["basis"] == "quote" else [f"Not found in the text: {', '.join(map(cell, f['looked_for']))}.", ""]), cell(f["why"]), "", f"Request: {cell(f['to_resolve'])}", ""]
    for head, kinds in (("Major revision checklist", ("critical", "major")), ("Minor revision checklist", ("minor",))):
        L += [f"## {head}", ""]
        xs = [f for v in kinds for f in d["findings"] if f["severity"] == v]
        L += [f"- [{'x' if f['state'] == 'resolved' else ' '}] {f['id']}" + (f", {spot(f)}" if spot(f) else "") + f": {cell(f['to_resolve'])}" for f in xs] or ["Nothing in this group."]
        L.append("")
    r = write(L, out)
    return {"file": r["file"], "readiness": a["readiness"], "open_points": len(a["open_points"]), "note": NOTE}
