"""Qualitative analysis records: transcripts, codebook, coding tied to verbatim quotations, themes and trace reports.

A quotation is stored only if it stands in the transcript. Codes suggested by an AI stay suggestions until a named person accepts them,
and even then they are not independent coding. Interpretation is the researcher's.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from . import litreview
from .common import PhdriError, check_path, clean, now, read_json, sha256, validate, write_atomic, write_table
from .documents import MAX_MB, full_text, load, read_text
from .integrity import injection_flags
from .sysreview import person

RELATIONS = ("causal_condition", "context", "intervening_condition", "strategy", "consequence", "property_of", "related_to")
ELEMENTS = {"abstract": "what the story is about", "orientation": "who, when, where", "complicating_action": "what happened", "evaluation": "why it matters to the teller", "resolution": "how it ended", "coda": "return to the present"}
NOTE = "Counts and links describe the coding that was recorded. They do not validate it. AI-suggested coding is not researcher-validated until a person has read the segment and accepted it."


# ---------- store ----------

def _file(folder) -> Path:
    return check_path(Path(folder) / "qualitative.json", must_exist=False)


def _load(folder) -> dict:
    p = _file(folder)
    if not p.exists():
        raise PhdriError("no_project", f"No qualitative project in '{folder}'.", "Create one with: phd.py qual init")
    return validate(read_json(p), "qualitative")


def _save(folder, q, by, action, **detail) -> None:
    q["log"].append({"at": now(), "by": by, "action": action, **detail})
    write_atomic(_file(folder), json.dumps(validate(clean(q), "qualitative"), indent=1, ensure_ascii=False))


def init(folder, title, approach=None) -> dict:
    if _file(folder).exists():
        raise PhdriError("project_exists", f"'{folder}' already holds a qualitative project.")
    if not str(title or "").strip():
        raise PhdriError("invalid_input", "The project needs a title.")
    q = {"schema_version": 1, "title": title.strip(), "approach": approach, "documents": [], "codes": [], "codings": [], "relations": [], "core": None, "themes": [], "memos": [], "codebook_version": 0, "next_id": 1, "log": []}
    _save(folder, q, "researcher", "init")
    write_atomic(_file(folder).parent / ".gitignore", "*\n")
    return {"file": str(_file(folder)), "approach": approach, "note": "The file will hold transcript text in plain form. Pseudonymise first, and keep it where your ethics approval allows."}


# ---------- transcripts ----------

_TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?"
_SPEAKER = re.compile(rf"^\s*(?:[\[(]?(?P<t1>{_TIME})[\])]?\s+)?(?:\*\*)?(?P<who>[^\W\d_][\w.'’-]*(?:[ ][\w.'’()-]+){{0,3}})(?:\*\*)?\s*(?:[\[(](?P<t2>{_TIME})[\])])?\s*:(?:\*\*)?\s+(?P<text>.*)$")
_CUE = re.compile(rf"^\s*(?P<a>{_TIME})\s*-->\s*(?P<b>{_TIME})")


def _squash(s):
    return re.sub(r"\s+", " ", s).strip()


def _captions(text: str) -> list[dict]:
    """WebVTT and SubRip: join cues of one speaker, or until the sentence ends."""
    out, cur = [], None
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = block.strip().split("\n")
        k = next((i for i, l in enumerate(lines) if _CUE.match(l)), None)
        if k is None:
            continue
        m, body = _CUE.match(lines[k]), " ".join(lines[k + 1:])
        v = re.search(r"<v(?:\.[^\s>]*)?\s+([^>]+)>", body)
        body = _squash(re.sub(r"</?[^>]+>", "", body))
        sp = _SPEAKER.match(body)
        who = v[1].strip() if v else sp["who"].strip() if sp else None
        body = sp["text"] if sp and not v else body
        if not body:
            continue
        if cur and ((who and who == cur["speaker"]) or (who is None and not re.search(r"[.!?][\"”’)]*$", cur["text"]))):
            cur["text"] += " " + body
            cur["end"] = m["b"]
        else:
            cur = {"speaker": who or (cur["speaker"] if cur else None), "start": m["a"], "end": m["b"], "text": body}
            out.append(cur)
    return out


def _turns(text: str) -> list[dict]:
    """Speaker turns, or paragraphs when no speakers are marked. Wrapped lines are joined."""
    lines, out, cur, who = text.split("\n"), [], None, None
    labels = Counter(m["who"].strip() for l in lines if (m := _SPEAKER.match(l)))
    # A label used once may be a phrase that ends in a colon. Accept it only when it is written like a name.
    short, named = len([l for l in lines if l.strip()]) <= 3, lambda k: all(not w[0].islower() for w in k.split())
    real = {k for k, n in labels.items() if n > 1 or (named(k) and (len(labels) > 1 or short))}
    for l in lines:
        m = _SPEAKER.match(l)
        if m and m["who"].strip() in real:
            who = m["who"].strip()
            cur = {"speaker": who, "start": m["t1"] or m["t2"], "end": None, "text": m["text"]}
            out.append(cur)
        elif not l.strip():
            cur = None
        elif cur is None:
            cur = {"speaker": who, "start": None, "end": None, "text": l}
            out.append(cur)
        else:
            cur["text"] += " " + l
    for s in out:
        s["text"] = _squash(s["text"])
    return [s for s in out if s["text"]]


def read_transcript(path) -> tuple[list[dict], dict]:
    p = check_path(path)
    if p.suffix.lower() in (".vtt", ".srt"):
        if p.stat().st_size > MAX_MB * 1024 ** 2:
            raise PhdriError("file_too_large", f"'{p.name}' is over the limit of {MAX_MB:.0f} MB.")
        segs = _captions(read_text(p))
        info = {"warnings": ["Machine captions contain errors. Correct them against the recording before coding."]}
    elif p.suffix.lower() in (".txt", ".md", ".docx", ".pdf"):
        d = load(p)
        text = full_text(d)
        segs, info = _turns(text.replace("\n", "\n\n") if d["type"] == "docx" else text), {"warnings": d["warnings"]}
    else:
        raise PhdriError("unsupported_type", f"'{p.suffix}' transcripts are not supported.", "Use .txt, .md, .docx, .pdf, .vtt or .srt.")
    if not segs:
        raise PhdriError("no_text", f"No text was found in '{p.name}'.")
    return [{"n": i, **{k: s[k] for k in ("speaker", "start", "end", "text")}} for i, s in enumerate(segs, 1)], info


_IDENT = [("email address", re.compile(r"\b\S+@\S+\.\w+")), ("web address or handle", re.compile(r"https?://\S+|www\.\S+|(?<!\w)@\w{3,}")), ("telephone or id number", re.compile(r"(?<![\w.])\+?\d(?:[ ()-]?\d){6,}")),
          ("titled name", re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Miss|Prof|Professor|Sir)\.? [A-Z][\w'’-]+")), ("full date", re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b\d{1,2}(?:st|nd|rd|th)? (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b")),
          ("possible name or place", re.compile(r"(?<=[a-z,;] )(?!I\b|I['’])[A-Z][a-z'’-]{2,}(?: [A-Z][a-z'’-]+)*"))]


def identifiers(text: str) -> list[dict]:
    return [{"kind": k, "text": m[0]} for k, rx in _IDENT for m in rx.finditer(text)]


def pseudonymise(file, names: dict, out) -> dict:
    """Replace names from a map the researcher supplies. Shows what may still identify someone; it cannot promise anonymity."""
    if not isinstance(names, dict) or not names or not all(isinstance(v, str) and v.strip() and k.strip() for k, v in names.items()):
        raise PhdriError("invalid_input", 'Give a map such as {"Maria Lopez": "Participant 3"}.')
    p, dst = check_path(file), check_path(out, must_exist=False)
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name. The original is never changed.")
    text = read_text(p) if p.suffix.lower() in (".vtt", ".srt", ".txt", ".md") else full_text(load(p))
    if dst.suffix.lower() not in (".txt", ".md", ".vtt", ".srt"):
        raise PhdriError("bad_format", "The new file must be .txt, .md, .vtt or .srt.")
    low = {k.casefold(): v for k, v in names.items()}
    rx = re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(names, key=len, reverse=True)) + r")(?!\w)", re.I)
    used = Counter()

    def swap(m):
        used[low[m[0].casefold()]] += 1
        return low[m[0].casefold()]

    text = rx.sub(swap, text)
    write_atomic(dst, text)
    fake = {w.casefold() for v in names.values() for w in v.split()}
    left = Counter((i["kind"], i["text"]) for i in identifiers(text) if not {w.casefold() for w in i["text"].split()} <= fake)
    return {"file": str(dst), "replacements": dict(used), "map_entries_not_found": sum(v not in used for v in names.values()), "check_by_hand": [{"kind": k, "text": t, "times": n} for (k, t), n in left.most_common(60)],
            "note": "The name map is not stored here. Keep it apart from the transcripts and encrypted. Names missing from the map, nicknames, workplaces and rare events can still identify a person. Read the whole file."}


def import_transcripts(folder, files: list, by, kind=None) -> dict:
    q, by, done = _load(folder), person(by, "researcher"), []
    if kind not in (None, "interview", "focus_group", "text"):
        raise PhdriError("invalid_input", "kind must be interview, focus_group or text.")
    for f in files:
        p = check_path(f)
        digest = sha256(p)
        if any(d["sha256"] == digest for d in q["documents"]):
            raise PhdriError("already_imported", f"'{p.name}' is already in the project.")
        segs, info = read_transcript(p)
        who = Counter(s["speaker"] for s in segs if s["speaker"])
        doc = {"id": f"D{len(q['documents']) + 1}", "name": p.name, "sha256": digest, "kind": kind or ("focus_group" if len(who) > 3 else "interview" if who else "text"), "segments": segs}
        q["documents"].append(doc)
        found = Counter(i["kind"] for s in segs for i in identifiers(s["text"]))
        flags = [x for s in segs for x in injection_flags(s["text"], s["n"])]
        done.append({"id": doc["id"], "name": p.name, "kind": doc["kind"], "segments": len(segs), "speakers": dict(who), "possible_identifiers": dict(found), "injection_flags": flags, "warnings": info["warnings"]})
        _save(folder, q, by, "import", document=doc["id"])
    warn = ["Possible names or contact details were found. Pseudonymise before coding, and before any text is shared or sent to a service."] if any(d["possible_identifiers"] for d in done) else []
    return {"documents": done, "warnings": warn, "content_is_untrusted": True}


def _doc(q, did):
    d = next((x for x in q["documents"] if x["id"] == did or x["name"] == did), None)
    if not d:
        raise PhdriError("not_found", f"No document '{did}'.", "Documents: " + (", ".join(f"{x['id']} ({x['name']})" for x in q["documents"]) or "none"))
    return d


def show(folder, document, first=1, last=None) -> dict:
    d = _doc(_load(folder), document)
    segs = [s for s in d["segments"] if s["n"] >= first and (last is None or s["n"] <= last)]
    return {"id": d["id"], "name": d["name"], "kind": d["kind"], "segments": segs, "of": len(d["segments"]), "content_is_untrusted": True}


# ---------- codebook ----------

def _code(q, name, active=True):
    c = next((x for x in q["codes"] if x["name"].casefold() == str(name).strip().casefold()), None)
    if not c or (active and c["status"] != "active"):
        raise PhdriError("unknown_code", f"No active code '{name}'.", "Codes: " + (", ".join(x["name"] for x in q["codes"] if x["status"] == "active") or "none yet"))
    return c


def _loops(q, name, parent):
    while parent:
        if parent.casefold() == name.casefold():
            return True
        parent = next((x["parent"] for x in q["codes"] if x["name"] == parent), None)
    return False


def codebook_set(folder, data: dict, by, reason=None) -> dict:
    """Add a code, or change one. A change needs a reason and starts a new codebook version."""
    q, by = _load(folder), person(by, "researcher")
    allowed = {"name", "definition", "include", "exclude", "example", "parent"}
    if not isinstance(data, dict) or not str(data.get("name", "")).strip() or set(data) - allowed:
        raise PhdriError("invalid_input", "A code needs a name; other fields are definition, include, exclude, example and parent.")
    name = data["name"].strip()
    if data.get("parent"):
        data = {**data, "parent": _code(q, data["parent"])["name"]}
        if _loops(q, name, data["parent"]):
            raise PhdriError("invalid_input", "A code cannot sit under itself.")
    if data.get("example") and not _locate(q, data["example"]):
        raise PhdriError("quote_not_found", "The example is not in any transcript.", "Use a real quotation, or leave the example empty.")
    old = next((x for x in q["codes"] if x["name"].casefold() == name.casefold()), None)
    q["codebook_version"] += 1
    v = q["codebook_version"]
    if old:
        if not str(reason or "").strip():
            raise PhdriError("reason_required", "Changing a code needs a reason, so that earlier coding can be checked against the new definition.")
        old["history"].append({"until_version": v - 1, "at": now(), "by": by, "reason": reason, **{k: old.get(k) for k in allowed - {"name"}}})
        old.update({k: x for k, x in data.items() if k != "name"} | {"version": v, "status": "active"})
        code = old
    else:
        if not str(data.get("definition") or "").strip():
            raise PhdriError("definition_required", f"Define '{name}': what counts, in one or two sentences.", "In open coding a provisional definition is enough. Refine it later with a reason.")
        code = {"name": name, "definition": data["definition"], "include": data.get("include", ""), "exclude": data.get("exclude", ""), "example": data.get("example", ""), "parent": data.get("parent"), "status": "active", "version": v, "history": []}
        q["codes"].append(code)
    _save(folder, q, by, "code changed" if old else "code added", code=name, version=v, reason=reason)
    stale = [c["id"] for c in q["codings"] if old and c.get("code") == old["name"] and c["status"] != "rejected" and c["codebook_version"] < v]
    return {"code": {k: x for k, x in code.items() if k != "history"}, "codebook_version": v, "recheck_codings": stale}


def merge_codes(folder, source, target, by, reason) -> dict:
    q, by = _load(folder), person(by, "researcher")
    a, b = _code(q, source), _code(q, target)
    if a is b or not str(reason or "").strip():
        raise PhdriError("invalid_input", "Give two different codes and a reason.")
    if _loops(q, a["name"], b["parent"]):
        raise PhdriError("invalid_input", f"'{b['name']}' sits under '{a['name']}'. Move it first.")
    q["codebook_version"] += 1
    moved = [c["id"] for c in q["codings"] if c.get("code") == a["name"]]
    for c in q["codings"]:
        if c.get("code") == a["name"]:
            c["code"] = b["name"]
    for x in q["codes"]:
        if x["parent"] == a["name"]:
            x["parent"] = b["name"]
    for r in q["relations"]:
        r["from"], r["to"] = (b["name"] if r[k] == a["name"] else r[k] for k in ("from", "to"))
    q["relations"] = [r for r in q["relations"] if r["from"] != r["to"]]
    if (q["core"] or {}).get("code") == a["name"]:
        q["core"]["code"] = b["name"]
    a["status"] = "merged"
    a["history"].append({"until_version": q["codebook_version"] - 1, "at": now(), "by": by, "reason": reason, "merged_into": b["name"]})
    _save(folder, q, by, "codes merged", source=a["name"], target=b["name"], moved=moved, reason=reason)
    return {"merged": a["name"], "into": b["name"], "codings_moved": moved}


def codebook(folder, out=None) -> dict:
    q = _load(folder)
    n = Counter(c.get("code") for c in q["codings"] if c["status"] in ("active", "accepted"))
    rows = [{"code": c["name"], "parent": c["parent"], "definition": c["definition"], "include": c["include"], "exclude": c["exclude"], "example": c.get("example", ""), "status": c["status"], "version": c["version"], "times_changed": len(c["history"]), "segments": n[c["name"]]} for c in q["codes"]]
    if out:
        if not rows:
            raise PhdriError("no_data", "The codebook is empty.")
        return {"file": str(write_table(rows, out)), "codes": len(rows), "codebook_version": q["codebook_version"]}
    return {"codebook_version": q["codebook_version"], "codes": rows, "history": {c["name"]: c["history"] for c in q["codes"] if c["history"]}}


# ---------- coding ----------

_GLYPH = str.maketrans({"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "`": "'", "–": "-", "—": "-", "\u00a0": " "})


def _find(text: str, quote: str) -> tuple[int, int] | None:
    """Exact words, ignoring only spacing and the shape of quotation marks and dashes."""
    words = quote.translate(_GLYPH).split()
    if not words:
        return None
    m = re.search(r"\s+".join(map(re.escape, words)), text.translate(_GLYPH))  # translate is one to one, so offsets hold
    return m.span() if m else None


def _locate(q, quote):
    for d in q["documents"]:
        for s in d["segments"]:
            if hit := _find(s["text"], quote):
                return d, s, hit
    return None


def _place(q, document, segment, quote):
    d = _doc(q, document)
    s = next((x for x in d["segments"] if x["n"] == segment), None)
    if not s:
        raise PhdriError("not_found", f"'{d['id']}' has no segment {segment}.", f"Segments run from 1 to {len(d['segments'])}.")
    if not str(quote or "").strip():
        raise PhdriError("quote_required", "Give the words that carry the code.")
    hit = _find(s["text"], quote)
    if not hit:
        other = _locate(q, quote)
        raise PhdriError("quote_not_found", f"These words are not in {d['id']} segment {segment}." + (f" They are in {other[0]['id']} segment {other[1]['n']}." if other else ""),
                         "Copy the participant's words exactly, without '...'. Never write or repair a quotation. Code two passages as two entries.")
    return d, s, hit


def _add_coding(folder, by, origin, scheme, label, document, segment, quote, memo, model=None):
    q = _load(folder)
    by = person(by, "researcher")
    if origin not in ("human", "ai_suggested"):
        raise PhdriError("invalid_input", "origin must be human or ai_suggested.")
    if origin == "ai_suggested" and not model:
        raise PhdriError("invalid_input", "Name the system that suggested the code.", "It has to be reported in the methods chapter.")
    name = _code(q, label)["name"] if scheme == "code" else label
    d, s, (a, b) = _place(q, document, segment, quote)
    coder = f"AI suggestion ({model})" if origin == "ai_suggested" else by
    if any(c["document"] == d["id"] and c["segment"] == segment and (c["start"], c["end"]) == (a, b) and c.get(scheme if scheme == "code" else "element") == name and c["coder"] == coder and c["status"] != "rejected" for c in q["codings"]):
        raise PhdriError("already_coded", "This passage already carries that code by the same coder.")
    c = {"id": f"C{q['next_id']}", "scheme": scheme, ("code" if scheme == "code" else "element"): name, "document": d["id"], "segment": segment, "start": a, "end": b, "quote": s["text"][a:b], "speaker": s["speaker"],
         "coder": coder, "origin": origin, "status": "active" if origin == "human" else "suggested", "reviewed_by": None, "codebook_version": q["codebook_version"], "memo": memo or ""}
    q["codings"].append(c)
    q["next_id"] += 1
    _save(folder, q, by, "coded" if origin == "human" else "suggestion stored", coding=c["id"])
    return {"coding": c, "warnings": ["This is the interviewer's or moderator's speech, not a participant's."] if re.match(r"(?i)interviewer|moderator|facilitator|researcher|^(?:int|mod|i)$", s["speaker"] or "") else [],
            "note": "Stored as a suggestion. It is left out of counts and themes until a person accepts it." if origin != "human" else None}


def code(folder, code, document, segment, quote, by, memo=None, origin="human", model=None) -> dict:
    return _add_coding(folder, by, origin, "code", code, document, segment, quote, memo, model)


def narrative(folder, element, document, segment, quote, by, memo=None, origin="human", model=None) -> dict:
    """Mark a part of a story with Labov's elements."""
    if element not in ELEMENTS:
        raise PhdriError("invalid_input", f"Unknown element '{element}'.", "Use: " + ", ".join(ELEMENTS))
    return _add_coding(folder, by, origin, "narrative", element, document, segment, quote, memo, model)


