"""Literature review records: search strings, de-duplication, PRISMA counts, agreement, matrices and gap grading."""
from __future__ import annotations

import itertools
import math
import re
from collections import Counter

from .common import PhdriError, clean, norm_text, similarity, validate, write_table

DATABASES = ("scopus", "wos", "pubmed", "ieee", "generic")


def _term(t: str, db: str) -> str:
    t = re.sub(r'["“”]', "", t).strip()
    quoted = f'"{t}"' if re.search(r"[\s-]", t) else t
    return quoted + "[tiab]" if db == "pubmed" else quoted


def search_strategy(spec: dict) -> dict:
    """Turn concepts and synonyms into one Boolean string per database."""
    concepts = spec.get("concepts") if isinstance(spec, dict) else None
    if not concepts or not all(isinstance(c, dict) and c.get("name") for c in concepts):
        raise PhdriError("invalid_input", "Give 'concepts', each with a name and terms.",
                         'Example: {"concepts": [{"name": "burnout", "terms": ["burnout", "job stress"]}], "databases": ["scopus"]}')
    dbs = [d.lower() for d in spec.get("databases") or ["generic"]]
    bad = [d for d in dbs if d not in DATABASES]
    if bad:
        raise PhdriError("invalid_input", f"Unknown database(s): {bad}", "Use: " + ", ".join(DATABASES))
    year, out, notes = spec.get("from_year"), {}, []
    for db in dbs:
        groups = []
        for c in concepts:
            terms = list(dict.fromkeys(t for t in (c.get("terms") or [c["name"]]) if str(t).strip()))
            groups.append("(" + " OR ".join(_term(str(t), db) for t in terms) + ")")
        q = " AND ".join(groups)
        if db == "scopus":
            q = f"TITLE-ABS-KEY({q})" + (f" AND PUBYEAR > {int(year) - 1}" if year else "")
        elif db == "wos":
            q = f"TS=({q})" + (f" AND PY=({int(year)}-{_this_year()})" if year else "")
        elif db == "pubmed" and year:
            q += f' AND ("{int(year)}"[dp] : "3000"[dp])'
        elif db == "ieee":
            q = " AND ".join("(" + " OR ".join(f'"All Metadata":{t}' for t in g[1:-1].split(" OR ")) + ")" for g in groups)
            if year:
                notes.append("IEEE Xplore: set the year range with the site's filter.")
        elif db == "generic" and year:
            notes.append(f"Generic string: limit to {year} onward with the database's own filter.")
        out[db] = q
    if any(len(c.get("terms") or []) < 2 for c in concepts):
        notes.append("Some concepts have a single term. Add synonyms, spelling variants and older terms.")
    if "pubmed" in out:
        notes.append("PubMed: add MeSH headings for each concept; headings are not generated here.")
    notes.append("Pilot each string, check that it finds papers you already know, and ask a librarian to review it.")
    return {"strings": out, "concepts": len(concepts), "notes": notes,
            "search_log_template": [{"database": d, "query": q, "date": "", "hits": None, "limits": ""} for d, q in out.items()]}


def _this_year() -> int:
    import datetime

    return datetime.date.today().year


def _doi(r: dict) -> str:
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(r.get("doi") or r.get("DOI") or "").strip(), flags=re.I).rstrip(".").lower()


def _same_work(a: dict, b: dict) -> bool:
    """Whether two titles can belong to one work. A wrong or cut-off DOI in an export must not join two studies."""
    x, y = (norm_text(str(r.get("title") or "")) for r in (a, b))
    return not x or not y or x in y or y in x or similarity(x, y) >= .8


def _other_people(a: dict, b: dict) -> bool:
    """Whether both records name authors and no name occurs in both."""
    x, y = ({w for n in (r["authors"] if isinstance(r.get("authors"), list) else [r.get("authors")]) for w in norm_text(str(n or "")).split() if len(w) > 2} for r in (a, b))
    return bool(x and y and not x & y)


