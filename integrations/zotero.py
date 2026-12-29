"""Read items from Zotero. Read-only: nothing here changes a library.

With ZOTERO_API_KEY and ZOTERO_LIBRARY (users/<id> or groups/<id>) the web API is used. Otherwise the local API of a
running Zotero desktop app is tried.
"""
from __future__ import annotations

import re

from phdri.citations import normalise_doi
from phdri.common import PhdriError

from . import http

TYPES = {"journalArticle": "article", "magazineArticle": "article", "book": "book", "bookSection": "chapter", "conferencePaper": "conference", "thesis": "thesis", "webpage": "webpage", "report": "book", "preprint": "webpage"}


def target() -> tuple[str, dict, str]:
    key, lib = http.env("ZOTERO_API_KEY"), http.env("ZOTERO_LIBRARY")
    version = {"Zotero-API-Version": "3"}
    if key or lib:
        if not lib or not re.fullmatch(r"(users|groups)/\d+", lib):
            raise PhdriError("invalid_input", "ZOTERO_LIBRARY must look like users/12345 or groups/12345.", "Find the user ID at zotero.org/settings/keys.")
        return f"https://api.zotero.org/{lib}", {**version, **({"Zotero-API-Key": key} if key else {})}, "Zotero"
    return "http://localhost:23119/api/users/0", version, "Zotero desktop"


def to_paper(item: dict) -> dict:
    d = item.get("data", item)
    people = [{"family": c.get("lastName") or c.get("name") or "", "given": c.get("firstName") or ""} for c in d.get("creators", []) if c.get("creatorType") == "author"]
    return http.paper("zotero", id=d.get("key"), type=TYPES.get(d.get("itemType"), "article"), title=d.get("title") or None, authors=[p for p in people if p["family"]],
                      year=http.year_of(d.get("date")), container=d.get("publicationTitle") or d.get("bookTitle") or d.get("proceedingsTitle") or d.get("websiteTitle") or None,
                      volume=d.get("volume") or None, issue=d.get("issue") or None, pages=d.get("pages") or None, publisher=d.get("publisher") or d.get("university") or None,
                      doi=normalise_doi(d.get("DOI")), url=d.get("url") or None, abstract=d.get("abstractNote") or None)


def search(query: str = "", limit: int = 25, from_year: int | None = None) -> list[dict]:
    base, headers, service = target()
    try:
        items = http.get_json(f"{base}/items/top", {"q": query or None, "limit": min(limit, 100), "itemType": "-attachment"}, headers, service=service, cache=False,
                              retries=3 if service == "Zotero" else 0)
    except PhdriError as exc:
        if service == "Zotero desktop":
            exc.hint = "Open Zotero and allow other applications to communicate with it (Settings, Advanced), or set ZOTERO_API_KEY and ZOTERO_LIBRARY."
        raise
    out = [to_paper(i) for i in items if i.get("data", i).get("itemType") not in ("attachment", "note", "annotation")]
    return [p for p in out if not from_year or (p["year"] or 0) >= from_year]
