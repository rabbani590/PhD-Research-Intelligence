"""Crossref REST API: metadata for DOIs registered with Crossref."""
from __future__ import annotations

from urllib.parse import quote

from phdri.citations import normalise_doi

from . import http

BASE = "https://api.crossref.org"
TYPES = {"journal-article": "article", "proceedings-article": "conference", "book": "book", "monograph": "book", "edited-book": "book", "reference-book": "book",
         "book-chapter": "chapter", "dissertation": "thesis", "posted-content": "webpage"}


def _params(**kw):
    return {**kw, "mailto": http.contact_email()}


def to_paper(m: dict) -> dict:
    date = next((m[k]["date-parts"][0][0] for k in ("published", "issued", "published-print", "published-online") if (m.get(k) or {}).get("date-parts", [[None]])[0][0:1] not in ([], [None])), None)
    title = http.plain((m.get("title") or [None])[0])
    sub = http.plain((m.get("subtitle") or [None])[0]) if m.get("subtitle") else None
    updates = [u for u in (m.get("updated-by") or []) if "retraction" in str(u.get("type", "")).lower() or "withdraw" in str(u.get("type", "")).lower()]
    notices = [{"type": str(u.get("type") or "update"), "doi": normalise_doi(u.get("DOI")), "date": "-".join(f"{n:02d}" for n in ((u.get("updated") or {}).get("date-parts") or [[]])[0] if n)} for u in m.get("updated-by") or []]
    by_title = bool(title and title.upper().startswith(("RETRACTED", "WITHDRAWN")))
    people = [{"family": a.get("family") or a.get("name") or "", "given": a.get("given") or ""} for a in m.get("author") or []]
    return http.paper("crossref", id=m.get("DOI"), type=TYPES.get(m.get("type"), "article"), title=f"{title}: {sub}" if title and sub and sub.lower() not in title.lower() else title,
                      authors=[p for p in people if p["family"]], year=date, container=http.plain((m.get("container-title") or [None])[0]) if m.get("container-title") else None,
                      volume=m.get("volume"), issue=m.get("issue"), pages=m.get("page") or m.get("article-number"), publisher=m.get("publisher"), doi=normalise_doi(m.get("DOI")),
                      url=m.get("URL"), abstract=http.plain(m.get("abstract")), cited_by=m.get("is-referenced-by-count"), retracted=True if updates or by_title else None, notices=notices or None)


def work(doi: str) -> dict:
    return to_paper(http.get_json(f"{BASE}/works/{quote(doi, safe='')}", _params(), service="Crossref")["message"])


def search(query: str, limit: int = 10, from_year: int | None = None) -> list[dict]:
    p = _params(**{"query.bibliographic": query, "rows": limit, "filter": f"from-pub-date:{from_year}" if from_year else None})
    return [to_paper(m) for m in http.get_json(f"{BASE}/works", p, service="Crossref")["message"]["items"] if m.get("title")]


def journal(issn: str) -> dict:
    """Crossref's record for an ISSN. Being registered says nothing about quality."""
    m = http.get_json(f"{BASE}/journals/{quote(issn, safe='')}", _params(), service="Crossref")["message"]
    return {"title": m.get("title"), "publisher": m.get("publisher"), "issn": m.get("ISSN"), "dois": (m.get("counts") or {}).get("total-dois")}