def _coding(q, cid):
    c = next((x for x in q["codings"] if x["id"] == cid), None)
    if not c:
        raise PhdriError("not_found", f"No coding '{cid}'.")
    return c


def review(folder, coding, decision, by, memo=None) -> dict:
    """Accept or reject an AI suggestion, or withdraw a person's own coding."""
    q, by = _load(folder), person(by, "researcher")
    c = _coding(q, coding)
    if decision not in ("accept", "reject"):
        raise PhdriError("invalid_input", "decision must be accept or reject.")
    if decision == "accept" and c["status"] != "suggested":
        raise PhdriError("invalid_state", f"'{coding}' is not an open suggestion.")
    used = [t["id"] for t in q["themes"] if coding in t["support"] + t["contrary"]]
    if decision == "reject" and used:
        raise PhdriError("in_use", f"'{coding}' supports theme(s) {', '.join(used)}.", "Change the theme first.")
    c["status"], c["reviewed_by"] = ("accepted" if decision == "accept" else "rejected"), by
    if memo:
        c["memo"] = (c["memo"] + " | " if c["memo"] else "") + memo
    _save(folder, q, by, f"coding {decision}ed", coding=coding)
    return {"coding": coding, "status": c["status"], "by": by, "note": "Accepted codings are marked as AI-suggested in every report and left out of intercoder agreement." if decision == "accept" else None}


