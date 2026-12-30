"""Research Defence Mode: four reviewers challenge a manuscript, every challenge is tied to its text, and the record shows what was answered.

The program does not judge the research. It prepares the text, refuses challenges that the text does not bear out, and keeps the record.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, sha256, validate, write_atomic

REVIEWERS = ("methodology", "evidence", "statistics", "conclusions")
PEERS = ("methodology", "literature", "statistics", "presentation")  # the journal review set, see peer.py
SETS = {"defence": REVIEWERS, "peer_review": PEERS}
SEVERITY = ("critical", "major", "minor")
ANSWERS = ("defend", "revise", "accept_limit")
NOTE = ("These are challenges by an AI, prepared for the author. They are not peer review, an examination or a supervisor's approval, and an AI review must not be reported as an independent human review. "
        "No open challenge does not mean that the work is ready.")
_flat = lambda t: re.sub(r"[\W_]+", "", (t or "").casefold())


def _same(a: str, b: str) -> bool:
    """Whether two quotations are about the same passage: one holds the other, or they share a long run of words."""
    from difflib import SequenceMatcher

    a, b = _flat(a), _flat(b)
    return a in b or b in a or SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b)).size >= 30


def _file(folder) -> Path:
    return check_path(Path(folder) / "defence.json", must_exist=False)


def _load(folder) -> dict:
    p = _file(folder)
    if not p.is_file():
        raise PhdriError("no_defence", f"No defence record in '{folder}'.", "Run: defence start")
    d = read_json(p)
    if not isinstance(d, dict) or not all(isinstance(d.get(k), list) for k in ("rounds", "reviews", "findings")) or not d["rounds"]:
        raise PhdriError("bad_format", "defence.json is damaged or is not a defence record.", "Restore it from a backup.")
    return d


def _set(d) -> tuple:
    return SETS[d.get("kind", "defence")]


def _save(folder, d):
    write_atomic(_file(folder), json.dumps(clean(d), indent=2, ensure_ascii=False))


def _read(folder, files, n, kind="defence") -> tuple[dict, list]:
    """Put the manuscript into one text with numbered parts, and run the checks that need no judgement."""
    from . import integrity, reported, thesis
    from .documents import load

    files = [check_path(f) for f in files]
    if not files:
        raise PhdriError("invalid_input", "Give the manuscript, or its chapter files in order.")
    parts, flags, src = [], [], []
    for f in files:
        d = load(f)
        src.append({"file": d["file"], "sha256": d["sha256"]})
        flags += d["injection_flags"]
        for p in d["pages"]:
            text, whole = p["text"], []
            if p["page"] is None:  # files without pages are cut into parts at paragraph ends
                for para in text.split("\n"):
                    if whole and sum(map(len, whole)) + len(para) > 3500:
                        parts.append({"file": d["file"], "page": None, "text": "\n".join(whole)})
                        whole = []
                    whole.append(para)
                text = "\n".join(whole)
            parts.append({"file": d["file"], "page": p["page"], "text": text})
    if not any(p["text"].strip() for p in parts):
        raise PhdriError("no_text", "No text could be read from the manuscript.")
    for i, p in enumerate(parts, 1):
        p["n"] = i
    name = lambda p: f"[page {p['n']}" + (f": {p['file']}, page {p['page']}]" if p["page"] and (len(files) > 1 or p["page"] != p["n"]) else f": {p['file']}]" if len(files) > 1 else "]")
    out = check_path(Path(folder) / f"round-{n}" / "manuscript.txt", must_exist=False)
    write_atomic(out, "\n\n".join(f"{name(p)}\n{p['text']}" for p in parts) + "\n")
    text = "\n".join(p["text"] for p in parts)
    where = lambda ex: next((p["n"] for p in parts if _flat(ex) in _flat(p["text"])), None)
    leads = {r: [] for r in SETS[kind]}
    claims, form = ("conclusions", "evidence") if kind == "defence" else ("literature", "presentation")
    for r in reported.check_text([{"page": p["n"], "text": p["text"]} for p in parts])["problems"]:
        leads["statistics"].append({"page": r["page"], "text": r["written"], "why": r["why"]})
    for f in integrity.overclaim_flags(text):
        leads[claims].append({"page": where(f["excerpt"]), "text": f["excerpt"], "why": f"{f['kind']}. {f['fix']}"})
    kind = {"sample_size": "methodology", "alignment": "methodology", "placeholder": form, "cross_reference": form}
    for f in thesis.check(files)["findings"]:
        if f["check"] in kind:
            leads[kind[f["check"]]].append({"page": None, "at": f["location"], "text": f["message"], "why": f["check"]})
    return {"round": n, "at": now(), "files": src, "pages": len(parts), "printed_pages": all(p["page"] for p in parts), "manuscript": f"round-{n}/manuscript.txt", "leads": leads, "injection_flags": flags}, parts


def _parts(folder, d) -> list[str]:
    """The text of the latest round, page by page."""
    p = check_path(Path(folder) / d["rounds"][-1]["manuscript"])
    return re.split(r"(?m)^\[page \d+(?:: [^\n]*)?\]\n", p.read_text(encoding="utf-8"))[1:]


def start(folder, files, title=None, kind="defence", extra=None) -> dict:
    if _file(folder).exists():
        raise PhdriError("would_overwrite", "A defence record already exists here.", "Use defence revise for a new version, or another folder.")
    r, parts = _read(folder, files, 1, kind)
    if extra:  # further leads by reviewer
        for who, xs in extra(parts).items():
            r["leads"][who] += xs
    write_atomic(check_path(Path(folder) / ".gitignore", must_exist=False), "*\n")
    _save(folder, {"title": title or Path(files[0]).stem, "kind": kind, "created": now(), "rounds": [r], "reviews": [], "findings": []})
    return clean({"folder": str(check_path(folder)), "manuscript": str(check_path(Path(folder) / r["manuscript"])), "pages": r["pages"], "reviewers": SETS[kind], "leads": r["leads"], "injection_flags": r["injection_flags"],
                  "next": f"Give manuscript.txt and one reviewer's leads to each of the four reviewers, separately. Save each reply with: {'defence' if kind == 'defence' else 'peer'} add",
                  **({} if r["printed_pages"] else {"places": "This file has no fixed pages. The numbers in manuscript.txt are parts of the text. Give the heading of a section when you name a place."}), "note": "Leads come from pattern checks. A reviewer must confirm each in the text before using it."})


def _section(raw, q) -> str | None:
    """The heading above quoted words. Word and text files have no fixed pages, so the heading is the safe way to find a place."""
    head = None
    for text in raw:
        for block in re.split(r"(?m)^(?=#{1,6} )", text):
            m = re.match(r"#{1,6} +(.+)", block)
            head = m[1].strip() if m else head
            if q in _flat(block):
                return head
    return None


def spot(f) -> str:
    """How a report names the place of a finding."""
    return f"section '{f['section']}'" if f.get("section") else f"page {f['page']}" if f.get("page") else ""


def proof(f, raw) -> tuple[dict, str | None]:
    """Check one finding against the text: quoted words must be there, missing words must not. Returns it with its page, and the reason to refuse it."""
    pages = [_flat(t) for t in raw]
    f, bad = dict(f), None
    if f["basis"] == "quote":
        q = _flat(f["quote"])
        at = [i for i, t in enumerate(pages, 1) if q and q in t]
        if len(f["quote"].split()) < 4:
            bad = "The quotation is shorter than four words."
        elif not at and q not in "".join(pages):
            bad = "These words are not in the manuscript."
        elif at and f.get("page") not in at:
            f["page"] = at[0]
        if not bad and (h := _section(raw, q)):
            f["section"] = h
    else:
        hits = {w: [i for i, t in enumerate(raw, 1) if re.search(rf"(?<!\w){re.escape(w.casefold())}", re.sub(r"\s+", " ", t.casefold()))] for w in f["looked_for"]}
        hits = {w: v[:8] for w, v in hits.items() if v}
        if hits:
            bad = "The manuscript does contain " + "; ".join(f"'{w}' on page {', '.join(map(str, v))}" for w, v in hits.items()) + ". Read it there, then quote what is wrong with it."
    return f, bad


def add(folder, data) -> dict:
    """Save one reviewer's findings. A challenge that the text does not bear out is refused and counted."""
    data, d = validate(data, "defence"), _load(folder)
    n, who = len(d["rounds"]), data["reviewer"]
    if who not in _set(d):
        raise PhdriError("invalid_input", f"This record has no {who} reviewer.", "Its reviewers: " + ", ".join(_set(d)))
    if any(r["round"] == n and r["reviewer"] == who for r in d["reviews"]):
        raise PhdriError("already_done", f"The {who} reviewer has already reported on round {n}.", "A new version starts a new round: defence revise.")
    raw = _parts(folder, d)
    kept, refused = [], []
    for f in data["findings"]:
        f, bad = proof(f, raw)
        if bad:
            refused.append({"title": f["title"], "why": bad})
            continue
        same = next((x["id"] for x in d["findings"] + kept if f["basis"] == "quote" and x["basis"] == "quote" and x["state"] != "resolved" and _same(f["quote"], x["quote"])), None)
        kept.append({"id": f"D{len(d['findings']) + len(kept) + 1}", "reviewer": who, "round": n, **{k: v for k, v in f.items()}, "same_text_as": same, "state": "open", "answers": [], "verdicts": []})
    read = sorted({p for p in data["pages_read"] if p <= len(raw)})
    d["findings"] += kept
    d["reviews"].append({"reviewer": who, "round": n, "at": now(), "separate_context": bool(data.get("separate_context")), "pages_read": read, "saved": len(kept), "refused": refused})
    _save(folder, d)
    return clean({"reviewer": who, "round": n, "saved": [{"id": f["id"], "severity": f["severity"], "title": f["title"], "page": f.get("page"), "section": f.get("section"), "same_text_as": f["same_text_as"]} for f in kept], "refused": refused,
                  "pages_not_read": [i for i in range(1, len(raw) + 1) if i not in read], "still_to_review": [r for r in _set(d) if not any(x["round"] == n and x["reviewer"] == r for x in d["reviews"])]})


