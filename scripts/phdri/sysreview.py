"""Systematic review records: imports, duplicates, screening, full texts, extraction and flow counts.

Everything is stored as an append-only list of events, chained by hash, and every count is derived from it.
Reviewer names are declared, not authenticated. Suggestions from an AI are kept apart and never count as a decision.
"""
from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import re
from collections import Counter
from pathlib import Path

from . import ROOT, litreview
from .citations import normalise_doi, parse_bibtex
from .common import PhdriError, check_path, clean, need, norm_text, now, read_json, sha256, validate, write_atomic, write_table
from .documents import read_text
from .integrity import injection_flags

STAGES = ("title_abstract", "fulltext")
DECISIONS = ("include", "exclude", "unclear")
AI_NOTE = "AI suggestions are not reviewer decisions. They are left out of every count and of the agreement figures."
# "Claude" and "Ai" are also people's names, so they count only alone or beside a product word.
_AI = re.compile(r"^(?:claude|gemini|copilot|llama|assistant|(?-i:AI))$|\bclaude[\s-]*(?:ai|code|opus|sonnet|haiku|fable|\d)|\b(?:chat ?gpt|gpt[-\d.]*|llm|language model|chatbot|(?-i:AI|A\.I\.))(?:\b|$)", re.I)


def person(name, role="reviewer") -> str:
    """A named human being. An assistant cannot sign for one."""
    n = re.sub(r"\s+", " ", str(name or "")).strip()
    if not n:
        raise PhdriError("invalid_input", f"Give the name of the {role}.")
    if _AI.search(n):
        raise PhdriError("human_required", f"'{n}' looks like an AI system. A {role} must be a person.", "Record AI output as a suggestion instead.")
    return n


# ---------- store ----------

def _file(folder) -> Path:
    return check_path(Path(folder) / "review.json", must_exist=False)