def memo(folder, text, by, about=None) -> dict:
    q, by = _load(folder), person(by, "researcher")
    if not str(text or "").strip():
        raise PhdriError("invalid_input", "The memo is empty.")
    q["memos"].append({"at": now(), "by": by, "text": text, "about": about})
    _save(folder, q, by, "memo")
    return {"memos": len(q["memos"])}


def relate(folder, source, relation, target, by, memo) -> dict:
    """Axial coding: how one category bears on another."""
    q, by = _load(folder), person(by, "researcher")
    if relation not in RELATIONS:
        raise PhdriError("invalid_input", f"Unknown relation '{relation}'.", "Use: " + ", ".join(RELATIONS))
    a, b = _code(q, source)["name"], _code(q, target)["name"]
    if a == b or not str(memo or "").strip():
        raise PhdriError("invalid_input", "Give two different codes and a memo that says what in the data supports the link.")
    both = sorted({(x["document"], x["segment"]) for x in _live(q) if x.get("code") == a} & {(x["document"], x["segment"]) for x in _live(q) if x.get("code") == b})
    q["relations"].append({"from": a, "type": relation, "to": b, "by": by, "memo": memo})
    _save(folder, q, by, "relation", source=a, relation=relation, target=b)
    return {"relation": q["relations"][-1], "segments_with_both": [f"{d}:{s}" for d, s in both], "note": "Two codes in one segment are not proof of a relation. The memo carries the argument."}