def _get(d, id):
    f = next((f for f in d["findings"] if f["id"] == id), None)
    if not f:
        raise PhdriError("not_found", f"No challenge '{id}'.", "See: defence status")
    return f


def answer(folder, id, how, text, by) -> dict:
    """Record the author's own answer. It also counts for the other challenges to the same words, which are judged one by one."""
    d = _load(folder)
    f = _get(d, id)
    if how not in ANSWERS:
        raise PhdriError("invalid_input", "how must be " + ", ".join(ANSWERS) + ".")
    if len((text or "").split()) < 5:
        raise PhdriError("invalid_input", "The answer is too short to judge.", "Write the reason, the change and its page, or the limit and what it affects.")
    if not (by or "").strip():
        raise PhdriError("invalid_input", "Say whose answer this is.")
    if f["state"] == "resolved":
        raise PhdriError("already_done", f"{id} is already resolved.")
    root = f["same_text_as"] or f["id"]
    group = [f] + [x for x in d["findings"] if x is not f and root in (x["id"], x["same_text_as"]) and x["state"] == "open"]
    for x in group:
        x["answers"].append({"how": how, "text": text, "by": by, "round": len(d["rounds"]), "at": now()})
        x["state"] = "answered"
    _save(folder, d)
    return {"id": id, "state": f["state"], "also_answers": [x["id"] for x in group[1:]], "next": "The reviewer judges the answer: defence judge. A promised change is judged after defence revise."}


