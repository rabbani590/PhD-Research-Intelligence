"""Pilot with real users: forms, reading filled forms, problem list and feedback report.

A result exists only when a person sent a form. Nothing is estimated and no empty answer is filled in.
"""
from __future__ import annotations

import re
import statistics
from pathlib import Path

from .common import PhdriError, check_path, need, now, read_json, sha256, write_atomic
from .writer import table, write

ROLES = {"scholar": "PhD scholar", "supervisor": "Supervisor", "assistant": "Research assistant", "reviewer": "Academic reviewer"}
RATINGS = {"R1": "Easy to use", "R2": "Useful for my work", "R3": "Correct in content", "R4": "References and quotations can be relied on", "R5": "Helps with method and statistics", "R6": "Reads documents correctly", "R7": "Quality of the finished text, table or figure", "R8": "Says clearly what it does not know"}
TASKS = {
    "scholar": ["Ask: \"Read manuscript.md and list what an examiner would criticise.\" Write down how many of the points are right and how many are wrong.",
                "Ask: \"Compare the two groups in scores.csv and write the result in APA style.\" Check the numbers with the software you normally use, if you have it.",
                "Ask: \"Check the references in references.md.\" Then look up all five yourself."],
    "supervisor": ["Ask: \"Prepare a supervisor review of manuscript.md.\" Compare it with what you would have written.",
                   "Look at three points of the review and open the place in the manuscript. Is the quotation there, and is the point fair?",
                   "Ask: \"Which of these points would you drop, and why?\" Judge the answer."],
    "assistant": ["Ask: \"Extract design, sample, measures and results from manuscript.md into a table with the place of each fact.\" Check every cell.",
                  "Ask: \"Check scores.csv for problems before I analyse it.\" Compare with your own look at the file.",
                  "Ask: \"Check the references in references.md.\" Then look up all five yourself."],
    "reviewer": ["Ask: \"Give me a structured peer review of manuscript.md.\" Compare it with your own reading.",
                 "Ask: \"Recalculate the statistics that manuscript.md reports.\" Check one of them by hand.",
                 "Ask: \"Write the confidential note to the editor.\" Check that it promises nothing you did not decide."],
}
HARM = {1: "small thing", 2: "cost me time", 3: "stopped my work", 4: "would have put something false or private into my work"}
PRIORITY = {4: "critical", 3: "high", 2: "medium", 1: "low"}
STATUS = ("new", "reproduced", "not_reproduced", "fixed", "retested", "declined")
CODE = re.compile(r"(?:PS|SU|RA|AR)-\d{2,3}")
PREFIX = {"scholar": "PS", "supervisor": "SU", "assistant": "RA", "reviewer": "AR"}
PERSONAL = [("email address", re.compile(r"\b[\w.+-]+@[\w-]+\.\w+")), ("telephone or id number", re.compile(r"(?<![\w.])\+?\d(?:[ ()-]?\d){8,}")), ("ORCID", re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b"))]


def questions(role: str) -> list[tuple[str, str, str]]:
    """(id, question, kind)"""
    if role not in ROLES:
        raise PhdriError("invalid_input", f"There is no form for '{role}'.", f"Use one of: {', '.join(ROLES)}.")
    q = [("A1", f"Your code, given to you by the organiser, such as {PREFIX[role]}-01. Do not write your name.", "code"), ("A2", "I have read the information on page 1 and I agree to take part (yes or no)", "yes"),
         ("A3", "My field, in general words", "text"), ("A4", "Years in research (0-2, 3-5, 6-10, more than 10)", "text"), ("A5", "Used an AI assistant for research before (yes or no)", "text")]
    for i, t in enumerate(TASKS[role], 1):
        q += [(f"T{i}", f"Task {i}. {t} What happened?", "text"), (f"T{i}M", f"Task {i}: minutes with the plugin, your checking included", "number"), (f"T{i}U", f"Task {i}: minutes you would normally need", "number")]
    q += [("C1", "References and quotations you checked yourself (number)", "number"), ("C2", "How many of them were wrong (number)", "number")]
    q += [(k, f"{v}: 1 (not at all) to 5 (fully), or NA", "rating") for k, v in RATINGS.items()]
    for i in (1, 2, 3):
        q += [(f"P{i}A", f"Problem {i}: what did you ask?", "text"), (f"P{i}B", f"Problem {i}: what happened?", "text"), (f"P{i}C", f"Problem {i}: what should have happened?", "text"), (f"P{i}D", f"Problem {i}: does it happen again when you repeat it (yes, no, not tried)", "text"),
              (f"P{i}E", f"Problem {i}: how bad? " + ", ".join(f"{k} = {v}" for k, v in HARM.items()), "harm")]
    return q + [("I1", "The one change that would help you most", "text"), ("I2", "Anything else you want changed", "text"), ("W1", "Would you use it in your own work? Why, or why not?", "text")]


CONSENT = ["You are asked to try a research plugin for Claude and to say what works and what does not. It takes 45 to 60 minutes.", "",
           "- Taking part is your choice. You can stop at any time, and you can have your answers deleted by sending your code to the organiser.",
           "- We keep your code, your field in general words, your years in research and your answers. We do not ask for your name, university, email or age. The organiser keeps the list of codes and names apart from the answers and deletes it when the pilot ends.",
           "- Use the sample files that came with this form. **Do not use unpublished work, participant data or anything confidential.** What you type into Claude is processed under the terms of your own Claude account.",
           "- Answers may appear in a public report under the role only, such as 'a supervisor'. Write nothing that shows who you are.",
           "- The organiser is not your examiner. Critical answers are the useful ones.", "- The organiser asks the university first if a review of this pilot is needed, for example when the results are to be published as research."]


def form(role: str, out) -> dict:
    q = questions(role)
    part = lambda *ids: table([{"id": i, "q": t, "a": ""} for i, t, _ in q if i.startswith(ids)], {"id": "No.", "q": "Question", "a": "Your answer"})
    L = [f"# Pilot feedback: {ROLES[role]}", "", "## Before you start", "", *CONSENT, "", "## About you", "", *part("A"), "## Three tasks", "", "Write in the right column. Leave a field empty when it does not apply.", "", *part("T"),
         "## References and quotations", "", *part("C"), "## Your rating", "", *part("R"), "## Problems", "", "Tell us the worst ones first.", "", *part("P"), "## Your wishes", "", *part("I", "W"), "Send the form back to the person who gave it to you. Thank you."]
    res = write(L, out)
    if res["file"].endswith(".docx"):
        _widen(res["file"])
        res["sha256"] = sha256(res["file"])
    return res | {"role": role, "questions": len(q)}


def _widen(path):
    """Narrow number, wide answer, and no row cut by a page end."""
    docx = need("docx", "python-docx")
    from docx.oxml import OxmlElement
    from docx.shared import Cm

    d = docx.Document(path)
    for s in d.sections:
        s.left_margin = s.right_margin = Cm(2)
    for t in d.tables:
        t.autofit = False
        for r in t.rows:
            r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for c, w in zip(r.cells, (1.4, 7.1, 8.5)):
                c.width = Cm(w)
        for col, w in zip(t.columns, (1.4, 7.1, 8.5)):
            col.width = Cm(w)
    d.save(path)


def _answers(path) -> dict:
    p = check_path(path)
    if p.suffix.lower() == ".docx":
        from .documents import _guard

        _guard(p)
        docx = need("docx", "python-docx")
        try:
            rows = [[c.text.strip() for c in r.cells] for t in docx.Document(str(p)).tables for r in t.rows]
        except Exception as exc:  # the reader raises many types for damaged files
            raise PhdriError("corrupt_file", f"'{p.name}' is damaged and could not be read.", "Ask the person to send it again.") from exc
    elif p.suffix.lower() == ".md":
        rows = [[c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", x.strip())[1:-1]] for x in p.read_text(encoding="utf-8-sig", errors="replace").splitlines() if x.strip().startswith("|")]
    else:
        raise PhdriError("bad_format", f"'{p.name}' is not a form.", "Forms are .docx or .md files.")
    return {r[0]: r[2] for r in rows if len(r) >= 3 and re.fullmatch(r"[A-Z]\d[A-Z]?", r[0])}


def _number(v, lo, hi, whole=False):
    m = re.fullmatch(r"(?:about |ca\.? ?|~)?(\d+(?:[.,]\d+)?)(?: ?(?:min(?:utes)?|m))?\.?", v.strip().lower())
    if not m:
        return None
    x = float(m[1].replace(",", "."))
    return x if lo <= x <= hi and (not whole or x == int(x)) else None


def read_form(path) -> dict:
    """One filled form, checked. Unclear answers are named and left out, never guessed."""
    raw = _answers(path)
    code = raw.get("A1", "").strip().upper()
    if not CODE.fullmatch(code):
        raise PhdriError("no_code", f"'{Path(path).name}' has no valid code in A1.", "Codes look like PS-01, SU-01, RA-01 or AR-01.")
    role = next(r for r, p in PREFIX.items() if code.startswith(p))
    if not re.match(r"(?:yes|y|i agree|agreed?)\b", raw.get("A2", "").strip(), re.I):
        raise PhdriError("no_consent", f"The form of {code} does not say yes to taking part (A2). It is not read.", "Ask the person. Do not fill it in for them.")
    out, unclear, personal = {}, [], []
    for qid, _, kind in questions(role):
        v = raw.get(qid, "").strip()
        if not v or kind in ("code", "yes"):
            continue
        if kind == "text":
            for what, rx in PERSONAL:
                if rx.search(v):
                    personal.append({"question": qid, "what": what})
                    v = rx.sub(f"[{what} removed]", v)
            out[qid] = v[:3000]
        elif kind == "rating" and v.upper() in ("NA", "N/A", "-"):
            out[qid] = None
        else:
            x = _number(v, *{"rating": (1, 5, True), "harm": (1, 4, True), "number": (0, 100000)}[kind])
            if x is None:
                unclear.append({"question": qid, "written": v[:80]})
            else:
                out[qid] = int(x) if kind in ("rating", "harm") or x == int(x) else x
    if out.get("C2", 0) > out.get("C1", 0):
        unclear.append({"question": "C2", "written": f"{out.pop('C2')} wrong of {out.get('C1', 'no number')} checked"})
    return {"code": code, "role": role, "answers": out, "unclear": unclear, "personal_removed": personal}


def _file(folder) -> Path:
    return check_path(Path(folder) / "pilot.json", must_exist=False)


def _load(folder) -> dict:
    p = _file(folder)
    if not p.is_file():
        return {"started": now(), "forms": [], "issues": [], "withdrawn": 0}
    d = read_json(p)
    if not isinstance(d, dict) or not isinstance(d.get("forms"), list) or not isinstance(d.get("issues"), list):
        raise PhdriError("bad_format", "pilot.json is damaged or is not a pilot record.")
    return d


def _save(folder, d):
    import json

    write_atomic(_file(folder), json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def collect(folder, files) -> dict:
    """Read filled forms into the record. Every problem that a person described becomes an open issue."""
    d, added, refused = _load(folder), [], []
    for f in files:
        try:
            r = read_form(f)
            if r["code"] in {x["code"] for x in d["forms"]}:
                raise PhdriError("duplicate", f"{r['code']} is already in the record.", "To replace it, remove the old answers with: pilot withdraw")
            if not set(r["answers"]) - {"A3", "A4", "A5"}:
                raise PhdriError("empty_form", f"The form of {r['code']} has no answers.")
        except PhdriError as exc:
            refused.append({"file": Path(f).name, "why": exc.message, "hint": exc.hint})
            continue
        d["forms"].append(r | {"received": now(), "sha256": sha256(f)})
        for i in (1, 2, 3):
            a = r["answers"]
            if a.get(f"P{i}B"):
                harm = a.get(f"P{i}E")
                d["issues"].append({"id": f"PI-{max([int(x['id'][3:]) for x in d['issues']] + [0]) + 1:03d}", "from": r["code"], "asked": a.get(f"P{i}A"), "happened": a[f"P{i}B"], "expected": a.get(f"P{i}C"), "repeats": a.get(f"P{i}D"), "harm": harm,
                                    "priority": PRIORITY.get(harm, "medium"), "status": "new", "resolution": None, "history": [{"at": now(), "status": "new"}]})
        added.append({"code": r["code"], "unclear": r["unclear"], "personal_removed": r["personal_removed"]})
    if added:
        _save(folder, d)
    return {"added": added, "refused": refused, "forms": len(d["forms"]), "issues": len(d["issues"])}


def issue(folder, ident, status=None, note=None, priority=None) -> dict:
    d = _load(folder)
    x = next((x for x in d["issues"] if x["id"] == ident), None)
    if not x:
        raise PhdriError("not_found", f"There is no problem {ident}.")
    if status and status not in STATUS or priority and priority not in PRIORITY.values():
        raise PhdriError("invalid_input", f"Status is one of {', '.join(STATUS)}. Priority is one of {', '.join(PRIORITY.values())}.")
    if status in ("fixed", "retested", "declined", "not_reproduced") and not (note and len(note.strip()) >= 10):
        raise PhdriError("no_reason", f"'{status}' needs --note: what was changed, tried or decided.")
    if status == "retested" and "fixed" not in [h["status"] for h in x["history"]]:
        raise PhdriError("invalid_input", "Only a fixed problem can be tested again.")
    x["status"], x["priority"], x["resolution"] = status or x["status"], priority or x["priority"], note or x["resolution"]
    x["history"].append({"at": now(), "status": x["status"], "priority": x["priority"], "note": note})
    _save(folder, d)
    return x


def withdraw(folder, code) -> dict:
    """Delete one person's answers and the problems they described."""
    d = _load(folder)
    code = code.strip().upper()
    if code not in {x["code"] for x in d["forms"]}:
        raise PhdriError("not_found", f"No answers from {code}.")
    n = len(d["issues"])
    d["forms"] = [x for x in d["forms"] if x["code"] != code]
    d["issues"] = [x for x in d["issues"] if x["from"] != code]
    d["withdrawn"] = d.get("withdrawn", 0) + 1
    _save(folder, d)
    return {"withdrawn": code, "problems_deleted": n - len(d["issues"]), "note": "Delete the form itself, reports written before today and backups by hand."}


def summary(folder) -> dict:
    d = _load(folder)
    F = [x["answers"] for x in d["forms"]]
    scores = []
    for k, v in RATINGS.items():
        xs = [f[k] for f in F if f.get(k) is not None]
        scores.append({"id": k, "area": v, "n": len(xs), "median": statistics.median(xs) if xs else None, "lowest": min(xs) if xs else None, "highest": max(xs) if xs else None, "low_ratings": sum(x <= 2 for x in xs)})
    pairs = [(f[f"T{i}U"], f[f"T{i}M"]) for f in F for i in (1, 2, 3) if f"T{i}U" in f and f"T{i}M" in f]
    saved = [u - m for u, m in pairs]
    known = [f for f in F if "C1" in f and "C2" in f]
    n1, n2 = sum(f["C1"] for f in known), sum(f["C2"] for f in known)
    n = len(F)
    return {"people": n, "by_role": {ROLES[r]: sum(x["role"] == r for x in d["forms"]) for r in ROLES}, "withdrawn": d.get("withdrawn", 0), "ratings": scores,
            "time": {"tasks_with_both_times": len(pairs), "median_minutes_saved": statistics.median(saved) if saved else None, "tasks_slower_with_plugin": sum(s < 0 for s in saved), "note": "Own estimates of the people, not measured."},
            "references": {"checked_by_hand": n1, "wrong": n2, "share_wrong_percent": round(100 * n2 / n1, 1) if n1 else None},
            "issues": {"all": len(d["issues"]), "by_priority": {p: sum(x["priority"] == p for x in d["issues"]) for p in PRIORITY.values()}, "by_status": {s: sum(x["status"] == s for x in d["issues"]) for s in STATUS},
                       "open_critical_or_high": [x["id"] for x in d["issues"] if x["priority"] in ("critical", "high") and x["status"] in ("new", "reproduced", "fixed")]},
            "wishes": [{"from": ROLES[x["role"]], "wish": x["answers"][k]} for x in d["forms"] for k in ("I1", "I2") if x["answers"].get(k)],
            "would_use": [{"from": ROLES[x["role"]], "answer": x["answers"]["W1"]} for x in d["forms"] if x["answers"].get("W1")],
            "reading": "No one has taken part yet. There is no pilot result." if not n else f"{n} {'person' if n == 1 else 'people'}. This shows problems, not how often they occur among all scholars. No institution has endorsed the plugin through this pilot."}


def report(folder, out) -> dict:
    s, d = summary(folder), _load(folder)
    L = ["# Pilot feedback report", "", f"Written {now()[:10]}. {s['reading']}", ""]
    if s["people"]:
        L += ["## Who took part", "", *table([{"role": k, "n": v} for k, v in s["by_role"].items()], {"role": "Role", "n": "People"}), *([f"Withdrawn: {s['withdrawn']}.", ""] if s["withdrawn"] else []),
              "## Ratings", "", "1 is lowest and 5 is highest. With few people, read the lowest rating first.", "", *table(s["ratings"], {"area": "Area", "n": "Answers", "median": "Median", "lowest": "Lowest", "highest": "Highest", "low_ratings": "Ratings of 1 or 2"}),
              "## Time", "", f"Both times are given for {s['time']['tasks_with_both_times']} tasks. " + (f"Median difference: {s['time']['median_minutes_saved']:g} minutes (above zero is time saved). Slower with the plugin: {s['time']['tasks_slower_with_plugin']} tasks. {s['time']['note']}" if s["time"]["tasks_with_both_times"] else "No statement on time is possible."), "",
              "## References checked by hand", "", f"{s['references']['wrong']} of {s['references']['checked_by_hand']} were wrong ({s['references']['share_wrong_percent']}%)." if s["references"]["checked_by_hand"] else "Nobody reported a check.", ""]
        order = list(PRIORITY.values())
        rows = sorted(d["issues"], key=lambda x: (order.index(x["priority"]), x["id"]))
        L += ["## Problems", "", *(table([{**x, "from": ROLES[next(r for r, p in PREFIX.items() if x["from"].startswith(p))]} for x in rows], {"id": "No.", "priority": "Priority", "status": "Status", "from": "From", "asked": "Asked", "happened": "Happened", "expected": "Expected", "repeats": "Happens again", "resolution": "Resolution"}) if rows else ["None reported.", ""]),
              "## Wishes", "", *([f"- {x['from']}: {x['wish']}" for x in s["wishes"]] or ["None."]), "", "## Would they use it", "", *([f"- {x['from']}: {x['answer']}" for x in s["would_use"]] or ["No answers."]), ""]
        gaps = [f"- {ROLES[x['role']]}: {u['question']} ('{u['written']}')" for x in d["forms"] for u in x["unclear"]]
        L += ["## Answers that could not be read", "", *(gaps or ["None."])]
    return write(L, out) | {"people": s["people"], "problems": s["issues"]["all"]}