def _digest(prev: str, e: dict) -> str:
    body = json.dumps({k: e[k] for k in ("n", "at", "by", "type", "data")}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256((prev + body).encode("utf-8")).hexdigest()


def _read(folder) -> list[dict]:
    p = _file(folder)
    if not p.exists():
        raise PhdriError("no_review", f"No review in '{folder}'.", "Create one with: phd.py review init")
    return validate(read_json(p), "review")["events"]


def _intact(events) -> bool:
    prev = ""
    for i, e in enumerate(events, 1):
        if e["n"] != i or e["hash"] != _digest(prev, e):
            return False
        prev = e["hash"]
    return True


def _write(folder, events, new: list[tuple[str, str, dict]]) -> None:
    if events and not _intact(events):
        raise PhdriError("history_changed", "The review file was edited outside this tool, so its history no longer matches.", "Restore review.json from a backup. Nothing was written.")
    prev = events[-1]["hash"] if events else ""
    for by, kind, data in new:
        e = {"n": len(events) + 1, "at": now(), "by": by, "type": kind, "data": clean(data)}
        e["hash"] = prev = _digest(prev, e)
        events.append(e)
    write_atomic(_file(folder), json.dumps({"schema_version": 1, "events": events}, indent=1, ensure_ascii=False))


class State:
    """The review as it stands after replaying the events."""

    def __init__(self, events):
        self.protocol, self.criteria, self.records, self.imports = {}, {}, {}, []
        self.removed, self.distinct, self.amended = {}, set(), []
        self.decisions, self.resolved, self.suggested, self.fulltext, self.study = {}, {}, {}, {}, {}
        self.extracted, self.settled = {}, {}
        for e in events:
            getattr(self, "_" + e["type"])(e, e["data"])

    def _init(self, e, d):
        self.protocol = d
        self.criteria = {c["id"]: {**c, "active": True} for c in d["criteria"]}

    def _amend(self, e, d):
        self.criteria[d["criterion"]["id"]] = {**d["criterion"], "active": d["action"] != "retire"}
        self.amended.append({"n": e["n"], "at": e["at"], "by": e["by"], **d})

    def _import(self, e, d):
        self.imports.append({"at": e["at"], "by": e["by"], **{k: v for k, v in d.items() if k != "records"}, "records": len(d["records"])})
        for r in d["records"]:
            self.records[r["id"]] = {**r, "database": d["search"]["database"], "other_source": d["other_source"]}

    def _metadata(self, e, d):
        self.records[d["id"]].update(d["fields"])

    def _merge(self, e, d):
        self.removed[d["removed"]] = d["kept"]
        keep, gone = self.records[d["kept"]], self.records[d["removed"]]
        for k, v in gone.items():
            if v and not keep.get(k):
                keep[k] = v

    def _not_duplicate(self, e, d):
        self.distinct.add(frozenset(d["records"]))

    def _screen(self, e, d):
        self.decisions.setdefault((d["record"], d["stage"]), {})[e["by"]] = {**d, "n": e["n"]}

    def _suggest(self, e, d):
        self.suggested.setdefault((d["record"], d["stage"]), []).append({**d, "recorded_by": e["by"]})

    def _resolve(self, e, d):
        self.resolved[(d["record"], d["stage"])] = {**d, "by": e["by"], "at": e["at"]}

    def _fulltext(self, e, d):
        self.fulltext[d["record"]] = {**d, "by": e["by"]}

    def _link(self, e, d):
        self.study.update({r: d["study"] for r in d["records"]})

    def _extract(self, e, d):
        self.extracted.setdefault((d["record"], d["field"]), {})[e["by"]] = d

    def _extract_resolve(self, e, d):
        self.settled[(d["record"], d["field"])] = {**d, "by": e["by"]}

    # ----- derived -----

    @property
    def need(self) -> int:
        return self.protocol["screeners"]

    def active(self) -> list[str]:
        return [i for i in self.records if i not in self.removed]

    def complete(self, rid, stage) -> bool:
        return len(self.decisions.get((rid, stage), {})) >= self.need

    def outcome(self, rid, stage) -> dict:
        """state: pending, conflict, include or exclude; criterion for exclusions."""
        if (rid, stage) in self.resolved:
            r = self.resolved[(rid, stage)]
            return {"state": r["decision"], "criterion": r.get("criterion"), "resolved_by": r["by"]}
        ds = list(self.decisions.get((rid, stage), {}).values())
        if len(ds) < self.need:
            return {"state": "pending", "criterion": None}
        got, why = {d["decision"] for d in ds}, [d.get("criterion") for d in ds]
        if stage == "title_abstract" and "exclude" not in got:
            return {"state": "include", "criterion": None}  # unclear means keep
        if len(got) > 1 or "unclear" in got:
            return {"state": "conflict", "criterion": None, "about": "decision"}
        if stage == "fulltext" and got == {"exclude"} and len(set(why)) > 1:
            return {"state": "conflict", "criterion": None, "about": "reason"}
        return {"state": got.pop(), "criterion": why[0]}

    def included(self) -> list[str]:
        return [i for i in self.active() if self.eligible(i) is None and self.outcome(i, "fulltext")["state"] == "include"]

    def eligible(self, rid) -> str | None:
        """Why a record is not ready for full-text screening, or None."""
        s = self.outcome(rid, "title_abstract")["state"]
        if s != "include":
            return f"Its title and abstract decision is '{s}'."
        st = self.fulltext.get(rid, {}).get("status")
        return None if st == "retrieved" else "Its full text is not recorded as retrieved."


def _open(folder):
    ev = _read(folder)
    try:
        return ev, State(ev)
    except (KeyError, TypeError, AttributeError, IndexError, ValueError) as exc:
        raise PhdriError("record_damaged", "The review file is damaged: an entry is incomplete or refers to something that is not there.", "Restore review.json from a backup. Nothing was changed.") from exc


def _record(s: State, rid: str) -> str:
    if rid not in s.records:
        raise PhdriError("not_found", f"No record '{rid}'.", "Record ids look like R0001. See: phd.py review status")
    if rid in s.removed:
        raise PhdriError("invalid_state", f"'{rid}' was removed as a duplicate of '{s.removed[rid]}'.")
    return rid


def _reviewer(s: State, name) -> str:
    n = person(name)
    m = next((r for r in s.protocol["reviewers"] if r.casefold() == n.casefold()), None)
    if not m:
        raise PhdriError("unknown_reviewer", f"'{n}' is not a reviewer in the protocol.", "Reviewers: " + ", ".join(s.protocol["reviewers"]))
    return m


def _stage(stage):
    if stage not in STAGES:
        raise PhdriError("invalid_input", f"Unknown stage '{stage}'.", "Use title_abstract or fulltext.")
    return stage


def _decision(s: State, decision, criterion, stage):
    if decision not in DECISIONS:
        raise PhdriError("invalid_input", f"Unknown decision '{decision}'.", "Use include, exclude or unclear.")
    if decision != "exclude":
        return None
    if not criterion:
        raise PhdriError("reason_required", "An exclusion needs the criterion that was not met.", "Criteria: " + ", ".join(f"{k} ({c['text']})" for k, c in s.criteria.items() if c["active"]))
    if criterion not in s.criteria or not s.criteria[criterion]["active"]:
        raise PhdriError("unknown_criterion", f"'{criterion}' is not an active criterion.", "Active: " + ", ".join(k for k, c in s.criteria.items() if c["active"]))
    return criterion


# ---------- protocol ----------

def init(folder, protocol: dict) -> dict:
    schema = json.loads((ROOT / "schemas" / "review.schema.json").read_text(encoding="utf-8"))["$defs"]["protocol"]
    bad = sorted(need("jsonschema").Draft202012Validator(schema).iter_errors(protocol), key=lambda e: list(map(str, e.path)))
    if bad:
        raise PhdriError("invalid_input", f"protocol: {bad[0].message} at {'/'.join(map(str, bad[0].path)) or '(top level)'}", "See skills/14-systematic-review/templates/protocol.md.")
    if _file(folder).exists():
        raise PhdriError("review_exists", f"'{folder}' already holds a review.", "Use review status.")
    ids = [c["id"] for c in protocol["criteria"]]
    if len(ids) != len(set(ids)):
        raise PhdriError("invalid_input", "Criterion ids must be unique.")
    names = [person(r) for r in protocol["reviewers"]]
    screeners = protocol.get("screeners", min(2, len(names)))
    if screeners > len(names):
        raise PhdriError("invalid_input", "Two screeners need two named reviewers.")
    p = {**protocol, "reviewers": names, "screeners": screeners}
    _write(folder, [], [(names[0], "init", p)])
    return {"file": str(_file(folder)), "screeners_per_record": screeners, "criteria": ids,
            "warnings": ["One reviewer screens each record. Report this as a limitation; many review standards ask for two."] if screeners == 1 else [],
            "note": "Reviewer names are declared, not authenticated. Keep this file under backup: it is the record of the review."}


def amend(folder, action, criterion: dict, reason, by) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    if action not in ("add", "change", "retire"):
        raise PhdriError("invalid_input", f"Unknown action '{action}'.", "Use add, change or retire.")
    if not str(reason or "").strip():
        raise PhdriError("reason_required", "A change to the protocol needs a reason.")
    cid = criterion.get("id")
    if (action == "add") == (cid in s.criteria):
        raise PhdriError("invalid_input", f"Criterion '{cid}' " + ("already exists." if action == "add" else "does not exist."))
    c = {k: v for k, v in {**s.criteria.get(cid, {}), **criterion}.items() if k in ("id", "kind", "text")}
    if not cid or c.get("kind") not in ("include", "exclude") or not c.get("text"):
        raise PhdriError("invalid_input", "A criterion needs id, kind (include or exclude) and text.")
    before = {k: v for k, v in s.criteria.get(cid, {}).items() if k != "active"} or None
    done = sum(len(v) for v in s.decisions.values())
    _write(folder, ev, [(by, "amend", {"action": action, "criterion": c, "before": before, "reason": reason, "decisions_already_made": done})])
    return {"deviation": {"action": action, "criterion": c, "before": before, "reason": reason, "by": by}, "decisions_already_made": done,
            "note": "Recorded as a deviation from the protocol. Report it" + (", and check whether the decisions already made still stand." if done else ".")}


# ---------- import ----------

_RIS = {"TI": "title", "T1": "title", "CT": "title", "AU": "authors", "A1": "authors", "PY": "year", "Y1": "year", "DA": "year", "JO": "journal", "JF": "journal", "T2": "journal", "JA": "journal",
        "BT": "journal", "VL": "volume", "IS": "issue", "SP": "start", "EP": "end", "DO": "doi", "AB": "abstract", "N2": "abstract", "UR": "url", "KW": "keywords", "TY": "type", "AN": "source_id", "ID": "source_id"}
_NBIB = {"PMID": "pmid", "TI": "title", "AB": "abstract", "FAU": "authors", "DP": "year", "JT": "journal", "VI": "volume", "IP": "issue", "PG": "pages", "LID": "doi", "AID": "doi", "MH": "keywords", "PT": "type"}
_CSV = {"title": "title", "article title": "title", "document title": "title", "authors": "authors", "author": "authors", "author full names": "authors", "author names": "authors", "source": "journal", "year": "year", "publication year": "year", "journal": "journal",
        "source title": "journal", "publication title": "journal", "journal/book": "journal", "container": "journal", "doi": "doi", "abstract": "abstract", "volume": "volume", "issue": "issue", "pages": "pages",
        "url": "url", "link": "url", "pmid": "pmid", "keywords": "keywords", "author keywords": "keywords", "document type": "type", "type": "type", "eid": "source_id"}
_WOS = {"TI": "title", "AU": "authors", "PY": "year", "SO": "journal", "VL": "volume", "IS": "issue", "BP": "start", "EP": "end", "AR": "pages", "DI": "doi", "AB": "abstract", "DE": "keywords", "PM": "pmid", "UT": "source_id", "DT": "type"}
_MANY = ("authors", "keywords")


def _web_of_science(text: str) -> list[dict]:
    """Web of Science 'plain text' and EndNote desktop files: a two-letter tag, and three spaces before each further line."""
    out, cur, last = [], {}, None
    for line in text.splitlines():
        tag, val = line[:2], line[3:].strip()
        if tag == "ER":
            out.append(cur)
            cur, last = {}, None
        elif line[:3].strip():
            last = _WOS.get(tag)
            if last and val:
                cur[last] = [val] if last == "authors" else val
        elif last and val and last in cur:
            cur[last] = [*cur[last], val] if last == "authors" else f"{cur[last]} {val}"
    return out + ([cur] if cur.get("title") else [])


def _tagged(text: str, tags: dict, nbib: bool) -> list[dict]:
    rx = re.compile(r"^([A-Z]{2,4}) *- ?(.*)$" if nbib else r"^([A-Z][A-Z0-9])  ?- ?(.*)$")
    out, cur, last = [], {}, None
    for line in text.splitlines():
        m = rx.match(line)
        if m:
            tag, val = m[1], m[2].strip()
            if (nbib and tag == "PMID") or (not nbib and tag == "TY"):
                if cur:
                    out.append(cur)
                cur = {}
            elif not nbib and tag == "ER":
                if cur:
                    out.append(cur)
                cur, last = {}, None
                continue
            last = tags.get(tag)
            if last == "doi" and nbib:
                val = val.replace("[doi]", "").strip() if "[doi]" in val else ""
            if last and val:
                if last == "year" and not re.search(r"\d{4}", val):
                    last = None  # EndNote writes "DA  - Jun" before "PY  - 2011"
                elif last in _MANY:
                    cur.setdefault(last, []).append(val)
                elif not cur.get(last):
                    cur[last] = val
                else:
                    last = None
        elif line.strip() and last and cur.get(last):
            if last in _MANY:
                cur[last][-1] += " " + line.strip()
            else:
                cur[last] += " " + line.strip()
    return out + ([cur] if cur else [])


def _bib_abstracts(text: str) -> dict:
    """The shared BibTeX reader keeps citation fields only; screening also needs abstracts."""
    out = {}
    for entry in re.split(r"(?m)^\s*(?=@\w+\s*[{(])", text):
        k, m = re.match(r"@\w+\s*[{(]\s*([^,\s]+)", entry), re.search(r"\babstract\s*=\s*([{\"])", entry, re.I)
        if not k or not m:
            continue
        depth, i = 0, m.end()
        while i < len(entry):
            c = entry[i]
            if c == "{":
                depth += 1
            elif depth == 0 and c == ("}" if m[1] == "{" else '"'):
                break
            elif c == "}":
                depth -= 1
            i += 1
        out[k[1]] = re.sub(r"[{}]", "", entry[m.end():i])
    return out


def _normal(r: dict) -> dict:
    txt = lambda v: re.sub(r"\s+", " ", str(v)).strip() if v not in (None, "") else None
    lst = lambda v: [txt(x) for x in (v if isinstance(v, list) else re.split(r"\s*;\s*", str(v or ""))) if txt(x)]
    y = re.search(r"\b(1[5-9]|20)\d{2}\b", str(r.get("year") or ""))
    pages = txt(r.get("pages")) or ("-".join(filter(None, [txt(r.get("start")), txt(r.get("end"))])) or None)
    doi = normalise_doi(r.get("doi")) if r.get("doi") else None
    return {"title": (txt(r.get("title")) or "").rstrip(".") or None, "authors": lst(r.get("authors")), "year": int(y[0]) if y else None, "journal": txt(r.get("journal")), "doi": doi, "pmid": txt(r.get("pmid")),
            "abstract": txt(r.get("abstract")), "volume": txt(r.get("volume")), "issue": txt(r.get("issue")), "pages": pages, "url": txt(r.get("url")), "keywords": lst(r.get("keywords")), "source_id": txt(r.get("source_id")),
            "type": txt(r.get("type"))}


def _lookup(doi) -> tuple[dict, str]:
    from integrations.search import get_metadata

    try:
        m = get_metadata(doi)
    except PhdriError as exc:
        return {"doi": normalise_doi(doi) or doi}, exc.code
    people = [(a if isinstance(a, str) else ", ".join(filter(None, [a.get("family") or a.get("name"), a.get("given")]))) for a in m.get("authors") or []]
    return {**m, "authors": people, "journal": m.get("journal") or m.get("container")}, "ok"


def parse_records(path) -> tuple[list[dict], list[str]]:
    """Read .ris, .nbib, .bib, .csv, .tsv, Web of Science (.txt, .ciw), or a plain list of DOIs (.txt)."""
    p = check_path(path)
    ext, text, notes = p.suffix.lower(), read_text(p), []
    if ext in (".txt", ".ciw"):  # databases also save tagged records as .txt
        head = text.lstrip()[:3000]
        ext = ".ris" if re.search(r"(?m)^TY  ?-", head) else ".nbib" if re.search(r"(?m)^PMID ?-", head) else ".wos" if re.match(r"(?:FN|PT) \S", head) else ext
    if ext == ".wos":
        raw = _web_of_science(text)
    elif ext == ".ris":
        raw = _tagged(text, _RIS, False)
    elif ext == ".nbib":
        raw = _tagged(text, _NBIB, True)
    elif ext == ".bib":
        refs, notes = parse_bibtex(text)
        ab = _bib_abstracts(text)
        raw = [{**r, "journal": r["container"], "source_id": r["id"], "abstract": ab.get(r["id"]), "authors": [", ".join(filter(None, [a.get("family"), a.get("given")])) for a in r["authors"]]} for r in refs]
    elif ext in (".csv", ".tsv"):
        rows = list(csv.DictReader(io.StringIO(text), delimiter="\t" if ext == ".tsv" else ","))
        cols = {c: _CSV[c.strip().lower()] for c in (rows[0] if rows else {}) if c and c.strip().lower() in _CSV}
        if rows and not {"title", "doi"} & set(cols.values()):
            raise PhdriError("invalid_input", "The table has no title or DOI column.", "Columns found: " + ", ".join(map(str, rows[0])))
        raw = [{cols[c]: v for c, v in r.items() if c in cols and v} for r in rows]
        for r in raw:  # Embase: "Clinics in Perinatology (2018) 45:1 (115-127)"
            if not r.get("year") and (m := re.match(r"(.+?) \(((?:19|20)\d\d)\)", r.get("journal") or "")):
                r["journal"], r["year"] = m[1], m[2]
    elif ext == ".txt":
        dois = [x for x in re.split(r"[\s,;]+", text) if x]
        bad = [x for x in dois if not normalise_doi(x)]
        if bad:
            raise PhdriError("invalid_input", f"Not a DOI: {bad[:3]}", "A .txt import is a list of DOIs, one per line. Export other records as RIS, BibTeX or CSV.")
        raw, code = [], "ok"
        for x in dict.fromkeys(dois):
            m, code = ({"doi": normalise_doi(x)}, code) if code in ("offline", "missing_dependency") else _lookup(x)
            raw.append({**m, "metadata_status": code})
    else:
        raise PhdriError("unsupported_type", f"'{ext}' files cannot be imported.", "Use .ris, .nbib, .bib, .csv, .tsv, .ciw, or .txt with tagged records or one DOI per line.")
    out = [{**_normal(r), **({"metadata_status": r["metadata_status"]} if r.get("metadata_status") else {})} for r in raw]
    empty = [i for i, r in enumerate(out, 1) if not r["title"] and not r["doi"]]
    if empty:
        notes.append(f"{len(empty)} entries have neither title nor DOI (positions {empty[:10]}). They were kept so that the counts match the database.")
    if not out:
        raise PhdriError("empty_file", f"No records were found in '{p.name}'.")
    return out, notes


def import_records(folder, file, database, query, date, by, hits=None, limits=None, other_source=False) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    if not str(query or "").strip() or not str(database or "").strip():
        raise PhdriError("invalid_input", "Give the database and the exact search string, or for other sources a description such as 'backward citation search'.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date or "")):
        raise PhdriError("invalid_input", "Give the search date as YYYY-MM-DD.")
    p = check_path(file)
    digest = sha256(p)
    if any(i["sha256"] == digest and i["search"]["database"].casefold() == database.casefold() for i in s.imports):
        raise PhdriError("already_imported", f"'{p.name}' was already imported for {database}.")
    recs, notes = parse_records(p)
    n = len(s.records)
    recs = [{"id": f"R{n + i:04d}", **r} for i, r in enumerate(recs, 1)]
    if hits is not None and hits != len(recs):
        notes.append(f"The database reported {hits} hits but the file holds {len(recs)} records. Find out why before going on: exports are often capped.")
    waiting = [r["id"] for r in recs if r.get("metadata_status", "ok") != "ok"]
    if waiting:
        notes.append(f"{len(waiting)} DOI(s) have no metadata yet ({recs[0].get('metadata_status') if len(waiting) == len(recs) else 'see metadata_status'}). Run: phd.py review metadata")
    flagged = [{"record": r["id"], **f} for r in recs for f in injection_flags(r["abstract"] or "")]
    _write(folder, ev, [(by, "import", {"file": p.name, "sha256": digest, "other_source": bool(other_source), "records": recs, "search": {"database": database, "query": query, "date": date, "hits": hits, "limits": limits or ""}})])
    return {"imported": len(recs), "first_id": recs[0]["id"], "last_id": recs[-1]["id"], "without_abstract": sum(not r["abstract"] for r in recs), "warnings": notes, "injection_flags": flagged, "sha256": digest}


def fill_metadata(folder, by) -> dict:
    """Try again for records that hold only a DOI."""
    ev, s = _open(folder)
    by = _reviewer(s, by)
    new, left = [], []
    for r in s.records.values():
        if r.get("metadata_status", "ok") != "ok":
            m, code = _lookup(r["doi"])
            if code == "ok":
                new.append((by, "metadata", {"id": r["id"], "fields": {k: v for k, v in _normal(m).items() if v} | {"metadata_status": "ok"}}))
            else:
                left.append({"record": r["id"], "doi": r["doi"], "status": code})
    if new:
        _write(folder, ev, new)
    return {"filled": len(new), "still_missing": left}


# ---------- duplicates ----------

def dedupe(folder, by) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    ids = s.active()
    r = litreview.dedupe([s.records[i] for i in ids])
    split = [frozenset((ids[x["removed_index"]], ids[x["kept_index"]])) in s.distinct for x in r["removed"]]
    new = [{"removed": ids[x["removed_index"]], "kept": ids[x["kept_index"]], "reason": x["reason"], "method": "automatic"} for x, skip in zip(r["removed"], split) if not skip]
    gone = {x["removed"] for x in new}
    if new:
        _write(folder, ev, [(by, "merge", x) for x in new])
    maybe = [{"records": pair, "similarity": x["similarity"], "reason": x["reason"], "titles": x["titles"], "years": x["years"]} for x in r["possible_duplicates"]
             if frozenset(pair := [ids[i] for i in x["indexes"]]) not in s.distinct and not gone & set(pair)]
    return {"removed": new, "possible": maybe, "remaining": len(ids) - len(new),
            "note": "Possible duplicates were kept. Decide each with: phd.py review duplicate. Two reports of one study are not duplicates; join them with: phd.py review link"}


def duplicate(folder, a, b, same: bool, by) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    if _record(s, a) == _record(s, b):
        raise PhdriError("invalid_input", "Give two different records.")
    if same:
        if any((b, st) in s.decisions for st in STAGES) and not any((a, st) in s.decisions for st in STAGES):
            a, b = b, a  # keep the one that has been screened
        _write(folder, ev, [(by, "merge", {"removed": b, "kept": a, "reason": "judged the same record", "method": "manual"})])
        return {"kept": a, "removed": b}
    _write(folder, ev, [(by, "not_duplicate", {"records": [a, b]})])
    return {"kept": [a, b], "removed": None}


def link(folder, study, records: list[str], by) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    if not str(study or "").strip() or len(records) < 2:
        raise PhdriError("invalid_input", "Give a study name and at least two records that report it.")
    _write(folder, ev, [(by, "link", {"study": study, "records": [_record(s, r) for r in records]})])
    return {"study": study, "records": records}


# ---------- screening ----------

def _brief(r):
    return {k: r.get(k) for k in ("id", "title", "authors", "year", "journal", "doi", "abstract")}


def queue(folder, reviewer, stage="title_abstract", limit=20, show_suggestions=False, out=None) -> dict:
    """Records this reviewer still has to judge. What the other reviewer decided is not shown."""
    _, s = _open(folder)
    reviewer, _ = _reviewer(s, reviewer), _stage(stage)
    todo = [i for i in s.active() if reviewer not in s.decisions.get((i, stage), {}) and not s.complete(i, stage) and (i, stage) not in s.resolved
            and (stage == "title_abstract" or s.eligible(i) is None)]
    rows = []
    for i in todo[:None if out else limit]:
        r = _brief(s.records[i])
        if show_suggestions and (i, stage) in s.suggested:
            r["ai_suggestion_not_a_decision"] = s.suggested[(i, stage)][-1]
        flags = injection_flags(r["abstract"] or "")
        rows.append({**r, **({"injection_flags": flags} if flags else {})})
    res = {"stage": stage, "reviewer": reviewer, "left": len(todo), "criteria": [c for c in s.criteria.values() if c["active"]], "content_is_untrusted": True}
    if out:
        write_table([{**{k: r[k] for k in ("id", "title", "year", "journal", "doi", "abstract")}, "decision": "", "criterion": "", "note": ""} for r in rows], out, ["id", "title", "year", "journal", "doi", "abstract", "decision", "criterion", "note"])
        return {**res, "file": str(check_path(out)), "rows": len(rows), "note": "Fill in decision and criterion, then: phd.py review screen DIR --sheet FILE"}
    return {**res, "records": rows}


def _screen_one(s, reviewer, stage, rid, decision, criterion, note):
    _record(s, rid)
    crit = _decision(s, decision, criterion, stage)
    if stage == "fulltext" and (why := s.eligible(rid)):
        raise PhdriError("invalid_state", f"'{rid}' is not ready for full-text screening. {why}")
    mine = s.decisions.get((rid, stage), {})
    if (rid, stage) in s.resolved or (s.complete(rid, stage) and s.need > 1):
        raise PhdriError("invalid_state", f"'{rid}' is already decided at this stage, so the first judgements are fixed.", "Settle a disagreement with: phd.py review resolve")
    return reviewer, "screen", {"record": rid, "stage": stage, "decision": decision, "criterion": crit, "note": note or "", "revises": reviewer in mine}


def screen(folder, reviewer, stage, record=None, decision=None, criterion=None, note=None, sheet=None) -> dict:
    """Record one decision, or every filled row of a screening sheet. A sheet with any error changes nothing."""
    ev, s = _open(folder)
    reviewer, _ = _reviewer(s, reviewer), _stage(stage)
    if sheet:
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items() if isinstance(v, str) or v is None} for r in csv.DictReader(io.StringIO(read_text(check_path(sheet))))]
        rows = [r for r in rows if r.get("decision")]
        if not rows:
            raise PhdriError("invalid_input", "The sheet has no filled 'decision' column.")
        new, errors, seen = [], [], set()
        for r in rows:
            try:
                if r.get("id") in seen:
                    raise PhdriError("invalid_input", "listed twice")
                seen.add(r.get("id"))
                new.append(_screen_one(s, reviewer, stage, r.get("id", ""), r["decision"].lower(), r.get("criterion"), r.get("note")))
            except PhdriError as exc:
                errors.append(f"{r.get('id')}: {exc.message}")
        if errors:
            raise PhdriError("invalid_sheet", f"{len(errors)} row(s) have problems, and nothing was recorded: " + " | ".join(errors[:5]))
    else:
        if not record or not decision:
            raise PhdriError("invalid_input", "Give a record and a decision, or a sheet.")
        new = [_screen_one(s, reviewer, stage, record, decision, criterion, note)]
    _write(folder, ev, new)
    s = State(ev)
    opened = [d["record"] for _, _, d in new if s.outcome(d["record"], stage)["state"] == "conflict"]
    return {"recorded": len(new), "reviewer": reviewer, "stage": stage, "new_conflicts": opened, "note": "The other reviewer's judgement stays hidden until both have decided." if s.need > 1 else None}