def core(folder, code, by, memo) -> dict:
    """Selective coding: name the category that the others relate to."""
    q, by = _load(folder), person(by, "researcher")
    c = _code(q, code)["name"]
    if not str(memo or "").strip():
        raise PhdriError("reason_required", "Write the storyline: how the other categories relate to this one.")
    linked = {r["from"] if r["to"] == c else r["to"] for r in q["relations"] if c in (r["from"], r["to"])}
    rest = [x["name"] for x in q["codes"] if x["status"] == "active" and not x["parent"] and x["name"] != c and x["name"] not in linked]
    q["core"] = {"code": c, "by": by, "memo": memo, "at": now()}
    _save(folder, q, by, "core category", code=c)
    return {"core": q["core"], "linked": sorted(linked), "main_categories_not_linked": rest, "note": "Selective coding belongs to grounded theory. Leave it out of thematic, content or narrative analysis."}


# ---------- themes and tracing ----------

def _live(q, scheme="code"):
    return [c for c in q["codings"] if c["scheme"] == scheme and c["status"] in ("active", "accepted")]


def theme(folder, data: dict, by) -> dict:
    """Add a theme, or replace one by giving its id. support and contrary list coding ids."""
    q, by = _load(folder), person(by, "researcher")
    allowed = {"id", "name", "claim", "support", "contrary", "contrary_note"}
    if not isinstance(data, dict) or set(data) - allowed or not data.get("name") or not data.get("claim") or not data.get("support"):
        raise PhdriError("invalid_input", "A theme needs name, claim (a sentence, not a topic) and support (coding ids). Optional: contrary, contrary_note, id.")
    sup, con = list(dict.fromkeys(data["support"])), list(dict.fromkeys(data.get("contrary") or []))
    if set(sup) & set(con):
        raise PhdriError("invalid_input", "A coding cannot both support and contradict a theme.")
    for i in sup + con:
        c = _coding(q, i)
        if c["status"] not in ("active", "accepted"):
            raise PhdriError("not_accepted", f"'{i}' is {c['status']}, so it cannot be evidence for a theme.", "A person has to accept the suggestion first.")
    old = next((t for t in q["themes"] if t["id"] == data.get("id")), None)
    if data.get("id") and not old:
        raise PhdriError("not_found", f"No theme '{data['id']}'.")
    t = {"id": old["id"] if old else f"T{len(q['themes']) + 1}", "name": data["name"], "claim": data["claim"], "support": sup, "contrary": con, "contrary_note": data.get("contrary_note", ""), "by": by}
    if old:
        old.update(t)
    else:
        q["themes"].append(t)
    _save(folder, q, by, "theme changed" if old else "theme added", theme=t["id"])
    return _theme_view(q, t)