def judge(folder, id, outcome, reason, by) -> dict:
    """The reviewer accepts the answer or keeps the challenge open."""
    d = _load(folder)
    f = _get(d, id)
    if outcome not in ("resolved", "stands"):
        raise PhdriError("invalid_input", "outcome must be resolved or stands.")
    if f["state"] != "answered":
        raise PhdriError("no_answer", f"{id} has no answer to judge.", "The author answers first: defence answer.")
    if len((reason or "").split()) < 4 or not (by or "").strip():
        raise PhdriError("invalid_input", "Give the reason and who judges.")
    a = f["answers"][-1]
    if by.strip().casefold() == a["by"].strip().casefold():
        raise PhdriError("same_person", "The one who answered cannot also judge the answer.")
    if outcome == "resolved" and a["how"] == "revise":
        if a["round"] >= len(d["rounds"]):
            raise PhdriError("no_new_version", "The answer promises a change, and no newer version has been read.", "Run: defence revise with the changed manuscript.")
        if f["basis"] == "quote" and _flat(f["quote"]) in "".join(map(_flat, _parts(folder, d))):
            raise PhdriError("not_changed", "The challenged words are still in the manuscript unchanged.", "If the change is elsewhere, answer again with 'defend' and name the page.")
    f["verdicts"].append({"outcome": outcome, "reason": reason, "by": by, "round": len(d["rounds"]), "at": now()})
    f["state"] = "resolved" if outcome == "resolved" else "open"
    _save(folder, d)
    return {"id": id, "state": f["state"]}