def dedupe(records: list[dict]) -> dict:
    """Remove certain duplicates; list possible ones for a person to decide."""
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise PhdriError("invalid_input", "Records must be a list of objects with title, year and doi.")
    unique, removed, possible, by_doi, by_title, seen = [], [], [], {}, {}, set()

    def ask(i, j, why, s=None):
        if (i, j) not in seen:
            seen.add((i, j))
            a, b = records[i], records[j]
            possible.append({"indexes": [i, j], "similarity": similarity(str(a.get("title")), str(b.get("title"))) if s is None else s, "reason": why, "titles": [a.get("title"), b.get("title")], "years": [a.get("year"), b.get("year")]})

    for i, r in enumerate(records):
        doi, title, year = _doi(r), norm_text(str(r.get("title") or "")), str(r.get("year") or "")[:4]
        twin = next((j for j in by_doi.get(doi, []) if _same_work(r, records[j])), None) if doi else None
        reason = "same DOI"
        if twin is None and doi and doi in by_doi:
            ask(by_doi[doi][0], i, "same DOI, different titles")
        if twin is None and len(title) > 15 and year:
            cand = by_title.get((title, year))
            if cand is not None and _other_people(r, records[cand]):
                ask(cand, i, "same title and year, different authors")
            elif cand is not None and not (doi and _doi(records[cand])):
                twin, reason = cand, "same title and year, and at most one has a DOI"
        if twin is not None:
            removed.append({"removed_index": i, "kept_index": twin, "reason": reason, "title": r.get("title")})
            for k, v in r.items():  # keep details that only the duplicate had
                if v and not records[twin].get(k):
                    unique[next(n for n, (j, _) in enumerate(unique) if j == twin)][1][k] = v
            if doi:
                by_doi.setdefault(doi, [twin])
            continue
        unique.append((i, dict(r)))
        if doi:
            by_doi.setdefault(doi, []).append(i)
        if title:
            by_title.setdefault((title, year), i)
    # block on the first and last title words so that large sets stay fast
    blocks: dict = {}
    for i, r in unique:
        words = norm_text(str(r.get("title") or "")).split()
        for key in {tuple(words[:2]), tuple(words[-2:])} - {()}:
            blocks.setdefault(key, []).append((i, r))
    for group in blocks.values():
        for (i, a), (j, b) in itertools.combinations(group[:200], 2):
            if (i, j) in seen:
                continue
            s = similarity(str(a.get("title")), str(b.get("title")))
            if s >= .9:
                ask(i, j, "similar titles", s)
            seen.add((i, j))
    return {"unique": [r for _, r in unique], "input": len(records), "removed_count": len(removed), "removed": removed, "possible_duplicates": possible,
            "note": "Possible duplicates were kept. Preprints, conference papers and journal versions of one study need a person's decision."}


def prisma(counts: dict) -> dict:
    """Check that flow-diagram numbers add up. Nothing is corrected automatically."""
    def total(key):
        v = counts.get(key, 0) or 0
        v = list(v.values()) if isinstance(v, dict) else [v]
        if any(not isinstance(x, int) or isinstance(x, bool) or x < 0 for x in v):
            raise PhdriError("invalid_input", f"'{key}' must be whole numbers of zero or more.")
        return sum(v)

    required = ("identified", "screened", "excluded_screening", "assessed", "excluded_fulltext", "included_studies")
    absent = [k for k in required if k not in counts]
    if absent:
        raise PhdriError("invalid_input", f"Missing count(s): {absent}", "Give every stage; use 0 where nothing was removed.")
    n = {k: total(k) for k in ("identified", "other_sources", "duplicates", "automation_excluded", "screened", "excluded_screening", "sought",
                               "not_retrieved", "assessed", "excluded_fulltext", "included_studies")}
    if "sought" not in counts:
        n["sought"] = n["screened"] - n["excluded_screening"]
    checks = [
        ("records screened", n["identified"] + n["other_sources"] - n["duplicates"] - n["automation_excluded"], n["screened"], "identified + other sources - duplicates - automation"),
        ("reports sought", n["screened"] - n["excluded_screening"], n["sought"], "screened - excluded at screening"),
        ("reports assessed", n["sought"] - n["not_retrieved"], n["assessed"], "sought - not retrieved"),
        ("studies included", n["assessed"] - n["excluded_fulltext"], n["included_studies"], "assessed - excluded at full text"),
    ]
    issues = [{"stage": s, "expected": e, "given": g, "rule": r, "difference": g - e} for s, e, g, r in checks if e != g]
    if n["assessed"] and n["excluded_fulltext"] and not isinstance(counts["excluded_fulltext"], dict):
        issues.append({"stage": "full-text exclusions", "rule": "Give a reason for each full-text exclusion as {reason: count}."})
    return {"consistent": not issues, "counts": n, "excluded_fulltext_reasons": counts["excluded_fulltext"] if isinstance(counts["excluded_fulltext"], dict) else None,
            "issues": issues, "note": "Several reports may describe one study; if so, the final counts can differ and the text should say why."}