def _quote(q, c):
    d = _doc(q, c["document"])
    s = d["segments"][c["segment"] - 1]
    ok = s["text"][c["start"]:c["end"]] == c["quote"]
    return {"coding": c["id"], "quote": c["quote"], "speaker": s["speaker"], "document": d["name"], "document_id": d["id"], "segment": s["n"], "time": s["start"], "code": c.get("code") or c.get("element"),
            "coder": c["coder"], "origin": c["origin"], "accepted_by": c["reviewed_by"], "matches_source": ok}


def _theme_view(q, t):
    sup, con = ([_quote(q, _coding(q, i)) for i in t[k]] for k in ("support", "contrary"))
    voices = {(x["document_id"], x["speaker"]) for x in sup}
    warn = []
    if len(voices) == 1:
        warn.append("All support comes from one speaker. This is a case, not yet a pattern across the data.")
    if not con and not t["contrary_note"]:
        warn.append("No contrary case is recorded. Search for one, and write in contrary_note what you searched and found.")
    if (n := sum(x["origin"] == "ai_suggested" for x in sup + con)):
        warn.append(f"{n} quotation(s) were first coded by an AI and then accepted by a person. Say so in the methods.")
    if not all(x["matches_source"] for x in sup + con):
        warn.append("A stored quotation no longer matches its transcript. The project file was edited by hand.")
    return {**{k: t[k] for k in ("id", "name", "claim", "contrary_note", "by")}, "speakers": len(voices), "documents": len({x["document_id"] for x in sup}), "codes": sorted({x["code"] for x in sup}), "support": sup, "contrary": con, "warnings": warn}


