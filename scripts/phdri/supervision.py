"""Supervisor Review Mode: a draft review of a whole thesis or paper, tied to its words, for the supervisor to confirm, change or drop.

The program checks quotations, counts and rules. The judgement belongs to the supervisor, and the report says so until a named person has decided every point.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, sha256, validate, write_atomic
from .defence import _flat, _parts, _read, _same, proof, spot
from .writer import blank, cell, table, write

FILE = "supervision.json"
AREAS = {"objectives": "Research objectives", "problem": "Problem statement", "questions": "Research questions", "literature": "Quality of the literature review", "gap": "Research gap", "methodology": "Methodology", "sampling": "Sampling", "statistics": "Statistical analysis",
         "findings": "Interpretation of findings", "limitations": "Limitations", "citations": "Consistency of citations", "structure": "Thesis structure", "readiness": "Readiness for publication"}
SEVERITY = ("critical", "major", "moderate", "minor")
MEANING = {"critical": "a main conclusion does not stand, or the integrity of the work is in question", "major": "a conclusion must be limited, or new work is needed", "moderate": "an argument or a description is incomplete, and existing material can repair it", "minor": "clearer wording or format solves it"}
JUDGE = {"sound": "Sound", "needs_work": "Needs work", "serious_problem": "Serious problem", "not_applicable": "Does not apply"}
NOTE = ("This review was drafted with an AI. It prepares the supervisor's reading and does not replace it. It is not an examination, a mark, an approval or a decision about the degree.")
SECTIONS = {"objectives": ("Objectives or aims", r"\b(?:objectives?|aims?|purpose)\b"), "problem": ("A statement of the problem", r"\bproblem\b|\bchallenge\b|\blittle is known\b|\bunclear\b|\black of\b"), "questions": ("Research questions or hypotheses", r"research questions?|\bRQ\s*\d|hypothes[ie]s|\bwe asked?\b"),
            "gap": ("What earlier work leaves open", r"\bgap\b|no (?:previous|prior|earlier) (?:study|studies|work|research)|few studies|little (?:is known|research)|not (?:yet )?been (?:studied|examined)|remains? (?:unclear|open)"), "sampling": ("How participants, sources or materials were chosen", r"\bsampl(?:e|ed|es|ing)\b|recruit|selected|selection|inclusion criteria|participants"),
            "limitations": ("Limitations", r"\blimitations?\b|may not (?:hold|generali[sz]e|apply)|should be (?:read|interpreted) with"), "citations": ("A list of references", r"(?m)^\W*(?:\d+\.?\s*)?(?:references|bibliography|works cited)\W*$")}


def _file(folder) -> Path:
    return check_path(Path(folder) / FILE, must_exist=False)


def _load(folder) -> dict:
    p = _file(folder)
    if not p.is_file():
        raise PhdriError("no_supervision", f"No supervisor review in '{folder}'.", "Run: supervision start")
    d = read_json(p)
    if not isinstance(d, dict) or not all(isinstance(d.get(k), list) for k in ("rounds", "readings", "findings")) or not d["rounds"]:
        raise PhdriError("bad_format", f"{FILE} is damaged or is not a supervisor review.", "Restore it from a backup.")
    return d


def _save(folder, d):
    write_atomic(_file(folder), json.dumps(clean(d), indent=1, ensure_ascii=False))


def _round(folder, files, n, refs, evidence) -> dict:
    r, parts = _read(folder, files, n)
    text = "\n".join(p["text"] for p in parts)
    leads = {a: [] for a in AREAS}
    move = {"methodology": "methodology", "statistics": "statistics", "evidence": "structure", "conclusions": "findings"}
    for who, xs in r["leads"].items():
        for x in xs:
            a = "sampling" if x["why"] == "sample_size" else "questions" if x["why"] == "alignment" else "gap" if "gap claim" in x["why"] or "novelty" in x["why"] else move[who]
            leads[a].append(x)
    for a, (name, rx) in SECTIONS.items():
        if not re.search(rx, text, re.I):
            leads[a].append({"page": None, "text": name, "why": "Not found by its usual words. Look for another wording before you report it."})
    if refs:
        from .citations import check_citations, load_references

        c = check_citations(text, load_references(refs))
        leads["citations"] += [{"page": None, "text": x["citation"], "why": x["problem"]} for x in c["missing_from_list"] + c["year_mismatches"]] + [{"page": None, "text": str(x), "why": "in the reference list, but no citation was found"} for x in c["not_cited"][:15]]
    if evidence:
        from .evidence import coverage, status

        s = coverage(evidence, files)
        leads["findings"] += [{"page": x["page"], "text": x["sentence"], "why": f"evidence record: {x['claim'] or 'no claim'}, {x['standing'].replace('_', ' ')}"} for x in s["sentences"][:25]]
        leads["citations"] += [{"page": None, "text": p.get("claim") or p.get("source"), "why": p["problem"]} for p in status(evidence)["problems"][:15]]
    return {**r, "leads": leads}


def start(folder, files, title=None, scholar=None, refs=None, evidence=None) -> dict:
    if _file(folder).exists():
        raise PhdriError("would_overwrite", "A supervisor review already exists here.", "Use supervision revise for a new version, or another folder.")
    r = _round(folder, files, 1, refs, evidence)
    write_atomic(check_path(Path(folder) / ".gitignore", must_exist=False), "*\n")
    _save(folder, {"title": title or Path(files[0]).stem, "scholar": scholar, "created": now(), "rounds": [r], "readings": [], "findings": [], "strengths": [], "questions": [], "decision": None})
    return clean({"folder": str(check_path(folder)), "manuscript": str(check_path(Path(folder) / r["manuscript"])), "pages": r["pages"], "areas": AREAS, "leads": r["leads"], "injection_flags": r["injection_flags"],
                  "next": "Read manuscript.txt in full, then save the reading with: supervision add", "note": "Leads come from pattern checks and are often wrong. Confirm each in the text."})


def add(folder, data) -> dict:
    """Save a reading. Points and strengths that the text does not bear out are refused."""
    validate(data, "supervision")
    d, n = _load(folder), None
    n = len(d["rounds"])
    raw = _parts(folder, d)
    kept, refused = [], []
    for f in data["findings"]:
        f, bad = proof(f, raw)
        twin = next((x["id"] for x in d["findings"] + kept if f["basis"] == "quote" and x["basis"] == "quote" and x["area"] == f["area"] and x["state"] != "dropped" and _same(f["quote"], x["quote"])), None)
        if bad or twin:
            refused.append({"title": f["title"], "why": bad or f"{twin} already makes this point about the same words."})
            continue
        kept.append({"id": f"R{len(d['findings']) + len(kept) + 1}", "round": n, **f, "state": "draft", "decisions": []})
    good = []
    for s in data["strengths"]:
        q, bad = proof({**s, "basis": "quote"}, raw)
        if bad:
            refused.append({"title": s["text"][:80], "why": bad})
        else:
            good.append({k: q[k] for k in ("text", "quote", "page", "section") if k in q} | {"round": n})
    pages = sorted({p for p in data["pages_read"] if p <= len(raw)})
    d["findings"] += kept
    d["strengths"] = [s for s in d.get("strengths", []) if s["round"] != n or s["quote"] not in [g["quote"] for g in good]] + good
    d["questions"] = list(dict.fromkeys(d.get("questions", []) + data["questions"]))
    d["readings"].append({"round": n, "at": now(), "pages_read": pages, "areas": data["areas"], "saved": len(kept), "refused": refused})
    _save(folder, d)
    s = status(folder)
    return {"saved": [{k: f.get(k) for k in ("id", "area", "severity", "title", "page")} for f in kept], "strengths": len(good), "refused": refused, "pages_not_read": s["pages_not_read"], "areas_not_judged": s["areas_not_judged"]}


def decide(folder, id, outcome, by, note=None, severity=None) -> dict:
    """The supervisor confirms, changes the weight of, or drops a draft point; or closes it after a new version."""
    d = _load(folder)
    f = next((f for f in d["findings"] if f["id"] == id), None)
    if not f:
        raise PhdriError("not_found", f"No point '{id}'.", "See: supervision status")
    if outcome not in ("confirmed", "dropped", "solved"):
        raise PhdriError("invalid_input", "outcome must be confirmed, dropped or solved.")
    _person(by)
    if outcome in ("dropped", "solved") and len((note or "").split()) < 3:
        raise PhdriError("reason_required", "Say in a few words why.")
    if outcome == "solved" and f["round"] == len(d["rounds"]):
        raise PhdriError("no_new_version", "The point was made on this version of the text.", "Read the changed text first: supervision revise.")
    if severity and severity not in SEVERITY:
        raise PhdriError("invalid_input", "severity must be " + ", ".join(SEVERITY) + ".")
    f["decisions"].append({"outcome": outcome, "by": by.strip(), "note": note, "at": now(), "round": len(d["rounds"]), **({"severity": [f["severity"], severity]} if severity and severity != f["severity"] else {})})
    f["state"], f["severity"] = outcome, severity or f["severity"]
    _save(folder, d)
    return {"id": id, "state": f["state"], "severity": f["severity"], "still_draft": [x["id"] for x in d["findings"] if x["state"] == "draft"]}


def conclude(folder, by, text) -> dict:
    """The supervisor's own overall judgement, in their words."""
    d = _load(folder)
    _person(by)
    if len((text or "").split()) < 4:
        raise PhdriError("invalid_input", "Give the judgement in the supervisor's own words.")
    draft = [x["id"] for x in d["findings"] if x["state"] == "draft"]
    if draft:
        raise PhdriError("points_undecided", f"These points are still drafts: {', '.join(draft[:12])}.", "Decide each with: supervision decide.")
    d["decision"] = {"by": by.strip(), "text": text, "at": now(), "round": len(d["rounds"])}
    _save(folder, d)
    return d["decision"]


