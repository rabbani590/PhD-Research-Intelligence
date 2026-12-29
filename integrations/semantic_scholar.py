"""Semantic Scholar Graph API. Its licence covers non-commercial research use and asks for attribution."""
from __future__ import annotations

from phdri.citations import normalise_doi

from . import http
from .openalex import _name

BASE = "https://api.semanticscholar.org/graph/v1"
FIELDS = "title,authors,year,venue,journal,externalIds,abstract,citationCount,openAccessPdf,url,publicationTypes"


def _headers():
    key = http.env("SEMANTIC_SCHOLAR_API_KEY")
    return {"x-api-key": key} if key else {}


def to_paper(p: dict) -> dict:
    j, kinds = p.get("journal") or {}, p.get("publicationTypes") or []
    kind = "conference" if "Conference" in kinds else "book" if "Book" in kinds else "chapter" if "BookSection" in kinds else "article"
    return http.paper("semantic_scholar", id=p.get("paperId"), type=kind, title=p.get("title"), authors=[_name(a["name"]) for a in p.get("authors") or [] if a.get("name")],
                      year=p.get("year"), container=j.get("name") or p.get("venue") or None, volume=j.get("volume"), pages=(j.get("pages") or "").strip() or None,
                      doi=normalise_doi((p.get("externalIds") or {}).get("DOI")), url=p.get("url"), abstract=p.get("abstract"), cited_by=p.get("citationCount"),
                      open_access_url=(p.get("openAccessPdf") or {}).get("url") or None)


def work(doi: str) -> dict:
    return to_paper(http.get_json(f"{BASE}/paper/DOI:{doi}", {"fields": FIELDS}, _headers(), service="Semantic Scholar"))


def search(query: str, limit: int = 10, from_year: int | None = None) -> list[dict]:
    p = {"query": query, "limit": min(limit, 100), "fields": FIELDS, "year": f"{from_year}-" if from_year else None}
    return [to_paper(x) for x in http.get_json(f"{BASE}/paper/search", p, _headers(), service="Semantic Scholar").get("data") or [] if x.get("title")]