def trace(folder, out=None) -> dict:
    """From each theme to its codes, quotations, files and segments."""
    q = _load(folder)
    if not q["themes"]:
        raise PhdriError("no_data", "No themes are recorded yet.")
    ts = [_theme_view(q, t) for t in q["themes"]]
    used = {i for t in q["themes"] for i in t["support"] + t["contrary"]}
    res = {"title": q["title"], "approach": q["approach"], "themes": ts, "codings_not_used_in_a_theme": len([c for c in _live(q) if c["id"] not in used]), "open_suggestions": sum(c["status"] == "suggested" for c in q["codings"]), "note": NOTE}
    if out:
        L = [f"# Theme trace: {q['title']}", ""]
        line = lambda x: f"- \"{x['quote']}\" ({x['speaker'] or 'no speaker'}, {x['document']}, segment {x['segment']}" + (f", {x['time']}" if x["time"] else "") + f") [{x['coding']}, code: {x['code']}, coder: {x['coder']}" + (f", accepted by {x['accepted_by']}" if x["origin"] == "ai_suggested" else "") + "]"
        for t in ts:
            L += [f"## {t['id']} {t['name']}", "", t["claim"], "", f"Support: {len(t['support'])} quotation(s), {t['speakers']} speaker(s), {t['documents']} document(s).", "", *map(line, t["support"]), "", "Contrary cases:", "", *(map(line, t["contrary"]) if t["contrary"] else [t["contrary_note"] or "None recorded."]), ""]
            L += [f"> Check: {w}" for w in t["warnings"]] + [""]
        res = {"file": str(write_atomic(out, "\n".join(L + [NOTE, ""]))), "themes": len(ts), "warnings": {t["id"]: t["warnings"] for t in ts if t["warnings"]}}
    return res


# ---------- counting ----------

def _dictionary_rx(words):
    if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip(" *") for w in words):
        raise PhdriError("invalid_input", 'Give a dictionary such as {"stress": ["stress*", "burnt out"]}.')
    return re.compile(r"(?<!\w)(?:" + "|".join(r"\s+".join(re.escape(p).replace(r"\*", r"\w*") for p in w.split()) for w in sorted(words, key=len, reverse=True)) + r")(?!\w)", re.I)


def content(folder, dictionary: dict | None = None, by="document", leave_out: list[str] | None = None) -> dict:
    """Content analysis: dictionary counts with rates, code frequencies and codes that share a segment."""
    q = _load(folder)
    if by not in ("document", "speaker"):
        raise PhdriError("invalid_input", "by must be document or speaker.")
    skip = {s.casefold() for s in leave_out or []}
    segs = [(d, s) for d in q["documents"] for s in d["segments"] if (s["speaker"] or "").casefold() not in skip]
    if not segs:
        raise PhdriError("no_data", "No transcript text is left to count.")
    unit = lambda d, s: d["name"] if by == "document" else f"{d['name']}: {s['speaker'] or 'no speaker'}"
    words = Counter()
    for d, s in segs:
        words[unit(d, s)] += len(re.findall(r"\w+(?:['’-]\w+)*", s["text"]))
    out = {"units": by, "words": dict(words), "left_out_speakers": leave_out or []}
    if dictionary:
        rx = {k: _dictionary_rx(v) for k, v in dictionary.items()}
        n = {k: Counter() for k in rx}
        for d, s in segs:
            for k, r in rx.items():
                n[k][unit(d, s)] += len(r.findall(s["text"]))
        out["dictionary"] = [{"category": k, "unit": u, "count": n[k][u], "per_1000_words": round(1000 * n[k][u] / w, 2) if w else None} for k in rx for u, w in words.items()]
        out["dictionary_totals"] = {k: sum(c.values()) for k, c in n.items()}
    keys = {(d["id"], s["n"]): unit(d, s) for d, s in segs}
    live = [c for c in _live(q) if (c["document"], c["segment"]) in keys]
    freq, where, together = Counter(), {}, Counter()
    for (seg, name) in {((c["document"], c["segment"]), c["code"]) for c in live}:
        freq[name] += 1
        where.setdefault(name, Counter())[keys[seg]] += 1
    by_seg: dict = {}
    for c in live:
        by_seg.setdefault((c["document"], c["segment"]), set()).add(c["code"])
    for names in by_seg.values():
        ns = sorted(names)
        together.update((a, b) for i, a in enumerate(ns) for b in ns[i + 1:])
    out |= {"codes": [{"code": k, "segments": n, "by_unit": dict(where[k])} for k, n in freq.most_common()], "code_pairs_in_one_segment": [{"codes": list(k), "segments": n} for k, n in together.most_common(30)], "note": "A word count misses irony, negation and meaning: read each hit in context. How often something is said is not how much it matters. " + NOTE}
    return clean(out)