def suggest(folder, stage, record, decision, criterion=None, quote=None, model=None, by=None) -> dict:
    """Store an AI suggestion. A quoted reason must be in the title or abstract."""
    ev, s = _open(folder)
    _stage(stage)
    _record(s, record)
    by, crit = _reviewer(s, by), _decision(s, decision, criterion, stage)
    if not model:
        raise PhdriError("invalid_input", "Name the system that made the suggestion.", "It has to be reported in the methods section.")
    r = s.records[record]
    if stage == "title_abstract":
        if not quote and decision == "exclude":
            raise PhdriError("quote_required", "A suggested exclusion needs the words it rests on.")
        if quote and norm_text(quote) not in norm_text(f"{r.get('title') or ''} {r.get('abstract') or ''}"):
            raise PhdriError("quote_not_found", "The quoted words are not in the title or abstract.", "Copy them exactly. Never write a quotation from memory.")
    d = {"record": record, "stage": stage, "decision": decision, "criterion": crit, "quote": quote or "", "model": model}
    _write(folder, ev, [(by, "suggest", d)])
    return {"suggestion": d, "counts_as_decision": False, "note": AI_NOTE}


def conflicts(folder, stage=None) -> dict:
    _, s = _open(folder)
    out = []
    for st in [_stage(stage)] if stage else STAGES:
        for i in s.active():
            o = s.outcome(i, st)
            if o["state"] == "conflict":
                out.append({"record": i, "title": s.records[i]["title"], "stage": st, "about": o["about"],
                            "judgements": [{"reviewer": k, **{x: v[x] for x in ("decision", "criterion", "note")}} for k, v in s.decisions[(i, st)].items()]})
    return {"conflicts": out, "count": len(out), "note": "Settle each by discussion or by a third person, and record who decided."}


