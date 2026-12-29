"""PubMed through NCBI E-utilities."""
from __future__ import annotations

import re

from phdri.citations import normalise_doi
from phdri.common import PhdriError, need

from . import http

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def _params(**kw):
    return {**kw, "db": "pubmed", "tool": "phd-research-intelligence", "email": http.contact_email(), "api_key": http.env("NCBI_API_KEY")}


def _all_text(node) -> str | None:
    return re.sub(r"\s+", " ", "".join(node.itertext())).strip() if node is not None else None


def parse(xml: str) -> list[dict]:
    et = need("defusedxml.ElementTree", "defusedxml")
    try:
        root = et.fromstring(xml)
    except Exception as exc:  # defusedxml raises its own types for forbidden entities as well as ParseError
        raise PhdriError("service_error", "PubMed sent a reply that could not be read.", "Try again later.") from exc
    out = []
    for art in root.iter("PubmedArticle"):
        c = art.find("MedlineCitation")
        a = c.find("Article")
        j = a.find("Journal")
        authors = []
        for x in a.iterfind("AuthorList/Author"):
            fam = x.findtext("LastName") or x.findtext("CollectiveName")
            if fam:
                authors.append({"family": fam, "given": x.findtext("ForeName") or x.findtext("Initials") or ""})
        doi = next((i.text for i in art.iterfind("PubmedData/ArticleIdList/ArticleId") if i.get("IdType") == "doi"), None) or \
            next((i.text for i in a.iterfind("ELocationID") if i.get("EIdType") == "doi"), None)
        parts = [((t.get("Label") + ": ") if t.get("Label") else "") + (_all_text(t) or "") for t in a.iterfind("Abstract/AbstractText")]
        pub = j.find("JournalIssue/PubDate") if j is not None else None
        kinds = {k.text for k in a.iterfind("PublicationTypeList/PublicationType")}
        pmid = c.findtext("PMID")
        out.append(http.paper("pubmed", id=f"PMID:{pmid}", title=(_all_text(a.find("ArticleTitle")) or "").rstrip(".") or None, authors=authors,
                              year=http.year_of((pub.findtext("Year") or pub.findtext("MedlineDate")) if pub is not None else None), container=j.findtext("Title") if j is not None else None,
                              volume=j.findtext("JournalIssue/Volume") if j is not None else None, issue=j.findtext("JournalIssue/Issue") if j is not None else None,
                              pages=a.findtext("Pagination/MedlinePgn"), doi=normalise_doi(doi), url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                              abstract=" ".join(parts) or None, retracted=True if "Retracted Publication" in kinds else None))
    return out


def fetch(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    return parse(http.get(f"{BASE}/efetch.fcgi", _params(id=",".join(pmids), retmode="xml"), service="PubMed", accept="application/xml"))


def search(query: str, limit: int = 10, from_year: int | None = None) -> list[dict]:
    p = _params(term=query, retmax=limit, retmode="json", sort="relevance", **({"mindate": str(from_year), "maxdate": "3000", "datetype": "pdat"} if from_year else {}))
    r = http.get_json(f"{BASE}/esearch.fcgi", p, service="PubMed").get("esearchresult", {})
    if r.get("ERROR"):
        raise PhdriError("service_error", f"PubMed rejected the search: {str(r['ERROR'])[:120]}")
    return fetch(r.get("idlist", []))