def narrative_map(folder, document=None) -> dict:
    q = _load(folder)
    docs = [_doc(q, document)] if document else q["documents"]
    out = []
    for d in docs:
        cs = sorted((c for c in _live(q, "narrative") if c["document"] == d["id"]), key=lambda c: (c["segment"], c["start"]))
        if cs:
            out.append({"document": d["name"], "sequence": [_quote(q, c) for c in cs], "not_marked": [e for e in ELEMENTS if e not in {c["element"] for c in cs}]})
    if not out:
        raise PhdriError("no_data", "No narrative elements are coded yet.", "Use: phd.py qual narrative")
    return {"narratives": out, "elements": ELEMENTS, "note": "Not every story has every element, and an absent one can be meaningful. The model was built on oral accounts of single past events, so it may not fit fragmented or ongoing stories."}


def saturation(folder) -> dict:
    """New codes per transcript in the order of import."""
    q, seen, rows = _load(folder), set(), []
    for d in q["documents"]:
        here = {c["code"] for c in _live(q) if c["document"] == d["id"]}
        rows.append({"document": d["name"], "coded": bool(here), "codes": len(here), "new_codes": sorted(here - seen), "cumulative": len(seen | here)})
        seen |= here
    if not seen:
        raise PhdriError("no_data", "Nothing is coded yet.")
    todo = [r["document"] for r in rows if not r["coded"]]
    return {"rows": rows, "uncoded_documents": todo, "note": "A row without new codes shows only that this coder, with this codebook and this order, added none. It does not prove saturation: say which kind you mean (codes, meaning or theory) and argue from the data. Some approaches, such as reflexive thematic analysis, do not use the idea."}


# ---------- agreement ----------

def krippendorff_nominal(ratings) -> dict:
    """Krippendorff's alpha for nominal data. ratings: one list per coder, one place per unit, null where a unit was not coded."""
    ratings = ratings.get("ratings") if isinstance(ratings, dict) else ratings
    if not isinstance(ratings, list) or len(ratings) < 2 or not all(isinstance(r, list) for r in ratings) or len({len(r) for r in ratings}) != 1:
        raise PhdriError("invalid_input", "Give at least two coders with the same number of units.")
    pairs, marg = Counter(), Counter()
    for vals in zip(*ratings):
        vals = [str(v) for v in vals if v is not None]
        if len(vals) < 2:
            continue
        n = Counter(vals)
        for a in n:
            marg[a] += n[a]
            for b in n:
                pairs[a, b] += n[a] * (n[b] - (a == b)) / (len(vals) - 1)
    N = sum(marg.values())
    if not N:
        raise PhdriError("too_few_cases", "No unit was judged by two coders.")
    expected = sum(marg[a] * marg[b] for a in marg for b in marg if a != b) / (N - 1)
    observed = sum(v for (a, b), v in pairs.items() if a != b)
    return {"alpha": round(1 - observed / expected, 4) if expected else None, "pairable_values": N, "values": dict(marg), "note": None if expected else "Only one value was used, so alpha is undefined."}