def _person(by):
    if not (by or "").strip():
        raise PhdriError("invalid_input", "Give the name of the supervisor who decides.")
    if re.fullmatch(r"\W*(claude|ai|an? ai|assistant|the model|model|llm|chatgpt|gpt\S*|bot)\W*", by.strip(), re.I):
        raise PhdriError("person_needed", "Only the supervisor can decide.", "Show the draft points and ask for the decision and name.")


def revise(folder, files, refs=None, evidence=None) -> dict:
    d = _load(folder)
    if [sha256(check_path(f)) for f in files] == [s["sha256"] for s in d["rounds"][-1]["files"]]:
        raise PhdriError("no_change", "These files are identical to the last round.")
    r = _round(folder, files, len(d["rounds"]) + 1, refs, evidence)
    d["rounds"].append(r)
    raw = _parts(folder, d)
    whole, plain = "".join(map(_flat, raw)), re.sub(r"\s+", " ", " ".join(raw).casefold())
    rows = [{**{k: f[k] for k in ("id", "area", "severity", "title", "state")}, "text": ("unchanged" if _flat(f["quote"]) in whole else "changed_or_removed") if f["basis"] == "quote" else "words_now_present" if any(w.casefold() in plain for w in f["looked_for"]) else "still_missing"} for f in d["findings"] if f["state"] in ("draft", "confirmed")]
    _save(folder, d)
    return clean({"round": len(d["rounds"]), "pages": r["pages"], "manuscript": str(check_path(Path(folder) / r["manuscript"])), "points": rows, "leads": r["leads"], "injection_flags": r["injection_flags"], "note": "Changed words are not a solved problem. Read the new text, then the supervisor closes the point."})


