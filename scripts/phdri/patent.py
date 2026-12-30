"""Patent information: import of search exports, landscape, families, reading of claims, prior-art search strings and a disclosure draft.

It describes documents. It gives no opinion on novelty, patentability, infringement or freedom to operate.
"""
from __future__ import annotations

import json
import csv
import io
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from .common import PhdriError, check_path, clean, norm_text, read_json, similarity, validate, write_atomic, write_table
from .sources import day, today as _today
from .writer import blank, fill, table, write

NOTE = "This is information about documents, not a legal opinion. It does not show that something is new, patentable or free to use. Ask the technology transfer office or a patent attorney before you decide, publish or sell."
_COLS = {  # heading in an export -> field (Google Patents, Lens, PATENTSCOPE, Espacenet)
    "id": "number", "display key": "number", "publication number": "number", "publication no.": "number", "application id": "number", "title": "title", "assignee": "applicants", "applicants": "applicants", "applicant": "applicants", "applicant(s)": "applicants",
    "inventor/author": "inventors", "inventors": "inventors", "inventor": "inventors", "inventor(s)": "inventors", "priority date": "priority", "earliest priority date": "priority", "earliest priority": "priority", "filing/creation date": "filed", "application date": "filed",
    "publication date": "published", "grant date": "granted", "result link": "url", "url": "url", "abstract": "abstract", "cpc classifications": "classes", "cpc": "classes", "ipc": "classes", "i p c": "classes", "ipcr classifications": "classes", "family number": "family",
    "simple family members": "members", "priority numbers": "priority_numbers", "priorities data": "priority_numbers", "legal status": "status", "jurisdiction": "country", "country": "country", "lens id": "source_id", "cited by patent count": "cited_by",
}
_FORM = re.compile(r"\b(?:inc|incorporated|corp|corporation|co|company|ltd|limited|llc|llp|gmbh|ag|kg|sa|s a|srl|spa|bv|nv|plc|oy|ab|as|kk|k k|pty|pvt|private|the)\b\.?", re.I)


def number(v) -> str:
    """One spelling for publication numbers: US-10123456-B2."""
    s = re.sub(r"[\s/.,-]+", "", str(v or "").upper())
    m = re.fullmatch(r"([A-Z]{2})([A-Z]{0,2}\d{4,})([A-Z]\d?)?", s)
    return "-".join(filter(None, m.groups())) if m else str(v or "").strip()


def _date(v):
    s = str(v or "").strip()
    for rx, o in ((r"(\d{4})-(\d\d?)-(\d\d?)", "123"), (r"(\d\d?)\.(\d\d?)\.(\d{4})", "321"), (r"(\d{4})(\d\d)(\d\d)", "123"), (r"(\d{4})/(\d\d?)/(\d\d?)", "123")):
        if m := re.match(rx + r"(?!\d)", s):
            y, mo, d = (int(m[int(k)]) for k in o)
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y}-{mo:02d}-{d:02d}"
    m = re.match(r"(\d{4})\b", s)
    return m[1] if m else None


def _split(v) -> list[str]:
    return [x.strip() for x in re.split(r"\s*(?:;;|;|\n)\s*", str(v or "")) if x.strip()]


def owner(name: str) -> str:
    return re.sub(r"\s+", " ", _FORM.sub(" ", norm_text(name))).strip() or norm_text(name)


