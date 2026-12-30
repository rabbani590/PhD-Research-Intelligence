"""USPTO Open Data Portal: search of US patent applications. Needs a free key in USPTO_API_KEY."""
from __future__ import annotations

from phdri.common import PhdriError

from . import http

URL = "https://api.uspto.gov/api/v1/patent/applications/search"


def to_patent(w: dict) -> dict:
    m = w.get("applicationMetaData") or {}
    return {"number": m.get("earliestPublicationNumber") or (f"US-{m['patentNumber']}" if m.get("patentNumber") else None), "application": w.get("applicationNumberText"), "country": "US", "title": m.get("inventionTitle"), "applicants": [x for x in [m.get("firstApplicantName")] if x],
            "inventors": [i.get("inventorNameText") for i in m.get("inventorBag") or [] if i.get("inventorNameText")], "filed": m.get("filingDate"), "published": m.get("earliestPublicationDate"), "granted": m.get("grantDate"), "classes": m.get("cpcClassificationBag") or [], "status": m.get("applicationStatusDescriptionText")}


def search(query: str, limit: int = 25) -> dict:
    key = http.env("USPTO_API_KEY")
    if not key:
        raise PhdriError("key_required", "The USPTO service needs a key.", "Get a free key at data.uspto.gov and set USPTO_API_KEY. Without a key, use the links from: patent plan")
    if not (query or "").strip():
        raise PhdriError("invalid_input", "Give search words.")
    d = http.get_json(URL, params={"q": query, "limit": max(1, min(limit, 100))}, headers={"X-API-KEY": key}, service="USPTO")
    return {"source": "USPTO Open Data Portal", "query": query, "total": d.get("count"), "patents": [to_patent(w) for w in d.get("patentFileWrapperDataBag") or []], "note": "US applications only, from their records and not their full text. Titles and names are untrusted content. This is no opinion on novelty or legal status."}