def resolve(folder, record, stage, decision, reason, by, criterion=None) -> dict:
    ev, s = _open(folder)
    by = person(by, "person who resolves a conflict")
    _record(s, record)
    if s.outcome(record, _stage(stage))["state"] != "conflict":
        raise PhdriError("invalid_state", f"'{record}' has no open conflict at this stage.")
    if decision == "unclear":
        raise PhdriError("invalid_input", "A resolution is include or exclude.")
    crit = _decision(s, decision, criterion, stage)
    if not str(reason or "").strip():
        raise PhdriError("reason_required", "Say why the conflict was settled this way.")
    _write(folder, ev, [(by, "resolve", {"record": record, "stage": stage, "decision": decision, "criterion": crit, "reason": reason})])
    return {"record": record, "stage": stage, "decision": decision, "criterion": crit, "by": by, "note": "The two first judgements are kept and still count in the agreement figure."}


def agreement(folder, stage="title_abstract") -> dict:
    """Cohen's kappa on first judgements, before any discussion."""
    _, s = _open(folder)
    _stage(stage)
    out = []
    for a, b in itertools.combinations(s.protocol["reviewers"], 2):
        both = [(i, d[a]["decision"], d[b]["decision"]) for i in s.active() if a in (d := s.decisions.get((i, stage), {})) and b in d]
        if len(both) >= 2:
            out.append({"reviewers": [a, b], **litreview.kappa({"decisions": [{"id": i, "a": x, "b": y} for i, x, y in both]})})
    if not out:
        raise PhdriError("too_few_cases", "No two reviewers have judged the same records yet.", "One reviewer cannot be compared with an AI suggestion: that is not inter-rater agreement.")
    return {"stage": stage, "pairs": out, "note": AI_NOTE}


