"""Resolve any DOI, whichever agency registered it.

Crossref holds only its own DOIs. Datasets, theses and preprints are often registered with DataCite or another agency,
so a miss at Crossref is followed by a check at doi.org before a DOI is reported as missing.
"""
from __future__ import annotations

import json
from urllib.parse import quote

from phdri.common import PhdriError

from . import crossref, http


def agency(doi: str) -> str | None:
    """Name of the registration agency, or None when doi.org says that the DOI does not exist."""
    r = http.get_json(f"https://doi.org/doiRA/{quote(doi, safe='/')}", service="doi.org")
    r = r[0] if isinstance(r, list) and r else {}
    if r.get("RA"):
        return r["RA"]
    status = str(r.get("status", ""))
    if "not exist" in status.lower() or "invalid" in status.lower() or "unknown" in status.lower():
        return None
    raise PhdriError("service_error", "doi.org gave an unclear answer about this DOI.", "Open https://doi.org/ followed by the DOI in a browser.")


def _csl(m: dict, ra: str) -> dict:
    from phdri.citations import from_csl

    r = from_csl(m)
    return http.paper(ra.lower(), **{k: r.get(k) for k in ("type", "title", "authors", "year", "container", "volume", "issue", "pages", "publisher", "doi", "url")}, id=r.get("doi"),
                      abstract=http.plain(m.get("abstract")))


def resolve(doi: str) -> dict:
    """Metadata for a DOI. Raises not_found only when the DOI system itself has no such DOI."""
    try:
        return {**crossref.work(doi), "agency": "Crossref"}
    except PhdriError as exc:
        if exc.code != "not_found":
            first = exc
        else:
            first = None
    ra = agency(doi)
    if ra is None:
        raise PhdriError("not_found", f"The DOI system has no DOI '{doi}'.", "Check it against the publication itself.")
    if ra == "Crossref" and first:
        raise first
    try:
        body = http.get(f"https://doi.org/{quote(doi, safe='/')}", service=f"doi.org ({ra})", accept="application/vnd.citationstyles.csl+json")
        return {**_csl(json.loads(body), ra), "agency": ra}
    except (PhdriError, json.JSONDecodeError) as exc:
        code = getattr(exc, "code", "service_error")
        raise PhdriError("service_error" if code == "not_found" else code, f"The DOI exists ({ra}), but its metadata could not be read.",
                         f"Open https://doi.org/{doi} and compare it by hand.") from exc