def revise(folder, files) -> dict:
    """Read a changed manuscript as a new round and show which challenged passages changed."""
    d = _load(folder)
    if [sha256(check_path(f)) for f in files] == [s["sha256"] for s in d["rounds"][-1]["files"]]:
        raise PhdriError("no_change", "These files are identical to the last round.")
    r, _ = _read(folder, files, len(d["rounds"]) + 1, d.get("kind", "defence"))
    d["rounds"].append(r)
    raw = _parts(folder, d)
    whole, plain = "".join(map(_flat, raw)), re.sub(r"\s+", " ", " ".join(raw).casefold())
    rows = []
    for f in d["findings"]:
        if f["state"] == "resolved" and f["basis"] == "quote":
            continue
        if f["basis"] == "quote":
            now_ = "unchanged" if _flat(f["quote"]) in whole else "changed_or_removed"
        else:
            now_ = "words_now_present" if any(w.casefold() in plain for w in f["looked_for"]) else "still_missing"
            if f["state"] == "resolved" and now_ != "still_missing":
                continue
            if f["state"] == "resolved" and (f["answers"] or [{}])[-1].get("how") != "revise":
                continue
        rows.append({"id": f["id"], "state": f["state"], "severity": f["severity"], "title": f["title"], "text": now_})
    _save(folder, d)
    return clean({"round": r["round"], "pages": r["pages"], "manuscript": str(check_path(Path(folder) / r["manuscript"])), "challenged_text": rows, "leads": r["leads"], "injection_flags": r["injection_flags"],
                  "note": "Changed words are not a solved problem. The reviewer reads the new text and judges."})


def status(folder) -> dict:
    d = _load(folder)
    n, fs = len(d["rounds"]), d["findings"]
    left = [f for f in fs if f["state"] != "resolved"]
    now_ = [r for r in d["reviews"] if r["round"] == n]
    ever = {r["reviewer"] for r in d["reviews"]}
    pages = d["rounds"][-1]["pages"]
    proposed = sum(r["saved"] + len(r["refused"]) for r in d["reviews"])
    return clean({
        "title": d["title"], "kind": d.get("kind", "defence"), "round": n, "pages": pages, "challenges": len(fs), "different_passages": sum(not f["same_text_as"] for f in fs), "by_state": {s: sum(f["state"] == s for f in fs) for s in ("open", "answered", "resolved")},
        "unresolved": {s: [f["id"] for f in left if f["severity"] == s] for s in SEVERITY},
        "by_reviewer": {r: {"reviewed": r in ever, "this_round": any(x["reviewer"] == r for x in now_), "challenges": sum(f["reviewer"] == r for f in fs), "unresolved": sum(f["reviewer"] == r for f in left)} for r in _set(d)},
        "not_reviewed_yet": [r for r in _set(d) if r not in ever], "reviewed_apart": bool(d["reviews"]) and all(r["separate_context"] for r in d["reviews"]),
        "pages_read_by_nobody": [i for i in range(1, pages + 1) if now_ and not any(i in r["pages_read"] for r in now_)],
        "all_refused": sorted({r["reviewer"] for r in now_ if r["refused"] and not r["saved"]}),
        "refused": {"count": proposed - len(fs), "of": proposed}, "last_activity": max([x["at"] for x in d["reviews"] + d["rounds"]] + [a["at"] for f in fs for a in f["answers"] + f["verdicts"]]),
        "items": [{"id": f["id"], "reviewer": f["reviewer"], "severity": f["severity"], "state": f["state"], "title": f["title"], "page": f.get("page"), "section": f.get("section"), "question": f["question"], "to_resolve": f["to_resolve"]} for f in sorted(fs, key=lambda f: (f["state"] == "resolved", SEVERITY.index(f["severity"])))],
        "note": NOTE})


