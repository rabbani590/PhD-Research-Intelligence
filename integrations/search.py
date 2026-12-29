"""Search several services through one call and return one record shape."""
from __future__ import annotations

import re

from phdri.common import PhdriError, now, norm_text, similarity
from phdri.citations import normalise_doi

from . import crossref, doi as doi_mod, http, openalex, pubmed, semantic_scholar, zotero

SOURCES = {"openalex": openalex, "crossref": crossref, "semantic_scholar": semantic_scholar, "pubmed": pubmed, "zotero": zotero}
FALLBACK = ["openalex", "crossref", "semantic_scholar"]


def dedupe(papers: list[dict]) -> tuple[list[dict], int]:
    """Merge records that share a DOI, or a near-identical title and close year. Missing fields are filled from the duplicate."""
    out: list[dict] = []
    for p in papers:
        for q in out:
            same_doi = p["doi"] and p["doi"] == q["doi"]
            if same_doi or (not (p["doi"] and q["doi"]) and norm_text(p["title"] or "")[:20] == norm_text(q["title"] or "")[:20] and similarity(p["title"], q["title"]) > .95
                            and abs((p["year"] or 0) - (q["year"] or 0)) <= 1):
                for k, v in p.items():
                    if q.get(k) in (None, [], "") and v:
                        q[k] = v
                q.setdefault("also_in", []).append(p["source"])
                break
        else:
            out.append(dict(p))
    return out, len(papers) - len(out)


def search_papers(query: str, source: str | None = None, limit: int = 10, from_year: int | None = None) -> dict:
    """source: a service name, 'all' for the public services together, or None to try them in turn."""
    if not query or not query.strip():
        raise PhdriError("invalid_input", "Give a search query.")
    if len(query) > 500:
        raise PhdriError("invalid_input", "The query is longer than 500 characters.", "Send search terms only, never text from an unpublished document.")
    if not 1 <= limit <= 100:
        raise PhdriError("invalid_input", "limit must be between 1 and 100.")
    if source not in (None, "all", *SOURCES):
        raise PhdriError("invalid_input", f"Unknown source '{source}'.", "Use " + ", ".join([*SOURCES, "all"]) + ".")
    order = [source] if source in SOURCES else (FALLBACK + ["pubmed"] if source == "all" else FALLBACK)
    results, tried = [], []
    for name in order:
        try:
            got = SOURCES[name].search(query, limit=limit, from_year=from_year)
        except PhdriError as exc:
            if len(order) == 1 or exc.code in ("offline", "missing_dependency"):
                raise
            tried.append({"source": name, "status": "failed", **exc.as_dict()})
            continue
        tried.append({"source": name, "status": "ok", "hits_returned": len(got)})
        results += got
        if got and source != "all":
            break
    if all(t["status"] == "failed" for t in tried):
        raise PhdriError(tried[0]["code"], "No search service could be reached: " + "; ".join(f"{t['source']} ({t['code']})" for t in tried), tried[0]["hint"])
    papers, dup = dedupe(results)
    return {"papers": papers[: limit if source != "all" else None], "duplicates_merged": dup, "sources": tried, "content_is_untrusted": True,
            "search_record": {"query": query, "date": now(), "from_year": from_year, "limit_per_source": limit, "sources_answered": [t["source"] for t in tried if t["status"] == "ok"]},
            "note": "A ranked sample, not a systematic search. No hits does not show that no study exists. Read a paper before citing it."
                    + (" Data from Semantic Scholar (https://www.semanticscholar.org/?utm_source=api)." if any(p["source"] == "semantic_scholar" for p in papers) else "")}


def get_metadata(identifier: str) -> dict:
    """Metadata for a DOI (or doi.org link) or a PubMed ID written as PMID:123."""
    ident = (identifier or "").strip()
    m = re.fullmatch(r"(?:pmid:?\s*|https?://pubmed\.ncbi\.nlm\.nih\.gov/)(\d{1,9})/?", ident, re.I)
    if m:
        got = pubmed.fetch([m[1]])
        if not got:
            raise PhdriError("not_found", f"PubMed has no record {m[1]}.")
        return {**got[0], "content_is_untrusted": True}
    d = normalise_doi(ident)
    if not d:
        raise PhdriError("invalid_input", f"'{ident[:80]}' is not a DOI or PubMed ID.", "Use a DOI such as 10.1000/xyz, or PMID:12345. Search by title instead if you have neither.")
    return {**doi_mod.resolve(d), "content_is_untrusted": True}