def fulltext(folder, record, status, by, file=None, note=None) -> dict:
    ev, s = _open(folder)
    by = _reviewer(s, by)
    _record(s, record)
    if status not in ("retrieved", "not_retrieved"):
        raise PhdriError("invalid_input", f"Unknown status '{status}'.", "Use retrieved or not_retrieved.")
    if s.outcome(record, "title_abstract")["state"] != "include":
        raise PhdriError("invalid_state", f"'{record}' has not passed title and abstract screening.")
    if status == "not_retrieved" and not str(note or "").strip():
        raise PhdriError("reason_required", "Say what was tried, for example 'library request and email to the author'.")
    if status == "not_retrieved" and (record, "fulltext") in s.decisions:
        raise PhdriError("invalid_state", f"'{record}' has already been judged on its full text.")
    d = {"record": record, "status": status, "note": note or ""}
    if file:
        p = check_path(file)
        d |= {"file": p.name, "sha256": sha256(p)}
    _write(folder, ev, [(by, "fulltext", d)])
    return d


# ---------- extraction ----------

def _blank(v):
    return norm_text(str(v)) in ("not reported", "nr", "unclear", "not applicable")


def extract(folder, record, reviewer, rows: dict) -> dict:
    """rows: {field: {"value": …, "page": …, "quote": …}}"""
    ev, s = _open(folder)
    reviewer = _reviewer(s, reviewer)
    if _record(s, record) not in s.included():
        raise PhdriError("invalid_state", f"'{record}' is not an included record.", "Finish full-text screening first.")
    fields = s.protocol.get("extraction_fields")
    if not isinstance(rows, dict) or not rows:
        raise PhdriError("invalid_input", 'Give fields as {"sample size": {"value": 120, "page": 4}}.')
    new = []
    for f, v in rows.items():
        if fields and f not in fields:
            raise PhdriError("unknown_field", f"'{f}' is not an extraction field in the protocol.", "Fields: " + ", ".join(fields))
        if not isinstance(v, dict) or v.get("value") in (None, ""):
            raise PhdriError("invalid_input", f"'{f}' needs a value. Write 'not reported' when the paper does not say.")
        if v.get("page") in (None, "") and not _blank(v["value"]):
            raise PhdriError("page_required", f"'{f}' needs the page, table or section it came from.")
        new.append((reviewer, "extract", {"record": record, "field": f, "value": v["value"], "page": v.get("page"), "quote": v.get("quote") or ""}))
    _write(folder, ev, new)
    return {"record": record, "reviewer": reviewer, "fields": len(new), "missing_fields": [f for f in fields or [] if (record, f) not in State(ev).extracted]}