def report(folder, out) -> dict:
    """Write the whole exchange: each challenge, its place in the text, the answers and the verdicts."""
    d, s = _load(folder), status(folder)
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() != ".md":
        raise PhdriError("bad_format", "The defence report is written as .md.", "Give a file name that ends in .md.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    e = lambda t: re.sub(r"\s+", " ", str(t)).replace("|", "\\|").replace("<", "&lt;")
    u = s["unresolved"]
    L = [f"# Defence report: {e(d['title'])}", "", NOTE, "", "## Where it stands", "",
         f"Version read: round {s['round']}, {s['pages']} {'pages' if d['rounds'][-1].get('printed_pages', True) else 'parts of the text (the file has no fixed pages)'}. Challenges: {s['challenges']}, on {s['different_passages']} different points. Resolved: {s['by_state']['resolved']}. Unresolved: {len(u['critical'])} critical, {len(u['major'])} major, {len(u['minor'])} minor.", ""]
    if s["not_reviewed_yet"]:
        L += [f"Not reviewed: {', '.join(s['not_reviewed_yet'])}.", ""]
    if s["all_refused"]:
        L += [f"Every challenge was refused: {', '.join(s['all_refused'])}. This is not a review without problems.", ""]
    late = [r for r, v in s["by_reviewer"].items() if v["reviewed"] and not v["this_round"]]
    if late:
        L += [f"The latest version was not read again in full by: {', '.join(late)}.", ""]
    if s["pages_read_by_nobody"]:
        L += [f"Pages that no reviewer read in this round: {', '.join(map(str, s['pages_read_by_nobody']))}.", ""]
    if d["reviews"]:
        L += ["The reviewers worked apart and did not see each other's reports." if s["reviewed_apart"] else "The reviews were not all made apart from each other, so they are less independent.", ""]
    if s["refused"]["count"]:
        L += [f"{s['refused']['count']} of {s['refused']['of']} proposed challenges were refused because the text did not bear them out.", ""]
    for state, head in (("open", "Open challenges"), ("answered", "Answered, not judged yet"), ("resolved", "Resolved")):
        xs = [f for v in SEVERITY for f in d["findings"] if f["state"] == state and f["severity"] == v]
        if xs:
            L += [f"## {head}", ""]
        for f in xs:
            L += [f"### {f['id']}. {e(f['title'])}", "", f"{f['severity'].capitalize()}, {f['reviewer']}" + (f", {spot(f)}" if spot(f) else "") + (f", same text as {f['same_text_as']}" if f["same_text_as"] else "") + f", round {f['round']}.", "",
                  *([f"> {e(f['quote'])}", ""] if f["basis"] == "quote" else [f"Not found in the text. Words looked for: {', '.join(map(e, f['looked_for']))}.", ""]),
                  f"Why it matters: {e(f['why'])}", "", f"Question to answer: {e(f['question'])}", "", f"What would resolve it: {e(f['to_resolve'])}", ""]
            for x in sorted(f["answers"] + f["verdicts"], key=lambda x: x["at"]):
                L += [f"- {'Answer' if 'how' in x else 'Verdict'} by {e(x['by'])} (round {x['round']}, {(x.get('how') or x['outcome']).replace('_', ' ')}): {e(x.get('text') or x.get('reason'))}"]
            L += [""] if f["answers"] else []
    write_atomic(dst, "\n".join(L))
    return {"file": str(dst), "unresolved": {k: len(v) for k, v in u.items()}, "not_reviewed_yet": s["not_reviewed_yet"]}
