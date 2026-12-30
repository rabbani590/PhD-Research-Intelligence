"""Evidence record: which source, page and words stand behind each claim, who confirmed it, and what changed.

The program finds words and compares numbers. It never decides that a source supports a claim: only a named person can confirm that.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, sha256, similarity, validate, write_atomic

FILE = "evidence.json"
OUTCOMES = ("supports", "partly", "does_not_support", "contradiction_answered")
STANDING = {
    "directly_supported": "Directly supported by evidence", "interpretation": "Researcher interpretation", "model_hypothesis": "Model-generated hypothesis",
    "unverified": "Unverified assumption", "contradicted": "Contradicted by available evidence"}
BAD_SOURCE = {"retracted": "The source is retracted or withdrawn.", "mismatch": "The DOI belongs to another work.", "not_found": "The DOI does not exist."}
NOTE = ("A pass means that words, pages and links agree. It does not mean that a claim is true. 'Directly supported' needs a named person who read the passage. "
        "Good writing is never a reason for a better status.")
_STRONG = re.compile(r"\b(prov(?:e[sdn]?|ing)|caus(?:e[sd]?|ing|al)|demonstrates? that|leads? to|led to|results? in|increas(?:e[sd]|ing)|reduc(?:e[sd]|ing)|improv(?:e[sd]|ing)|all|always|never|every)\b", re.I)
_WEAK = re.compile(r"\b(associat\w+|correlat\w+|relat(?:ed|ion\w*)|may|might|could|suggest\w*|appear\w*|tend\w*|likely|possibl\w+|some|preliminary|pilot)\b", re.I)
_CAUSE = re.compile(r"\b(prov(?:e[sdn]?|ing)|caus(?:e[sd]?|ing|al)|leads? to|led to|results? in|increas(?:e[sd]|ing)|reduc(?:e[sd]|ing)|improv(?:e[sd]|ing))\b", re.I)
_NUM = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?")
_TURN = re.compile(r"\b(not|no|never|nor|neither|cannot|without|however|although|unless|except|fail(?:s|ed)?|except for|contrary)\b", re.I)


def flat(t: str) -> str:
    """Letters and digits only, but 3.5 stays different from 35."""
    return re.sub(r"[\W_]+", "", re.sub(r"(?<=\d)[.·](?=\d)", "ⁿ", re.sub(r"(?<=\d),(?=\d{3}\b)", "", (t or "").casefold())).replace("ⁿ", "dot"))


def _file(folder) -> Path:
    return check_path(Path(folder) / FILE, must_exist=False)


def load(folder) -> dict:
    p = _file(folder)
    if not p.is_file():
        raise PhdriError("no_evidence_record", f"No evidence record in '{folder}'.", "Run: evidence start")
    return validate(read_json(p), "evidence")


def _save(folder, d, action, id=None, by=None, why=None):
    d["log"].append({"at": now(), "action": action, "id": id, **({"by": by} if by else {}), **({"why": why} if why else {})})
    validate(d, "evidence")
    write_atomic(_file(folder), json.dumps(clean(d), indent=1, ensure_ascii=False))


def _get(xs, id, what):
    x = next((x for x in xs if x["id"] == id), None)
    if not x:
        raise PhdriError("not_found", f"No {what} '{id}'.", "See: evidence status")
    return x


def start(folder, title, ledger=None) -> dict:
    if not (title or "").strip():
        raise PhdriError("invalid_input", "The record needs a title.")
    if _file(folder).exists():
        raise PhdriError("would_overwrite", "An evidence record already exists here.", "Add to it with: evidence add")
    d = {"schema_version": 1, "title": title.strip(), "created": now(), "next": {"S": 1, "C": 1}, "sources": [], "claims": [], "log": []}
    data = from_ledger(read_json(ledger)) if ledger else None
    if data:
        _insert(folder, d, data)
    _save(folder, d, "start")
    return {"file": str(_file(folder)), "sources": len(d["sources"]), "claims": len(d["claims"]), "next": "Add sources and claims with evidence add, then run evidence check."}


def from_ledger(ledger: dict) -> dict:
    """Turn a claim ledger (schemas/claim-ledger.schema.json) into sources and claims."""
    validate(ledger, "claim-ledger")
    src, claims = {}, []
    for c in ledger["claims"]:
        s, ev = c.get("source") or {}, []
        main = {k: s[k] for k in ("doi", "document", "url", "archive", "dataset_sha256") if s.get(k)}
        if main:
            key = json.dumps(main, sort_keys=True)
            name = s.get("doi") or s.get("document") or s.get("url") or s.get("archive") or "dataset " + s["dataset_sha256"][:12]
            kind = "paper" if s.get("doi") else "document" if s.get("document") else "web" if s.get("url") else "archive" if s.get("archive") else "dataset"
            src.setdefault(key, {"key": key, "kind": kind, "citation": name if len(name) > 2 else f"document {name}", **{k: s[k] for k in ("doi", "url", "archive") if s.get(k)},
                                 "note": f"document: {s['document']}" if s.get("document") else f"SHA-256 {s['dataset_sha256']}" if s.get("dataset_sha256") else "from a claim ledger"})
            ev = [{"source": key, "relation": "supports", **{k: s[k] for k in ("page", "section", "test") if s.get(k)}}]
        claims.append({"key": c["id"], "text": c["text"], "class": {"suggestion": "interpretation"}.get(c["type"], c["type"]), "evidence": ev, **({"based_on": c["based_on"]} if c.get("based_on") else {}), **({"why": c["note"]} if c.get("note") else {})})
    return {"sources": list(src.values()), "claims": claims}


def _insert(folder, d, data) -> dict:
    base = check_path(folder, must_exist=False)
    keys, made = {}, {"sources": [], "claims": []}
    for s in data.get("sources", []):
        s = dict(s)
        key = s.pop("key", None)
        if s.get("doi"):
            from .citations import normalise_doi

            doi = normalise_doi(s["doi"])
            if not doi:
                raise PhdriError("invalid_input", f"'{s['doi']}' is not a DOI.", "Leave the DOI out if the work has none.")
            s["doi"] = doi
        digest = None
        if s.get("file"):
            f = check_path(Path(s["file"]) if Path(s["file"]).expanduser().is_absolute() else base / s["file"])
            if not f.is_file():
                raise PhdriError("not_a_file", f"'{f}' is not a file.")
            digest = sha256(f)
            s["file"] = f.relative_to(base).as_posix() if base in f.parents else str(f)
        old = next((x for x in d["sources"] if (s.get("doi") and s["doi"] == x.get("doi")) or (digest and digest == x.get("sha256"))), None)
        if old:
            for k, v in s.items():
                old.setdefault(k, v)
            old["sha256"] = old.get("sha256") or digest
            i = old["id"]
        else:
            i = f"S{d['next']['S']}"
            d["next"]["S"] += 1
            d["sources"].append({"id": i, **s, "sha256": digest, "added": now(), "check": {"status": "not_checked"}})
        made["sources"].append(i)
        if key:
            if key in keys:
                raise PhdriError("invalid_input", f"The key '{key}' is used twice.")
            keys[key] = i
    new, ckeys = [], {}
    for c in data.get("claims", []):
        i = f"C{d['next']['C']}"
        d["next"]["C"] += 1
        if c.get("key"):
            if c["key"] in ckeys:
                raise PhdriError("invalid_input", f"The key '{c['key']}' is used twice.")
            ckeys[c["key"]] = i
        new.append((i, c))
    known, claims = {s["id"] for s in d["sources"]}, {c["id"] for c in d["claims"]} | {i for i, _ in new}
    for i, c in new:
        ev = _evidence(c.get("evidence", []), keys, known, c["text"])
        based = [ckeys.get(b, b) for b in c.get("based_on", [])]
        gone = [b for b in based if b not in claims or b == i]
        if gone:
            raise PhdriError("unknown_claim", f"'{c['text'][:60]}' rests on claims that are not in the record: {gone}")
        d["claims"].append({"id": i, "text": c["text"].strip(), "class": c["class"], "origin": c.get("origin", "researcher"), **{k: c[k] for k in ("section", "confidence", "why", "opposing_search") if c.get(k)},
                            "evidence": ev, "based_on": based, "confirmations": [], "history": [], "added": now()})
        made["claims"].append(i)
    _no_circle(d)
    return made


def _no_circle(d):
    left = {c["id"]: set(c.get("based_on", [])) for c in d["claims"]}
    while left:
        free = [i for i, b in left.items() if not b & set(left)]
        if not free:
            raise PhdriError("circular", f"These claims rest on each other in a circle: {sorted(left)[:6]}")
        for i in free:
            del left[i]


def _evidence(rows, keys, known, text) -> list[dict]:
    out = []
    for e in rows:
        s = keys.get(e["source"], e["source"])
        if s not in known:
            raise PhdriError("unknown_source", f"'{text[:60]}' names the source '{e['source']}', which is not in the record.", "Add the source first, or in the same file with a key.")
        out.append({**e, "source": s, "location": {"status": "not_checked" if e.get("quote") else "no_quote"}})
    return out


def add(folder, data) -> dict:
    validate(data, "evidence-input")
    d = load(folder)
    made = _insert(folder, d, data)
    _save(folder, d, "add", ", ".join(made["sources"] + made["claims"]) or None)
    return {**made, "next": "Run evidence check to look up the quotations."}


def _print_of(c) -> str:
    """A confirmation counts only for the wording and evidence that the person saw."""
    body = [c["text"], c["class"], sorted(c.get("based_on", [])), [[e.get(k) for k in ("source", "relation", "page", "section", "quote", "test")] for e in c["evidence"]]]
    return hashlib.sha256(json.dumps(body, ensure_ascii=False).encode()).hexdigest()[:16]


def check(folder, online=False) -> dict:
    """Look every quotation up on its page, see whether files changed, and compare DOIs with the registries if asked."""
    from .documents import load as read

    d, base, docs = load(folder), check_path(folder), {}
    if online:
        from .citations import verify_doi

        for s in d["sources"]:
            if s.get("doi"):
                r = verify_doi(s["doi"], s.get("title"), s.get("year"), s.get("first_author"), s.get("container"))
                if r["checked"] or s["check"]["status"] == "not_checked":  # a failed lookup does not wipe an earlier answer
                    s["check"] = {"status": r["status"], "at": now(), "reason": r["reason"], "notices": r.get("notices")}
    notes = []
    for c in d["claims"]:
        for e in c["evidence"]:
            s = _get(d["sources"], e["source"], "source")
            if not e.get("quote"):
                e["location"] = {"status": "no_quote", "at": now()}
                continue
            if not s.get("file"):
                e["location"] = {"status": "not_checked", "at": now()}
                continue
            if s["id"] not in docs:
                f = check_path(Path(s["file"]) if Path(s["file"]).is_absolute() else base / s["file"], must_exist=False)
                docs[s["id"]] = "file_missing" if not f.is_file() else "file_changed" if sha256(f) != s["sha256"] else read(f)["pages"]
            pages = docs[s["id"]]
            if isinstance(pages, str):
                e["location"] = {"status": pages, "at": now()}
                continue
            q = flat(e["quote"])
            hits = [p for p in pages if q and q in flat(p["text"])]
            if not hits:
                two = next(([a["page"], b["page"]] for a, b in zip(pages, pages[1:]) if q and q in flat(a["text"]) + flat(b["text"])), None)  # runs over a page end
                e["location"] = {"status": "not_found", "at": now()} if not two else {"status": "found_no_page" if e.get("page") is None else "on_page" if str(e["page"]) in map(str, two) else "other_page", "at": now(), "found_on": two}
                continue
            nums = [p["page"] for p in hits]
            st = "found_no_page" if nums == [None] or e.get("page") is None else "on_page" if str(e["page"]) in map(str, nums) else "other_page"
            e["location"] = {"status": st, "at": now(), **({"found_on": nums} if nums != [None] else {})}
            near = _around(hits[0]["text"], e["quote"])
            if near:
                notes.append({"claim": c["id"], "source": s["id"], "kind": "words_left_out", "text": near, "why": "The sentence turns or denies something outside the quoted words."})
        notes += _compare(c)
    _save(folder, d, "check online" if online else "check")
    out = status(folder)
    return {**out, "to_look_at": notes}


def _around(text, quote):
    """The whole sentence, when words that turn its meaning were left out of the quotation."""
    q = flat(quote)
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)):
        if q in flat(s) and len(flat(s)) > len(q):
            i = [w.casefold() for w in _TURN.findall(s)]
            j = [w.casefold() for w in _TURN.findall(quote)]
            if len(i) > len(j):
                return s.strip()[:400]
    return None


def _compare(c) -> list[dict]:
    """Numbers and strength of the claim against the words quoted for it."""
    qs = " ".join(e["quote"] for e in c["evidence"] if e.get("quote") and e["relation"] == "supports")
    if not qs or c["class"] != "evidence":
        return []
    val = lambda t: {re.sub(r"[,−]", lambda m: "" if m[0] == "," else "-", n) for n in _NUM.findall(t)}
    out, lost = [], sorted(val(c["text"]) - val(qs))
    if lost:
        out.append({"claim": c["id"], "kind": "numbers_not_in_quotation", "text": ", ".join(lost), "why": "The claim gives numbers that the quoted words do not contain. Quote the place, or name the calculation."})
    if _CAUSE.search(c["text"]) and not _CAUSE.search(qs) and _WEAK.search(qs):
        out.append({"claim": c["id"], "kind": "stronger_than_source", "text": f"claim: {_CAUSE.search(c['text'])[0]}; source: {_WEAK.search(qs)[0]}", "why": "The claim speaks of an effect. The quoted words speak of a relation or a possibility."})
    elif _STRONG.search(c["text"]) and not _STRONG.search(qs) and _WEAK.search(qs):
        out.append({"claim": c["id"], "kind": "stronger_than_source", "text": f"claim: {_STRONG.search(c['text'])[0]}; source: {_WEAK.search(qs)[0]}", "why": "The claim is worded more strongly than the quoted words."})
    return out


def judge(folder, id, outcome, by, reason) -> dict:
    """A named person records whether the source supports the claim."""
    d = load(folder)
    c = _get(d["claims"], id, "claim")
    if outcome not in OUTCOMES:
        raise PhdriError("invalid_input", "outcome must be " + ", ".join(OUTCOMES) + ".")
    if not (by or "").strip() or len((reason or "").split()) < 4:
        raise PhdriError("invalid_input", "Give the name of the person who read the source, and the reason in a few words.")
    if re.fullmatch(r"\W*(claude|ai|an? ai|assistant|the model|model|llm|chatgpt|gpt\S*|bot)\W*", by.strip(), re.I):
        raise PhdriError("person_needed", "Only a person can confirm that a source supports a claim.", "The researcher reads the passage and gives their name.")
    if outcome in ("supports", "partly"):
        if not any(e["relation"] == "supports" for e in c["evidence"]) and c["class"] == "evidence":
            raise PhdriError("no_evidence", f"{id} has no supporting source to confirm.", "Add the source and the passage with evidence revise.")
        lost = [e["source"] for e in c["evidence"] if e["location"]["status"] in ("not_found", "file_changed", "file_missing")]
        if lost:
            raise PhdriError("quotation_not_found", f"The quotation for {id} could not be confirmed in {', '.join(lost)}.", "Correct the quotation or the file, then run evidence check again.")
    if outcome == "contradiction_answered" and not any(e["relation"] == "contradicts" for e in c["evidence"]):
        raise PhdriError("no_contradiction", f"{id} has no contradicting evidence on record.")
    c["confirmations"].append({"outcome": outcome, "by": by.strip(), "reason": reason, "at": now(), "of": _print_of(c)})
    _save(folder, d, f"judge {outcome}", id, by.strip(), reason)
    return row(d, c)


def revise(folder, id, data, why, by) -> dict:
    """Change a claim. The old wording and evidence stay in its history, and earlier confirmations no longer count."""
    d = load(folder)
    c = _get(d["claims"], id, "claim")
    if len((why or "").split()) < 3 or not (by or "").strip():
        raise PhdriError("reason_required", "Give the reason for the change, and who made it.")
    if not isinstance(data, dict) or not data or set(data) - {"text", "class", "origin", "section", "confidence", "why", "evidence", "based_on", "opposing_search"}:
        raise PhdriError("invalid_input", "Only text, class, origin, section, confidence, why, evidence, based_on and opposing_search can be changed.")
    validate({"claims": [{"text": c["text"], "class": c["class"], **data}]}, "evidence-input")
    if "evidence" in data:
        old = {json.dumps({k: v for k, v in e.items() if k != "location"}, sort_keys=True): e["location"] for e in c["evidence"]}
        data = {**data, "evidence": [{**e, "location": old.get(json.dumps({k: v for k, v in e.items() if k != "location"}, sort_keys=True), e["location"])} for e in _evidence(data["evidence"], {}, {s["id"] for s in d["sources"]}, c["text"])]}
    if "based_on" in data:
        gone = [b for b in data["based_on"] if b == id or b not in {x["id"] for x in d["claims"]}]
        if gone:
            raise PhdriError("unknown_claim", f"Not in the record: {gone}")
    changes = {k: [c.get(k), v] for k, v in data.items() if c.get(k) != v}
    if not changes:
        raise PhdriError("no_change", "Nothing would change.")
    c["history"].append({"at": now(), "by": by.strip(), "why": why, "changes": changes})
    c.update(data)
    _no_circle(d)
    _save(folder, d, "revise", id, by.strip(), why)
    return row(d, c)


def row(d, c, known=None) -> dict:
    """Everything that is known about one claim, and the standing that follows from fixed rules."""
    known = {} if known is None else known  # standings worked out so far
    src = {s["id"]: s for s in d["sources"]}
    sup, con = ([e for e in c["evidence"] if e["relation"] == r] for r in ("supports", "contradicts"))
    now_ = [x for x in c["confirmations"] if x["of"] == _print_of(c)]
    last = next((x for x in reversed(now_) if x["outcome"] != "contradiction_answered"), None)
    answered = any(x["outcome"] == "contradiction_answered" for x in now_)
    bad = sorted({BAD_SOURCE[src[e["source"]]["check"]["status"]] for e in sup if src[e["source"]]["check"]["status"] in BAD_SOURCE})
    where = [e["location"]["status"] for e in sup]
    if bad:
        ver = "source_problem"
    elif last and last["outcome"] == "does_not_support":
        ver = "rejected_by_reader"
    elif any(w in ("not_found", "file_changed", "file_missing") for w in where):
        ver = "quotation_not_found"
    elif last:
        ver = {"supports": "confirmed", "partly": "partly_confirmed"}[last["outcome"]]
    elif where and all(w in ("on_page", "found_no_page", "other_page") for w in where):
        ver = "words_found"
    else:
        ver = "not_checked"
    if con:
        opp = "answered" if answered else "present"
    else:
        opp = "none_found" if c.get("opposing_search") else "not_looked_for"
    why = None
    if con and not answered or ver == "rejected_by_reader":
        stand, why = "contradicted", "A reader found that the source does not support it." if ver == "rejected_by_reader" else "Contradicting evidence is on record and not answered."
    elif c["class"] == "evidence":
        ok = ver == "confirmed" and sup
        stand = "directly_supported" if ok else "unverified"
        why = None if ok else {"source_problem": " ".join(bad), "quotation_not_found": "The quotation was not found in the source.", "partly_confirmed": "A reader confirmed only part of it. Narrow the wording.",
                               "words_found": "The words are in the source. No person has confirmed yet that they support the claim.", "not_checked": "No checked passage stands behind it."}.get(ver, "No source is given.")
    elif c["class"] == "assumption":
        stand = "unverified"
    elif c["origin"] == "model" and not (last and last["outcome"] == "supports"):
        stand = "model_hypothesis"
    elif c["class"] == "hypothesis":
        stand, why = ("model_hypothesis", None) if c["origin"] == "model" else ("unverified", "A hypothesis of the researcher that has not been tested.")
    else:
        stand = "interpretation"
    for b in c.get("based_on", []):
        if b not in known:
            row(d, _get(d["claims"], b, "claim"), known)
    known[c["id"]] = stand
    base = [b for b in c.get("based_on", []) if known[b] in ("unverified", "contradicted", "model_hypothesis")]
    if c["class"] == "interpretation" and not c.get("based_on"):
        why = why or "It names no evidence that it interprets."
    stale = bool(c["confirmations"]) and not now_
    return clean({"id": c["id"], "text": c["text"], "class": c["class"], "origin": c["origin"], "section": c.get("section"), "standing": stand, "label": STANDING[stand], "why": why, "verification": ver, "contradictory_evidence": opp, "confidence": c.get("confidence"),
                  "sources": [{"source": e["source"], "citation": src[e["source"]]["citation"], "relation": e["relation"], "page": e.get("page"), "section": e.get("section"), "location": e["location"]["status"], **({"found_on": e["location"]["found_on"]} if e["location"].get("found_on") else {})} for e in c["evidence"]],
                  "based_on": c.get("based_on", []), "weak_basis": base, "confirmed_by": last["by"] if last else None, "confirmation_out_of_date": stale, "versions": len(c["history"]) + 1})


def status(folder) -> dict:
    d = load(folder)
    known = {}
    rows = [row(d, c, known) for c in d["claims"]]
    from .integrity import overclaim_flags

    problems = [{"claim": r["id"], "problem": r["why"] or r["label"]} for r in rows if r["standing"] == "contradicted" or r["verification"] in ("source_problem", "quotation_not_found")]
    problems += [{"claim": r["id"], "problem": "It rests on claims that are not confirmed: " + ", ".join(r["weak_basis"])} for r in rows if r["weak_basis"]]
    problems += [{"claim": r["id"], "problem": f"The page is wrong. Found on: {', '.join(map(str, s.get('found_on', [])))}"} for r in rows for s in r["sources"] if s["location"] == "other_page"]
    problems += [{"claim": r["id"], "problem": "It was changed after it was confirmed."} for r in rows if r["confirmation_out_of_date"]]
    problems += [{"claim": r["id"], "problem": f["kind"], "fix": f["fix"]} for r in rows for f in overclaim_flags(r["text"])]
    problems += [{"source": s["id"], "problem": f"The registry lists a notice: {', '.join(n.get('type', 'update') for n in s['check']['notices'])}. Read it."} for s in d["sources"] if s["check"].get("notices")]
    used = {e["source"] for c in d["claims"] for e in c["evidence"]}
    return clean({"title": d["title"], "sources": len(d["sources"]), "claims": len(rows), "by_standing": {k: sum(r["standing"] == k for r in rows) for k in STANDING}, "by_verification": {v: sum(r["verification"] == v for r in rows) for v in sorted({r["verification"] for r in rows})},
                  "not_looked_for_contrary_evidence": [r["id"] for r in rows if r["contradictory_evidence"] == "not_looked_for" and r["class"] == "evidence"], "problems": problems, "unused_sources": [s["id"] for s in d["sources"] if s["id"] not in used], "items": rows, "note": NOTE})


def trace(folder, id) -> dict:
    """One claim back to its passages, with its history and everything that rests on it."""
    d = load(folder)
    c = _get(d["claims"], id, "claim")
    src = {s["id"]: s for s in d["sources"]}
    up, todo = [], list(c.get("based_on", []))
    while todo:
        b = todo.pop(0)
        if b not in [u["id"] for u in up] and b != id:
            x = _get(d["claims"], b, "claim")
            up.append({k: v for k, v in row(d, x).items() if k in ("id", "text", "standing", "sources")})
            todo += x.get("based_on", [])
    return clean({**row(d, c), "evidence": [{**e, "source": {k: src[e["source"]].get(k) for k in ("id", "citation", "doi", "file", "sha256", "check")}} for e in c["evidence"]], "rests_on": up, "used_by": [x["id"] for x in d["claims"] if id in x.get("based_on", [])],
                  "opposing_search": c.get("opposing_search"), "confirmations": c["confirmations"], "history": c["history"], "note": NOTE})


_CITED = re.compile(r"\((?:[^()]*\b(?:19|20)\d{2}[a-z]?[^()]*)\)|\[\d+(?:\s*[,–-]\s*\d+)*\]|\b[A-Z][\w'-]+ (?:et al\.|and [A-Z][\w'-]+|& [A-Z][\w'-]+)? ?\((?:19|20)\d{2}")
_STAT = re.compile(r"\bp\s*[<=>]\s*0?\.\d+|\d(?:\.\d+)?\s?%|\b\d+\.\d+\b|\b(?:n|N|r|t|F|d|b|OR|HR|RR|M|SD)\s*=\s*[-−]?\d")


# The claim marks that report build writes, such as "[C1: data.csv, page 3]". They stand between a full stop and the next sentence.
_MARK = re.compile(r"\s*\[[A-Za-z]{1,4}\d+: [^\]\n]*(?:\n[^\]\n]*)?\]")


def coverage(folder, files) -> dict:
    """Sentences of a draft that state something checkable, and whether a claim in the record stands behind them."""
    from .documents import load as read

    d = load(folder)
    rows = {r["id"]: r for r in (row(d, c) for c in d["claims"])}
    out, n = [], 0
    for f in files:
        doc = read(f)
        for p in doc["pages"]:
            text = re.split(r"(?mi)^\s*#*\s*(?:references|bibliography|works cited)\s*$", p["text"])[0]
            for para in re.split(r"\n\s*\n|\n(?=#)", text):
                if para.lstrip().startswith("#") and "\n" not in para.strip():
                    continue
                for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“(])", re.sub(r"\s+", " ", _MARK.sub("", re.sub(r"(?m)^#.*$", "", para))).strip()):
                    why = [k for k, rx in (("statistic", _STAT), ("citation", _CITED), ("strong wording", _CAUSE)) if rx.search(s)]
                    if len(s.split()) < 4 or not why:
                        continue
                    n += 1
                    best = max(((similarity(s, r["text"]), i) for i, r in rows.items()), default=(0, None))
                    hit = next((i for i, r in rows.items() if len(flat(r["text"])) > 20 and (flat(r["text"]) in flat(s) or flat(s) in flat(r["text"]))), best[1] if best[0] >= .75 else None)
                    if hit is None or rows[hit]["standing"] != "directly_supported":
                        out.append({"file": doc["file"], "page": p["page"], "sentence": s[:300], "because": why, "claim": hit, "standing": rows[hit]["standing"] if hit else "not_in_the_record"})
    return clean({"checkable_sentences": n, "supported": n - len(out), "in_record_but_not_supported": sum(bool(x["claim"]) for x in out), "not_in_record": sum(not x["claim"] for x in out), "sentences": out[:100],
                  "note": "Sentences are chosen by numbers, citations and strong verbs. Other sentences can also need evidence."})


def ledger(folder, out) -> dict:
    """Write a claim ledger for report build. Only wording and locators are kept there."""
    d = load(folder)
    src = {s["id"]: s for s in d["sources"]}
    claims = []
    for c in d["claims"]:
        r = row(d, c)
        t = {"directly_supported": "evidence", "interpretation": "interpretation"}.get(r["standing"], "assumption")
        x = {"id": c["id"], "type": t, "text": c["text"]}
        e = next((e for e in c["evidence"] if e["relation"] == "supports"), None)
        if t == "evidence":
            s = src[e["source"]]
            x["source"] = {**({"doi": s["doi"]} if s.get("doi") else {"dataset_sha256": s["sha256"]} if s["kind"] == "dataset" and s.get("sha256") else {"archive": s["archive"]} if s.get("archive") else {"url": s["url"]} if s.get("url") else {"document": s.get("file") or s["citation"]}), **{k: e[k] for k in ("page", "section", "test") if e.get(k)}}
        if t == "interpretation":
            x["based_on"] = c.get("based_on", [])
        if r["why"]:
            x["note"] = r["why"]
        claims.append(x)
    if not claims:
        raise PhdriError("empty", "The record has no claims.")
    dst = check_path(out, must_exist=False)
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    write_atomic(dst, json.dumps(validate({"claims": claims}, "claim-ledger"), indent=1, ensure_ascii=False))
    return {"file": str(dst), "claims": len(claims), "as_assumption": [c["id"] for c in claims if c["type"] == "assumption"], "note": "Claims without confirmed support are written as assumptions, so that a report cannot show them as evidence."}


def report(folder, out) -> dict:
    from .writer import cell, table, write

    d, s = load(folder), status(folder)
    L = [f"# Evidence report: {cell(d['title'])}", "", NOTE, "", "## Summary", ""] + table([{"standing": STANDING[k], "claims": v} for k, v in s["by_standing"].items()], ["standing", "claims"])
    if s["problems"]:
        L += ["## Problems", ""] + [f"- {p.get('claim') or p.get('source')}: {cell(p['problem'])}" for p in s["problems"]] + [""]
    if s["not_looked_for_contrary_evidence"]:
        L += ["Nobody recorded a search for contrary evidence for: " + ", ".join(s["not_looked_for_contrary_evidence"]) + ".", ""]
    for k, label in STANDING.items():
        rs = [r for r in s["items"] if r["standing"] == k]
        if rs:
            L += [f"## {label}", ""]
        for r in rs:
            c = _get(d["claims"], r["id"], "claim")
            L += [f"### {r['id']}", "", cell(r["text"]), ""]
            for e in c["evidence"]:
                x = _get(d["sources"], e["source"], "source")
                L += [f"- {e['relation'].capitalize()}: {cell(x['citation'])}" + (f", p. {cell(e['page'])}" if e.get("page") else "") + (f", {cell(e['section'])}" if e.get("section") else "") + (f": \"{cell(e['quote'])}\"" if e.get("quote") else "") + f" [{e['location']['status'].replace('_', ' ')}]"]
            L += [f"- Rests on: {', '.join(r['based_on'])}"] if r["based_on"] else []
            L += [f"- {x['outcome'].replace('_', ' ').capitalize()}, {cell(x['by'])}, {x['at'][:10]}: {cell(x['reason'])}" for x in c["confirmations"]]
            L += [f"- Changed by {cell(h['by'])}, {h['at'][:10]}: {cell(h['why'])}" for h in c["history"]]
            L += ["", f"Contrary evidence: {r['contradictory_evidence'].replace('_', ' ')}." + (f" {r['why']}" if r["why"] else ""), ""]
    L += ["## Sources", ""] + table([{"id": x["id"], "citation": x["citation"], "doi": x.get("doi"), "check": x["check"]["status"].replace("_", " "), "file": (x.get("sha256") or "")[:12]} for x in d["sources"]], {"id": "ID", "citation": "Source", "doi": "DOI", "check": "Registry check", "file": "File fingerprint"})
    return {**write(L, out), "by_standing": s["by_standing"], "problems": len(s["problems"])}