def load(path) -> tuple[list[dict], dict]:
    """Read an export from Google Patents, Lens, PATENTSCOPE or Espacenet (.csv, .tsv, .xlsx) or a list of records (.json)."""
    p, meta = check_path(path), {"file": Path(path).name, "search_url": None, "unread_columns": []}
    if p.suffix.lower() == ".json":
        rows = read_json(p)
        rows = rows.get("patents", rows) if isinstance(rows, dict) else rows
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise PhdriError("invalid_input", "The JSON file must hold a list of patents.")
        recs = [{**r, "applicants": r.get("applicants") if isinstance(r.get("applicants"), list) else _split(r.get("applicants")), "inventors": r.get("inventors") if isinstance(r.get("inventors"), list) else _split(r.get("inventors")), "classes": r.get("classes") if isinstance(r.get("classes"), list) else _split(r.get("classes"))} for r in rows]
    else:
        if p.suffix.lower() == ".xlsx":
            from .common import need

            ws = need("openpyxl").load_workbook(p, read_only=True, data_only=True).active
            grid = [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
        elif p.suffix.lower() in (".csv", ".tsv"):
            from .documents import read_text

            try:
                grid = list(csv.reader(io.StringIO(read_text(p), newline=""), delimiter="\t" if p.suffix.lower() == ".tsv" else ","))
            except csv.Error as exc:
                raise PhdriError("corrupt_file", f"'{p.name}' could not be read as a table: {exc}.", "Download the list again.") from exc
        else:
            raise PhdriError("unsupported_type", f"'{p.suffix}' patent lists cannot be read.", "Export as .csv or .xlsx.")
        for r in grid[:6]:
            if r and r[0].strip().lower().startswith("search url"):
                meta["search_url"] = next((c for c in r[1:] if c.startswith("http")), None)
        top = next((n for n, r in enumerate(grid[:10]) if {"title"} <= {c.strip().lower() for c in r} and sum(c.strip().lower() in _COLS for c in r) >= 3), None)
        if top is None:
            raise PhdriError("invalid_input", "No heading row with a title and patent fields was found.", "Use the CSV download of Google Patents, Lens or Espacenet, or the spreadsheet of PATENTSCOPE.")
        head = [c.strip().lower() for c in grid[top]]
        meta["unread_columns"] = [c for c in head if c and c not in _COLS]
        recs = []
        for r in grid[top + 1:]:
            d = defaultdict(list)
            for h, v in zip(head, r):
                if h in _COLS and v.strip():
                    d[_COLS[h]].append(v.strip())
            if d:
                one = {k: v[0] for k, v in d.items()}
                if one.get("applicants") and meta["search_url"]:
                    one["applicants"] = [x.strip() for x in re.split(r";|, (?=[A-Z])", one["applicants"]) if x.strip()]
                recs.append({**one, **{k: one[k] if isinstance(one.get(k), list) else _split(one.get(k)) for k in ("applicants", "inventors", "priority_numbers", "members")}, "classes": sum(map(_split, d.get("classes", [])), [])})
    out, seen, twice = [], {}, 0
    for r in recs:
        n = number(r.get("number"))
        r = {"number": n, "country": (re.match(r"[A-Z]{2}", n) or [r.get("country")])[0], "title": str(r.get("title") or "").strip(), **{k: r.get(k) or [] for k in ("applicants", "inventors", "classes", "priority_numbers", "members")}, **{k: _date(r.get(k)) for k in ("priority", "filed", "published", "granted")},
             **{k: r.get(k) for k in ("abstract", "url", "family", "status")}}
        if n and n in seen:
            twice += 1
            continue
        seen[n] = r
        out.append(r)
    if not out:
        raise PhdriError("empty_file", "The file holds no patents.")
    return out, {**meta, "records": len(out), "repeated": twice}


def families(recs: list[dict]) -> dict:
    """Group documents of one family: by family number, shared priority numbers or listed members. Similar titles with the same priority date are only suggested."""
    parent = list(range(len(recs)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    keys = {}
    for i, r in enumerate(recs):
        ks = [("f", str(r["family"]))] if r.get("family") else []
        ks += [("p", re.sub(r"[\W_]+", "", x).upper()) for x in r["priority_numbers"]] + [("n", number(x)) for x in [r["number"], *r["members"]] if x]
        for k in ks:
            if k in keys:
                parent[root(i)] = root(keys[k])
            keys.setdefault(k, i)
    groups = defaultdict(list)
    for i in range(len(recs)):
        groups[root(i)].append(i)
    ask = []
    byd = defaultdict(list)
    for i, r in enumerate(recs):
        if r["priority"] and len(r["priority"]) == 10:
            byd[r["priority"]].append(i)
    for same in byd.values():
        for a, b in ((a, b) for n, a in enumerate(same) for b in same[n + 1:]):
            if root(a) != root(b) and similarity(recs[a]["title"], recs[b]["title"]) >= .85:
                ask.append([recs[a]["number"], recs[b]["number"]])
    fam = sorted(([recs[i]["number"] for i in g] for g in groups.values()), key=lambda g: (-len(g), g))
    return {"families": len(fam), "documents": len(recs), "groups": [g for g in fam if len(g) > 1], "possible": ask[:50], "of": {recs[i]["number"]: k for k, g in groups.items() for i in g},
            "basis": "Family number, shared priority number or listed member. 'possible' rests on the same priority date and a similar title: check it in Espacenet."}


def landscape(files: list, out=None, today=None) -> dict:
    """Who filed what, where and when, counted by family so that one invention counts once."""
    recs, src = [], []
    for f in files:
        r, m = load(f)
        recs += r
        src.append(m)
    uniq = {r["number"] or f"row {i}": r for i, r in enumerate(recs)}
    recs = list(uniq.values())
    fam = families(recs)
    lead, joined = {}, defaultdict(list)
    for r in recs:
        joined[fam["of"][r["number"]]].append(r)
    first = lambda rs, k: min((x[k] for x in rs if x[k]), default=None)
    for k, rs in joined.items():
        lead[k] = {"year": (first(rs, "priority") or first(rs, "filed") or "")[:4] or None, "owners": {owner(a): a for x in rs for a in x["applicants"]}, "classes": {re.sub(r"\s+", "", c).upper()[:4] for x in rs for c in x["classes"] if re.match(r"[A-HY]\d\d[A-Z]", re.sub(r"\s+", "", c).upper())}, "countries": {x["country"] for x in rs if x["country"]}}
    names, own, cls, land, yr = {}, Counter(), Counter(), Counter(), Counter()
    for v in lead.values():
        names |= {k: n for k, n in v["owners"].items() if k not in names}
        own.update(v["owners"].keys())
        cls.update(v["classes"])
        land.update(v["countries"])
        if v["year"]:
            yr[int(v["year"])] += 1
    pairs = Counter((o, c) for v in lead.values() for o in v["owners"] for c in v["classes"])
    top_o, top_c = [o for o, _ in own.most_common(8)], [c for c, _ in cls.most_common(8)]
    now_ = _today(today).year
    r = {"sources": src, "documents": len(recs), "families": fam["families"], "possible_families_to_check": fam["possible"], "families_by_first_year": dict(sorted(yr.items())), "incomplete_years": [y for y in sorted(yr) if y >= now_ - 2],
         "applicants": [{"name": names[o], "families": n} for o, n in own.most_common(20)], "classes": [{"cpc_or_ipc": c, "families": n} for c, n in cls.most_common(20)], "countries": dict(land.most_common()),
         "applicant_by_class": [{"applicant": names[o], **{c: pairs[(o, c)] for c in top_c}} for o in top_o], "missing": {k: sum(not x[k] for x in recs) for k in ("applicants", "priority", "classes", "abstract")},
         "note": "Applications are normally published about 18 months after the first filing, so the last two years look smaller than they are. Counts describe this search, not the whole field. An empty cell is a place to search again, not an opportunity by itself. Names were joined only when they differ in legal form. " + NOTE}
    if out:
        r["file"] = str(write_table([{"family": fam["of"][x["number"]], **{k: x[k] for k in ("number", "title", "applicants", "inventors", "priority", "published", "granted", "country", "classes", "status", "url")}} for x in recs], out))
    return clean(r)


# ---- claims

_REF = re.compile(r"\b(?:according to|as claimed in|of|in|as in|as recited in|as defined in|as set forth in|with|by|using|per)\s+(?:any (?:one )?(?:of )?)?(?:the )?(?:preceding |previous )?claims?\s*((?:\d+(?:\s*(?:,|to|-|–|or|and)\s*)?)*)", re.I)


def _cat(t: str) -> str:
    return "method" if re.match(r"(?:an?|the)?\s*(?:[\w-]+ ){0,5}?(?:method|process|use)\b", t, re.I) else "product"


def claims(text: str) -> dict:
    """Split a claim set, find which claims stand alone, and break those into elements."""
    text = re.sub(r"\r\n?", "\n", text or "")
    m = list(re.finditer(r"(?im)^\W*(?:what is claimed is|(?:we|i) claim|the invention claimed is|claims?)\W*$", text))
    body = text[m[-1].end():] if m else text
    parts, want = [], 1
    for hit in re.finditer(r"(?m)^\s*(?:claim\s+)?(\d{1,3})\s*[.)]\s+", body, re.I):
        if int(hit[1]) == want:
            parts.append(hit)
            want += 1
    if not parts:
        raise PhdriError("no_claims", "No numbered claims were found.", "Paste the claims with their numbers, each on a new line.")
    rows = []
    for a, b in zip(parts, [*parts[1:], None]):
        t = re.sub(r"\s+", " ", body[a.end():b.start() if b else None]).strip()
        ref = _REF.search(t[:300])
        nums = [int(x) for x in re.findall(r"\d+", ref[1])] if ref else []
        dep = bool(ref) and (not nums or min(nums) < int(a[1]))
        r = {"claim": int(a[1]), "type": "dependent" if dep else "independent", "refers_to": nums or (["preceding claims"] if dep else []), "words": len(t.split()), "text": t}
        if not dep:
            k = re.search(r"\b(comprising|comprises|consisting essentially of|consisting of|characteri[sz]ed (?:in that|by)|including|wherein)\b\s*:?", t, re.I)
            r |= {"category": _cat(t), "transition": k[1].lower() if k else None, "preamble": t[:k.start()].strip(" ,:") if k else t,
                  "elements": [re.sub(r"^(?:and|\(?[a-z]\)|\(?[ivx]+\))\s+", "", e.strip(" ,.;")) for e in re.split(r";|\n", t[k.end():]) if e.strip(" ,.;")] if k else []}
        elif nums and nums[0] <= len(rows) and _cat(t) != _cat(rows[nums[0] - 1]["text"]):
            r["other_category"] = _cat(t)  # "a method of using the vest of claim 1" is often treated as standing on its own
        rows.append(r)
    return {"claims": len(rows), "independent": [r["claim"] for r in rows if r["type"] == "independent"], "rows": rows, "note": "'Comprising' normally leaves room for more parts; 'consisting of' normally does not. How a claim is read is a legal question. Check whether this is the granted text and whether the patent is in force. " + NOTE}


_STOP = set("a an the of to in on for and or with by at from is are be being been as that which said wherein least one first second plurality having has have configured adapted it its into".split())


def _words(t):
    return {re.sub(r"(?:ing|ed|es|s)$", "", w) for w in norm_text(t).split() if w not in _STOP and len(w) > 2}


def compare(inv: dict, claim_sets: dict[str, str]) -> dict:
    """Put the researcher's features beside each element of the independent claims, by shared words. A person has to read each pair."""
    validate(inv, "invention")
    feats = inv.get("features") or []
    if not feats:
        raise PhdriError("invalid_input", "List the features of the invention first.")
    out = []
    for name, text in claim_sets.items():
        for c in (c for c in claims(text)["rows"] if c["type"] == "independent"):
            rows = []
            for e in c["elements"] or [c["text"]]:
                w = _words(e)
                best = max(((len(w & _words(f["text"])) / max(1, len(w)), f) for f in feats), key=lambda x: x[0])
                rows.append({"element": e, "nearest_feature": best[1]["id"] if best[0] else None, "shared_words": sorted(w & _words(best[1]["text"])), "share": round(best[0], 2), "read_first": best[0] >= .3})
            out.append({"document": name, "claim": c["claim"], "elements": rows, "without_a_near_feature": sum(not r["read_first"] for r in rows)})
    return clean({"comparisons": out, "features_not_near_any_element": [f["id"] for f in feats if not any(r["nearest_feature"] == f["id"] and r["read_first"] for c in out for r in c["elements"])],
                  "note": "This compares words. The same thing can be described in other words, and the same words can mean different things. It says nothing about infringement or novelty. " + NOTE})


# ---- search and disclosure

def search_plan(inv: dict) -> dict:
    """Search strings and links for the public databases. Only the words you give are used, and nothing is sent."""
    validate(inv, "invention")
    con = [c for c in inv.get("concepts") or [] if c]
    if not con:
        raise PhdriError("invalid_input", "Give 'concepts': a list of concepts, each with its synonyms.")
    q = lambda t: f'"{t}"' if " " in t else t
    cpc = [re.sub(r"\s+", "", c).upper() for c in inv.get("cpc") or []]
    bad = [c for c in cpc if not re.fullmatch(r"[A-HY]\d\d[A-Z](?:\d{1,4}/\d{2,6})?", c)]
    if bad:
        raise PhdriError("invalid_input", f"Not a CPC symbol: {bad}", "Write G06N3/08 or G06N. Look classes up at worldwide.espacenet.com/classification.")
    g = " ".join("(" + " OR ".join(map(q, c)) + ")" for c in con) + (" (" + " OR ".join(c + ("/low" if "/" in c else "") for c in cpc) + ")" if cpc else "")
    e = " AND ".join("(" + " OR ".join(f"ctxt={q(t)}" for t in c) + ")" for c in con) + (" AND (" + " OR ".join(f"cpc={c}" + ("/low" if "/" in c else "") for c in cpc) + ")" if cpc else "")
    w = " AND ".join("(" + " OR ".join(f"(EN_TI:({q(t)}) OR EN_AB:({q(t)}))" for t in c) + ")" for c in con) + (" AND (" + " OR ".join(f"CPC:({c})" for c in cpc) + ")" if cpc else "")
    u = " AND ".join("(" + " OR ".join(map(q, c)) + ")" for c in con)
    rows = [{"database": "Google Patents", "query": g, "link": "https://patents.google.com/?q=" + quote(g)}, {"database": "Espacenet", "query": e, "link": "https://worldwide.espacenet.com/patent/search?q=" + quote(e)},
            {"database": "PATENTSCOPE", "query": w, "link": "https://patentscope.wipo.int/search/en/advancedSearch.jsf"}, {"database": "USPTO Patent Public Search", "query": u, "link": "https://ppubs.uspto.gov/pubwebapp/"}]
    warn = [f"Concept {n} has one word. Add synonyms, older terms and other spellings." for n, c in enumerate(con, 1) if len(c) == 1] + ([] if cpc else ["No class is given. Find the CPC class of two good hits and search it too: words differ, classes do not."])
    return {"queries": rows, "warnings": warn, "also_search": ["Papers, theses, standards, product manuals and videos: prior art is not only patents", "Documents cited by, and citing, the nearest hits", "The names of the nearest applicants and inventors"],
            "privacy": "Searches leave traces. Use general words, and never paste an unpublished description into a public search box.", "note": "Record each search with date and hits. Finding nothing does not show that nothing exists. " + NOTE}


def disclosure(inv: dict, out, today=None) -> dict:
    """A draft for the technology transfer office, with every public showing and its date."""
    validate(inv, "invention")
    t, warn, rows = _today(today), [], []
    for d in inv.get("disclosures") or []:
        when = day(d["date"], "date")
        open_ = d.get("confidential") is not True
        rows.append({**d, "when": "past" if when <= t else "planned", "confidential": "yes" if not open_ else "no or not known"})
        if open_ and when <= t:
            warn.append(f"Already shown in public on {when}: {d['what']}. In many countries this can end the chance of a patent. Some allow a grace period with conditions. Contact the office today.")
        elif open_:
            warn.append(f"It will be shown in public on {when}: {d['what']}. Speak to the office before that date.")
    for c in inv.get("contributors") or []:
        if not c.get("contribution"):
            warn.append(f"The contribution of {c['name']} is not described. Inventorship follows contribution to the idea, not seniority or authorship.")
    F = inv.get("features") or []
    L = [f"# Invention disclosure (draft): {inv['title']}", "", "**Confidential.** Draft prepared by the researcher for the technology transfer office. Not a patent application.", "", NOTE, "", "## Problem", "", fill(inv.get("problem"), "problem that is solved"), "", "## Solution", "", fill(inv.get("solution"), "how it works, so that a specialist could repeat it"), "", "## Advantages, with evidence", "", fill(inv.get("advantages"), "what is better, measured how"), "",
         "## Known alternatives", "", fill(inv.get("alternatives"), "nearest known solutions with references"), "", "## Features", "", *(table([{**f, "essential": "yes" if f.get("essential") else "no" if "essential" in f else "", "evidence": f.get("evidence") or blank("evidence")} for f in F], {"id": "Id", "text": "Feature", "essential": "Essential", "evidence": "Evidence", "known_from": "Found in"}) if F else [blank("list of features"), ""]),
         "## From research to use", "", *(table([{"id": f["id"], "use": f.get("use") or blank("use or product"), "readiness": f.get("readiness") or blank("level 1 to 9"), "gap": blank("what is missing for the next level")} for f in F], {"id": "Feature", "use": "Possible use", "readiness": "Readiness level", "gap": "Still to show"}) if F else [blank("uses"), ""]),
         "## Contributors", "", *(table(inv["contributors"], ["name", "contribution", "employer"]) if inv.get("contributors") else [blank("everyone who contributed to the idea"), ""]), "## Dates", "", f"Idea: {fill(inv.get('conceived_on'), 'date and where it is written down')}", "", f"First working version: {fill(inv.get('first_built_on'), 'date, or not built')}", "",
         "## Showings outside the team", "", *(table(rows, {"date": "Date", "what": "What", "confidential": "Under confidentiality", "when": "When"}) if rows else [blank("papers, posters, theses, talks, repositories, visitors, offers for sale; or none"), ""]), "## Funding and material of others", "", fill(inv.get("funding"), "grants and their terms"), "", fill(inv.get("materials_from_others"), "materials, data, code or agreements"), "",
         "## Searches made", "", *(table(inv["search_log"], ["database", "query", "date", "hits"]) if inv.get("search_log") else [blank("databases, words, dates"), ""])]
    w = write(L, out)
    return {**w, "warnings": warn, "features_without_evidence": [f["id"] for f in F if not f.get("evidence")], "note": NOTE}


def for_graph(files: list, out) -> dict:
    """Patents as records for the knowledge graph, so that applicants, inventors and classes sit beside papers and authors."""
    rows = []
    for f in files:
        for r in load(f)[0]:
            if r["number"]:
                rows.append({"kind": "patent", "id": r["number"], "title": r["title"], "year": (r["priority"] or r["filed"] or r["published"] or "")[:4] or None, "authors": r["inventors"], "applicants": r["applicants"], "topics": sorted({c.split("/")[0].strip() for c in r["classes"]}), "url": r["url"]})
    if not rows:
        raise PhdriError("invalid_input", "No patent has a number.")
    p = write_atomic(check_path(out, must_exist=False), json.dumps({"records": clean(rows)}, indent=1, ensure_ascii=False))
    return {"file": str(p), "patents": len(rows), "next": "phd.py graph build PAPERS " + p.name + " --out graph.json", "note": "Inventors and authors with the same name are joined in the graph. Check that they are one person."}