def status(folder) -> dict:
    d = _load(folder)
    n, pages = len(d["rounds"]), d["rounds"][-1]["pages"]
    now_ = [r for r in d["readings"] if r["round"] == n]
    read = {p for r in now_ for p in r["pages_read"]}
    areas = {}
    for r in d["readings"]:
        areas |= {k: {**v, "round": r["round"]} for k, v in r["areas"].items()}
    left = [f for f in d["findings"] if f["state"] in ("draft", "confirmed")]
    by = {s: [f["id"] for f in left if f["severity"] == s] for s in SEVERITY}
    missing, unread = [a for a in AREAS if a not in areas], [i for i in range(1, pages + 1) if i not in read]
    worst = [a for a, v in areas.items() if v["judgement"] == "serious_problem" and not any(f["area"] == a and f["severity"] in ("critical", "major") for f in d["findings"])]
    if missing or unread:
        level, why = "review_incomplete", "; ".join(filter(None, [f"not judged: {', '.join(AREAS[a] for a in missing)}" if missing else "", f"parts not read: {', '.join(map(str, unread[:20]))}" if unread else ""]))
    elif by["critical"]:
        level, why = "not_ready", "A main conclusion or the integrity of the work is in question."
    elif by["major"]:
        level, why = "major_revision", "A conclusion must be limited, or more work is needed."
    elif by["moderate"]:
        level, why = "revision", "Arguments or descriptions are incomplete."
    elif by["minor"]:
        level, why = "minor_revision", "Only wording and format are open."
    else:
        level, why = "no_open_point", "No point is open. This is not an approval."
    return clean({"title": d["title"], "scholar": d.get("scholar"), "round": n, "pages": pages, "readiness": level, "because": why, "open": by, "still_draft": [f["id"] for f in d["findings"] if f["state"] == "draft"], "dropped": [f["id"] for f in d["findings"] if f["state"] == "dropped"], "solved": [f["id"] for f in d["findings"] if f["state"] == "solved"],
                  "areas": areas, "areas_not_judged": missing, "pages_not_read": unread, "serious_without_a_point": worst, "refused": sum(len(r["refused"]) for r in d["readings"]), "supervisor_decision": d["decision"] if (d["decision"] or {}).get("round") == n else None, "note": NOTE})