def kappa(data: dict) -> dict:
    """Cohen's kappa for two screeners: {"rater_a": [...], "rater_b": [...]} or {"decisions": [{"id","a","b"}]}."""
    if data.get("decisions"):
        try:
            a, b = [d["a"] for d in data["decisions"]], [d["b"] for d in data["decisions"]]
        except (KeyError, TypeError) as exc:
            raise PhdriError("invalid_input", "Each decision needs 'a' and 'b'.") from exc
        ids = [d.get("id", i) for i, d in enumerate(data["decisions"])]
    else:
        a, b = data.get("rater_a") or [], data.get("rater_b") or []
        ids = list(range(len(a)))
    if len(a) != len(b) or len(a) < 2:
        raise PhdriError("invalid_input", "Both screeners must judge the same records, and at least two.")
    a, b, n = [str(x).strip().lower() for x in a], [str(x).strip().lower() for x in b], len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    out = {"n": n, "percent_agreement": round(100 * po, 2), "disagreements": [i for i, x, y in zip(ids, a, b) if x != y]}
    if pe == 1:
        return {**out, "kappa": None, "ci95": None, "note": "Both screeners used one category only, so kappa is undefined."}
    k = (po - pe) / (1 - pe)
    # Fleiss, Cohen and Everitt large-sample standard error
    cats = set(ca) | set(cb)
    cell = Counter(zip(a, b))
    A = sum(cell[(c, c)] / n * (1 - (ca[c] + cb[c]) / n * (1 - k)) ** 2 for c in cats)
    B = (1 - k) ** 2 * sum(cell[(c, d)] / n * (cb[c] / n + ca[d] / n) ** 2 for c in cats for d in cats if c != d)
    C = (k - pe * (1 - k)) ** 2
    se = math.sqrt(max(0, A + B - C) / (n * (1 - pe) ** 2))
    return {**out, "kappa": round(k, 4), "ci95": [round(max(-1, k - 1.96 * se), 4), round(min(1, k + 1.96 * se), 4)],
            "note": "Kappa falls when one category is rare, even with high agreement. Report both figures and resolve each disagreement by discussion."}


def write_matrix(records: list[dict], out) -> dict:
    """Write a literature matrix. Accepts paper records from the analyser or plain rows."""
    if not isinstance(records, list) or not records:
        raise PhdriError("invalid_input", "No records to write.")
    if "designs" in records[0] and "sample_sizes" in records[0]:
        from .papers import matrix_rows

        records = matrix_rows(records)
    return {"file": str(write_table(records, out)), "rows": len(records), "columns": list(dict.fromkeys(k for r in records for k in r))}


def gaps(data: dict) -> dict:
    """Cross-tabulate coded studies and grade how well the search supports any gap."""
    studies, dims = data.get("studies") or [], data.get("dimensions") or []
    log = data.get("search_log") or []
    if log:
        validate({"searches": log}, "search-log")
    if not dims:
        raise PhdriError("invalid_input", "Give 'dimensions': the coded fields to compare, such as population and method.")
    ids = [s.get("id") for s in studies]
    if any(i is None for i in ids) or len(set(map(str, ids))) < len(ids):
        raise PhdriError("invalid_input", "Every study needs a unique 'id'.")
    values = lambda s, d: [str(v).strip() for v in (s.get(d) if isinstance(s.get(d), list) else [s.get(d)]) if v not in (None, "")]
    uncoded = [{"study": s["id"], "missing": [d for d in dims if not values(s, d)]} for s in studies]
    uncoded = [u for u in uncoded if u["missing"]]
    complete = [x for x in log if x.get("query") and x.get("date")]
    dbs = {norm_text(x["database"]) for x in complete}
    if not complete:
        grade, why = "unsupported", "No recorded search with a string and a date."
    elif len(dbs) < 2 or len(studies) < 10:
        grade, why = "weak", f"{len(dbs)} database(s) and {len(studies)} coded study(ies); 'moderate' needs at least 2 and 10."
    else:
        grade, why = "moderate", f"{len(dbs)} databases with recorded strings and dates, and {len(studies)} coded studies. This is the highest grade here: 'strong' needs a search aimed at the gap, with gap analyse."
    expected = data.get("expected") or {}
    levels = {d: list(dict.fromkeys([*map(str, expected.get(d, [])), *(v for s in studies for v in values(s, d))])) for d in dims}
    cells = []
    for a, b in itertools.combinations(dims, 2):
        for x, y in itertools.product(levels[a], levels[b]):
            hit = [s["id"] for s in studies if x in values(s, a) and y in values(s, b)]
            if len(hit) <= 1:
                cells.append({"combination": {a: x, b: y}, "studies": hit, "count": len(hit), "kind": "empty" if not hit else "sparse"})
    never = {d: [v for v in levels[d] if not any(v in values(s, d) for s in studies)] for d in dims}
    cells.sort(key=lambda c: c["count"])
    return clean({
        "grade": grade, "grade_reason": why, "studies": len(studies), "databases": sorted(dbs),
        "counts": {d: dict(Counter(v for s in studies for v in values(s, d)).most_common()) for d in dims},
        "expected_but_absent": {d: v for d, v in never.items() if v}, "candidate_gaps": cells[:50], "candidate_total": len(cells), "incompletely_coded": uncoded,
        "wording": f"Among {len(studies)} studies found in {', '.join(sorted(dbs)) or '[databases]'} on [dates] using the recorded strings, we found [n] that combine [x] and [y].",
        "note": "An empty cell is a question, not a contribution. Ask whether the combination is meaningful, feasible and important, and search for it directly before writing it as a gap."})