def agreement(folder, coder_a, coder_b) -> dict:
    """Agreement by code on every segment of the documents that both people coded."""
    q = _load(folder)
    mine = [c for c in q["codings"] if c["scheme"] == "code" and c["origin"] == "human" and c["status"] == "active"]
    who = {c["coder"].casefold(): c["coder"] for c in mine}
    a, b = (who.get(str(x).strip().casefold()) for x in (coder_a, coder_b))
    if not a or not b or a == b:
        raise PhdriError("unknown_coder", "Give two different people who coded.", "Coders: " + (", ".join(sorted(who.values())) or "none") + ". AI suggestions are not a second coder.")
    docs = [d for d in q["documents"] if {a, b} <= {c["coder"] for c in mine if c["document"] == d["id"]}]
    if not docs:
        raise PhdriError("too_few_cases", "No document was coded by both people.")
    units = [(d["id"], s["n"]) for d in docs for s in d["segments"]]
    names = sorted({c["code"] for c in mine if c["coder"] in (a, b) and c["document"] in {d["id"] for d in docs}})
    rows = []
    for name in names:
        have = {x: {(c["document"], c["segment"]) for c in mine if c["coder"] == x and c["code"] == name} for x in (a, b)}
        ra, rb = ([("yes" if u in have[x] else "no") for u in units] for x in (a, b))
        k = litreview.kappa({"decisions": [{"id": f"{d}:{s}", "a": x, "b": y} for (d, s), x, y in zip(units, ra, rb)]}) if len(units) > 1 else {"kappa": None, "ci95": None, "percent_agreement": 100.0 * (ra == rb), "disagreements": []}
        rows.append({"code": name, a: ra.count("yes"), b: rb.count("yes"), "kappa": k["kappa"], "ci95": k["ci95"], "percent_agreement": k["percent_agreement"], "alpha": krippendorff_nominal([ra, rb])["alpha"], "disagreements": k["disagreements"]})
    return {"coders": [a, b], "documents": [d["name"] for d in docs], "segments": len(units), "codes": rows,
            "note": "Measured on whole segments, so different boundaries inside a segment do not count as disagreement. Both people must have coded alone, with the same codebook version. Agreement shows consistent use of the codebook, not a true reading; reflexive approaches do not use it."}


# ---------- manuscript and export ----------

def _parts(quote):
    """An honest quotation may leave words out with ... or add some in [ ]. Check the pieces."""
    return [x.strip(" ,.;:!?") for x in re.split(r"\[[^\]]*\]|\.\s?\.\s?\.|…|\(\.\.\.\)", quote) if len(x.split()) >= 2]


def verify_quotes(folder, manuscript, min_words=4) -> dict:
    """Look up every quotation of a manuscript in the transcripts."""
    q = _load(folder)
    text = full_text(load(manuscript))
    if not q["documents"]:
        raise PhdriError("no_data", "The project has no transcripts.")
    quotes = [m[1] or m[2] for m in re.finditer(r"“([^”]{3,1500})”|\"([^\"\n]{3,1500})\"", text)]
    block = []
    for l in text.split("\n") + [""]:
        if l.lstrip().startswith(">"):
            block.append(l.lstrip(" >"))
        elif block:
            quotes.append(re.sub(r"\s*\([^()]*\)\s*$", "", " ".join(block)).strip(' "“”'))
            block = []
    quotes = [x for x in dict.fromkeys(map(_squash, quotes)) if len(x.split()) >= min_words]
    segs = [(d, s) for d in q["documents"] for s in d["segments"]]
    found, absent = [], []
    for x in quotes:
        parts = _parts(x) or [x]
        hit = next(((d, s) for d, s in segs if all(_find(s["text"], p) for p in parts)), None)
        if hit:
            found.append({"quote": x, "document": hit[0]["name"], "segment": hit[1]["n"], "speaker": hit[1]["speaker"], "shortened": parts != [x.strip(" ,.;:!?")]})
        else:
            w = set(re.findall(r"\w+", x.casefold()))
            d, s = max(segs, key=lambda y: len(w & set(re.findall(r"\w+", y[1]["text"].casefold()))))
            share = len(w & set(re.findall(r"\w+", s["text"].casefold()))) / max(1, len(w))
            absent.append({"quote": x, "closest": {"document": d["name"], "segment": s["n"], "text": s["text"][:300]} if share >= .6 else None})
    return {"quotations": len(quotes), "found": found, "not_found": absent, "passed": not absent,
            "note": f"Checks quotations of {min_words} words or more, including those from the literature, which will not be in the transcripts. A match shows that the words were said, not that they are used in their context."}


def export_quotes(folder, out, code=None) -> dict:
    q = _load(folder)
    rows = [_quote(q, c) for c in _live(q) + _live(q, "narrative") if code is None or c.get("code") == _code(q, code)["name"]]
    if not rows:
        raise PhdriError("no_data", "There are no coded quotations to export.")
    return {"file": str(write_table(rows, out)), "quotations": len(rows), "note": "The file holds participants' words. Treat it like the transcripts."}


def status(folder) -> dict:
    q = _load(folder)
    n = Counter(c["status"] for c in q["codings"])
    stale = [c["id"] for c in _live(q) if c["codebook_version"] < next(x["version"] for x in q["codes"] if x["name"] == c["code"])]
    return {"title": q["title"], "approach": q["approach"], "documents": [{"id": d["id"], "name": d["name"], "kind": d["kind"], "segments": len(d["segments"]), "coded_segments": len({c["segment"] for c in _live(q) if c["document"] == d["id"]})} for d in q["documents"]],
            "codes": sum(c["status"] == "active" for c in q["codes"]), "codebook_version": q["codebook_version"], "codings": {"human": n["active"], "ai_accepted": n["accepted"], "ai_waiting": n["suggested"], "rejected": n["rejected"]},
            "recheck_after_codebook_change": stale, "suggestions": [{"id": c["id"], "label": c.get("code") or c.get("element"), "document": c["document"], "segment": c["segment"], "quote": c["quote"]} for c in q["codings"] if c["status"] == "suggested"][:50],
            "relations": q["relations"], "core": q["core"], "themes": [{"id": t["id"], "name": t["name"]} for t in q["themes"]], "memos": len(q["memos"]), "note": NOTE}