def _same(a, b):
    try:
        return float(str(a).replace(",", "")) == float(str(b).replace(",", ""))
    except ValueError:
        return norm_text(str(a)) == norm_text(str(b))


def compare_extraction(folder) -> dict:
    _, s = _open(folder)
    double, diff, single = 0, [], 0
    for (rid, f), by in s.extracted.items():
        if len(by) < 2:
            single += 1
            continue
        double += 1
        vals = list(by.values())
        if any(not _same(vals[0]["value"], v["value"]) for v in vals[1:]):
            diff.append({"record": rid, "field": f, "entries": [{"reviewer": k, "value": v["value"], "page": v["page"]} for k, v in by.items()], "settled": s.settled.get((rid, f))})
    return {"double_extracted": double, "single_extracted": single, "agreement_pct": round(100 * (double - len(diff)) / double, 1) if double else None, "differences": diff, "open": sum(not d["settled"] for d in diff),
            "note": "Numbers are compared by value and text without case or punctuation. Check wording differences by eye."}


def settle(folder, record, field, value, page, by, reason) -> dict:
    ev, s = _open(folder)
    by = person(by, "person who settles the value")
    if len(s.extracted.get((record, field), {})) < 2:
        raise PhdriError("invalid_state", f"'{field}' of '{record}' was not extracted twice.")
    if not str(reason or "").strip() or page in (None, ""):
        raise PhdriError("reason_required", "Give the page and the reason for the settled value.")
    d = {"record": record, "field": field, "value": value, "page": page, "reason": reason}
    _write(folder, ev, [(by, "extract_resolve", d)])
    return {**d, "by": by}


