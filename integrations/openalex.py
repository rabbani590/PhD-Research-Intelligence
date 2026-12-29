"""OpenAlex API: broad scholarly search (CC0 data). A key is optional and raises the daily budget."""
from __future__ import annotations

from phdri.citations import normalise_doi

from . import http

BASE = "https://api.openalex.org"
TYPES = {"article": "article", "review": "article", "book": "book", "book-chapter": "chapter", "dissertation": "thesis", "preprint": "webpage"}


def _headers():
    key = http.env("OPENALEX_API_KEY")
    return {"Authorization": f"Bearer {key}"} if key else {}


def _name(display: str) -> dict:
    """OpenAlex gives display names only. Splitting them is a guess that a reader must check."""
    if "," in display:
        fam, giv = display.split(",", 1)
        return {"family": fam.strip(), "given": giv.strip()}
    parts = display.split()
    n = 1
    while n < len(parts) - 1 and parts[-n - 1].lower() in {"van", "von", "de", "der", "den", "del", "della", "di", "da", "la", "le", "bin", "al", "ten", "ter"}:
        n += 1
    return {"family": " ".join(parts[-n:]), "given": " ".join(parts[:-n])}


def _abstract(inv: dict | None) -> str | None:
    if not inv:
        return None
    return " ".join(w for _, w in sorted((i, w) for w, places in inv.items() for i in places))


def to_paper(w: dict) -> dict:
    loc = w.get("primary_location") or {}
    src, bib = loc.get("source") or {}, w.get("biblio") or {}
    first, last = bib.get("first_page"), bib.get("last_page")
    kind = TYPES.get(w.get("type"), "article")
    if kind == "article" and src.get("type") == "conference":
        kind = "conference"
    return http.paper("openalex", id=w.get("id"), type=kind, title=http.plain(w.get("title") or w.get("display_name")),
                      authors=[_name(a["author"]["display_name"]) for a in w.get("authorships") or [] if (a.get("author") or {}).get("display_name")],
                      year=w.get("publication_year"), container=src.get("display_name"), volume=bib.get("volume"), issue=bib.get("issue"),
                      pages=f"{first}-{last}" if first and last and first != last else first, publisher=src.get("host_organization_name"), doi=normalise_doi(w.get("doi")),
                      url=loc.get("landing_page_url") or w.get("id"), abstract=_abstract(w.get("abstract_inverted_index")), cited_by=w.get("cited_by_count"),
                      open_access_url=(w.get("open_access") or {}).get("oa_url"), retracted=w.get("is_retracted"))


def work(doi: str) -> dict:
    return to_paper(http.get_json(f"{BASE}/works/https://doi.org/{doi}", headers=_headers(), service="OpenAlex"))


def search(query: str, limit: int = 10, from_year: int | None = None) -> list[dict]:
    p = {"search": query, "per_page": min(limit, 100), "filter": f"from_publication_date:{from_year}-01-01" if from_year else None}
    return [to_paper(w) for w in http.get_json(f"{BASE}/works", p, _headers(), service="OpenAlex")["results"] if w.get("title") or w.get("display_name")]