def report(folder, out) -> dict:
    """The ten-part review as .md or .docx."""
    d, s = _load(folder), status(folder)
    draft, live = s["still_draft"], [f for f in d["findings"] if f["state"] in ("draft", "confirmed")]
    live.sort(key=lambda f: (SEVERITY.index(f["severity"]), list(AREAS).index(f["area"])))
    group = lambda areas, least="minor": [f for f in live if f["area"] in areas and SEVERITY.index(f["severity"]) <= SEVERITY.index(least)]

    def points(fs, none):
        L = []
        for f in fs:
            L += [f"### {f['id']}. {cell(f['title'])}" + (" (draft)" if f["state"] == "draft" else ""), "", f"{f['severity'].capitalize()}. {AREAS[f['area']]}" + (f", {spot(f)}" if spot(f) else "") + ".", "",
                  *([f"> {cell(f['quote'])}"] if f["basis"] == "quote" else [f"Not found in the text. Words looked for: {', '.join(map(cell, f['looked_for']))}."]), "", cell(f["why"]), ""]
        return L or [none, ""]

    decided = s["supervisor_decision"]
    L = [f"# Supervisor review: {cell(d['title'])}", ""] + ([f"Scholar: {cell(d['scholar'])}", ""] if d.get("scholar") else [])
    L += [("**DRAFT. " + f"{len(draft)} of {len(d['findings'])} points have not been decided by the supervisor.** " if draft else "") + NOTE, "", "## 1. Executive summary", "",
          f"Version {s['round']}, {s['pages']} pages. Open points: " + ", ".join(f"{len(s['open'][k])} {k}" for k in SEVERITY) + f". State by the rule in part 10: **{s['readiness'].replace('_', ' ')}**. {s['because']}", ""]
    L += table([{"area": AREAS[a], "judgement": JUDGE[s["areas"][a]["judgement"]] if a in s["areas"] else "Not judged", "reason": s["areas"].get(a, {}).get("reason")} for a in AREAS], ["area", "judgement", "reason"])
    L += ["## 2. Research strengths", ""] + ([f"- {cell(x['text'])} ({spot(x) or 'place not known'}: \"{cell(x['quote'])}\")" for x in d["strengths"] if x["round"] == s["round"]] or ["None recorded."]) + [""]
    method, gaps, cites = ("methodology", "sampling", "statistics"), ("gap", "literature", "findings"), ("citations",)
    top = [f for f in live if f["severity"] == "critical"]
    rest = lambda fs: [f for f in fs if f["severity"] != "critical"]
    L += ["## 3. Critical issues", ""] + points(top, "None.")
    L += ["## 4. Methodological concerns", ""] + points(rest(group(method)), "None beyond the critical issues.")
    L += ["## 5. Evidence gaps", ""] + points(rest(group(gaps)), "None beyond the critical issues.")
    L += ["## 6. Citation issues", ""] + points(rest(group(cites)), "None beyond the critical issues.")
    others = rest([f for f in live if f["area"] not in method + gaps + cites])
    L += ["## 7. Recommended revisions", ""] + (points(others, "") if others else []) + (table([{"point": f["id"], "do": f["revision"]} for f in live], {"point": "Point", "do": "What to change, and how to see that it is done"}) if live else ["None.", ""])
    L += ["## 8. Priority classification", ""] + table([{"class": k.capitalize(), "means": MEANING[k], "points": ", ".join(s["open"][k]) or "none"} for k in SEVERITY], ["class", "means", "points"])
    L += ["## 9. Questions for the scholar", ""] + [f"{i}. {cell(q)}" for i, q in enumerate(d["questions"], 1)] + ([] if d["questions"] else ["None recorded."]) + [""]
    L += ["## 10. Overall readiness assessment", "", f"State by rule: **{s['readiness'].replace('_', ' ')}**. {s['because']}", "", "Rule: a part not read or an area not judged means incomplete. Then the heaviest open point decides: critical, not ready; major, major revision; moderate, revision; minor, minor revision.", "",
          "Supervisor's judgement: " + (f"{cell(decided['text'])} ({cell(decided['by'])}, {decided['at'][:10]})" if decided else blank("the supervisor's own judgement, name and date")), ""]
    closed = [f for f in d["findings"] if f["state"] in ("dropped", "solved")]
    if closed:
        L += ["## Closed points", ""] + [f"- {f['id']} {cell(f['title'])}: {f['state']} by {cell(f['decisions'][-1]['by'])}. {cell(f['decisions'][-1]['note'])}" for f in closed] + [""]
    if s["refused"]:
        L += [f"{s['refused']} proposed remarks were refused because the text did not bear them out or they repeated another.", ""]
    return {**write(L, out), "readiness": s["readiness"], "draft_points": len(draft)}