def evidence_table(folder, out=None) -> dict:
    """One row per included report, with the page beside each value. Unsettled differences are marked."""
    _, s = _open(folder)
    fields = s.protocol.get("extraction_fields") or list(dict.fromkeys(f for _, f in s.extracted))
    rows = []
    for i in s.included():
        r = s.records[i]
        row = {"id": i, "study": s.study.get(i, i), "title": r["title"], "year": r["year"], "doi": r["doi"]}
        for f in fields:
            by, st = s.extracted.get((i, f), {}), s.settled.get((i, f))
            vals = list(by.values())
            if st:
                v = st
            elif not vals:
                v = {"value": "NOT EXTRACTED", "page": None}
            elif any(not _same(vals[0]["value"], x["value"]) for x in vals[1:]):
                v = {"value": "UNSETTLED: " + " / ".join(str(x["value"]) for x in vals), "page": None}
            else:
                v = vals[0]
            row |= {f: v["value"], f"{f} (page)": v.get("page")}
        rows.append(row)
    if not rows:
        raise PhdriError("no_data", "No record is included yet.")
    return {"rows": rows, "file": str(write_table(rows, out)) if out else None}


# ---------- reporting ----------

def prisma(folder, spec_out=None) -> dict:
    """Flow counts taken from the record. Nothing is typed by hand."""
    _, s = _open(folder)
    act = s.active()
    ta = {i: s.outcome(i, "title_abstract") for i in act}
    kept = [i for i in act if ta[i]["state"] == "include"]
    lost = [i for i in kept if s.fulltext.get(i, {}).get("status") == "not_retrieved"]
    got = [i for i in kept if s.fulltext.get(i, {}).get("status") == "retrieved"]
    ft = {i: s.outcome(i, "fulltext") for i in got}
    inc = [i for i in got if ft[i]["state"] == "include"]
    identified = Counter(r["database"] for r in s.records.values() if not r["other_source"])
    label = lambda c: f"{c}: {s.criteria[c]['text']}"
    counts = {"identified": dict(identified), "other_sources": sum(r["other_source"] for r in s.records.values()), "duplicates": len(s.removed), "automation_excluded": 0,
              "screened": sum(o["state"] in ("include", "exclude") for o in ta.values()), "excluded_screening": sum(o["state"] == "exclude" for o in ta.values()), "sought": len(kept), "not_retrieved": len(lost),
              "assessed": sum(o["state"] in ("include", "exclude") for o in ft.values()), "excluded_fulltext": dict(Counter(label(o["criterion"]) for o in ft.values() if o["state"] == "exclude")), "included_studies": len(inc)}
    open_ = {"title_abstract_pending": sum(o["state"] == "pending" for o in ta.values()), "title_abstract_conflicts": sum(o["state"] == "conflict" for o in ta.values()),
             "fulltext_status_missing": len(kept) - len(lost) - len(got), "fulltext_pending": sum(o["state"] == "pending" for o in ft.values()), "fulltext_conflicts": sum(o["state"] == "conflict" for o in ft.values())}
    done = bool(act) and not any(open_.values())
    studies = len({s.study.get(i, i) for i in inc})
    res = {"complete": done, "counts": counts, "still_open": {k: v for k, v in open_.items() if v}, "included_reports": len(inc), "included_studies": studies, "check": litreview.prisma(counts) if done else None, "warnings": []}
    if studies != len(inc):
        res["warnings"].append(f"{len(inc)} reports describe {studies} studies. The last box of the figure counts reports; state both numbers in the caption.")
    if s.need == 1:
        res["warnings"].append("One reviewer screened. Report this as a limitation.")
    if spec_out:
        if not done:
            raise PhdriError("review_incomplete", "The flow diagram is drawn when screening is finished. Still open: " + ", ".join(f"{k} {v}" for k, v in open_.items() if v) + ".")
        res["figure_spec"] = str(write_atomic(spec_out, json.dumps({"kind": "prisma", "name": "prisma_flow", "counts": counts}, indent=2, ensure_ascii=False)))
        res["next"] = "phd.py viz render FILE --out DIR"
    return res


def status(folder) -> dict:
    ev, s = _open(folder)
    f = prisma(folder)
    n_by = {r: {st: sum(r in s.decisions.get((i, st), {}) for i in s.active()) for st in STAGES} for r in s.protocol["reviewers"]}
    return {"title": s.protocol.get("title"), "question": s.protocol["question"], "criteria": list(s.criteria.values()), "screeners_per_record": s.need, "searches": s.imports, "records": len(s.records), "after_duplicates": len(s.active()),
            "judged_by_reviewer": n_by, "still_open": f["still_open"], "included_reports": f["included_reports"], "included_studies": f["included_studies"], "deviations": s.amended, "ai_suggestions": sum(map(len, s.suggested.values())),
            "without_metadata": [i for i in s.active() if s.records[i].get("metadata_status", "ok") != "ok"], "events": len(ev), "history_intact": _intact(ev)}


def history(folder, record=None) -> dict:
    """The full log. A judgement on a record that the second reviewer has not judged yet is masked."""
    ev, s = _open(folder)
    out = []
    for e in ev:
        d = e["data"]
        if e["type"] == "import":
            touched = {r["id"] for r in d["records"]}
            d = {**d, "records": len(d["records"])}
        else:
            touched = {d.get("record"), d.get("kept"), d.get("removed"), d.get("id"), *(d.get("records") or [])}
        if record and record not in touched:
            continue
        if e["type"] == "screen" and s.need > 1 and not s.complete(d["record"], d["stage"]) and (d["record"], d["stage"]) not in s.resolved:
            d = {"record": d["record"], "stage": d["stage"], "decision": "hidden until both reviewers have decided"}
        out.append({"n": e["n"], "at": e["at"], "by": e["by"], "type": e["type"], "data": d})
    return {"events": out, "intact": _intact(ev), "note": "The hash chain shows whether the file was edited outside this tool. It does not prove who made an entry, and the file itself is readable by anyone with access."}


def _ris(r, extra) -> str:
    sp, _, ep = (r.get("pages") or "").replace("–", "-").partition("-")
    pairs = [("TY", "JOUR"), ("ID", r["id"]), ("TI", r["title"]), *(("AU", a) for a in r["authors"]), ("PY", r["year"]), ("JO", r["journal"]), ("VL", r["volume"]), ("IS", r["issue"]), ("SP", sp), ("EP", ep), ("DO", r["doi"]),
             ("UR", r["url"]), *(("KW", k) for k in r["keywords"]), ("AB", r["abstract"]), ("N1", extra)]
    return "\r\n".join(f"{t}  - {v}" for t, v in pairs if v not in (None, "")) + "\r\nER  - \r\n"


def export(folder, out, which="included") -> dict:
    _, s = _open(folder)
    if which not in ("all", "unique", "included", "excluded", "sought"):
        raise PhdriError("invalid_input", f"Unknown set '{which}'.", "Use all, unique, sought, included or excluded.")
    p = check_path(out, must_exist=False)
    if p.exists():
        raise PhdriError("would_overwrite", f"'{p.name}' already exists.", "Choose a new file name.")
    rows = []
    for i, r in s.records.items():
        dup = s.removed.get(i)
        ta, ft = (None, None) if dup else (s.outcome(i, "title_abstract"), s.outcome(i, "fulltext"))
        state = "duplicate" if dup else "excluded" if "exclude" in (ta["state"], ft["state"]) else "included" if ta["state"] == ft["state"] == "include" else "sought" if ta["state"] == "include" else ta["state"]
        if which == "all" or (which == "unique" and not dup) or which == state or (which == "sought" and not dup and ta["state"] == "include"):
            reason = None if state != "excluded" else (ta["criterion"] if ta["state"] == "exclude" else ft["criterion"])
            rows.append((r, {"status": state, "stage_excluded": None if state != "excluded" else "title_abstract" if ta["state"] == "exclude" else "fulltext", "criterion": reason, "duplicate_of": dup, "study": s.study.get(i)}))
    if not rows:
        raise PhdriError("no_data", f"No records in the set '{which}'.")
    if p.suffix.lower() == ".ris":
        write_atomic(p, "\r\n".join(_ris(r, f"status: {x['status']}" + (f"; criterion: {x['criterion']}" if x["criterion"] else "")) for r, x in rows))
    else:
        write_table([{**{k: r.get(k) for k in ("id", "title", "authors", "year", "journal", "volume", "issue", "pages", "doi", "pmid", "url", "database", "abstract")}, **x} for r, x in rows], p)
    return {"file": str(p), "records": len(rows), "set": which}
