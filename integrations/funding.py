"""Public funding services. No key is needed, except that OpenAlex may ask for its own.

Open calls:       Grants.gov search2 and fetchOpportunity (https://grants.gov/api/api-guide), United States federal grants only.
Who funded what:  NIH RePORTER v2 (https://api.reporter.nih.gov/) and OpenAlex awards (https://developers.openalex.org/api-reference/awards).
"""
from __future__ import annotations

import datetime as dt
import json
import time

from phdri.common import PhdriError, need, now

from . import http

GRANTS = "https://api.grants.gov/v1/api"
NIH = "https://api.reporter.nih.gov/v2/projects/search"
STATUSES = ("posted", "forecasted", "closed", "archived")


def _post(url: str, payload: dict, service: str, retries: int = 2):
    """POST a JSON search. These services accept searches only as POST; nothing is created or changed by it."""
    if http.offline():
        raise PhdriError("offline", f"{service} was not contacted because PHDRI_OFFLINE is set.", "Unset PHDRI_OFFLINE to allow lookups.")
    requests, problem = need("requests"), None
    host = url.split("/")[2]
    http.INTERVAL.setdefault(host, 1.1)  # NIH asks for at most one request per second
    for attempt in range(retries + 1):
        http._wait_turn(host)
        try:
            r = http.session().post(url, json=payload, headers={"Accept": "application/json"}, timeout=http.TIMEOUT, allow_redirects=False)
        except requests.exceptions.RequestException as exc:
            problem = PhdriError("network_error", f"{service} could not be reached ({type(exc).__name__}).", "Check the connection, or search the funder's site by hand.")
        else:
            if r.status_code == 200:
                if len(r.content) > http.MAX_BYTES:
                    raise PhdriError("service_error", f"{service} sent an unexpectedly large reply.")
                try:
                    return json.loads(r.content.decode("utf-8"))
                except ValueError as exc:
                    raise PhdriError("service_error", f"{service} sent a reply that is not valid JSON.", "Try again later.") from exc
            if r.status_code == 429:
                problem = PhdriError("rate_limited", f"{service} is limiting requests.", "Wait and try again.")
            elif r.status_code >= 500:
                problem = PhdriError("service_error", f"{service} is having trouble (HTTP {r.status_code}).", "Try again later.")
            else:
                raise PhdriError("service_error", f"{service} rejected the request (HTTP {r.status_code}).", "Check the search terms.")
        if attempt < retries:
            time.sleep(2 ** attempt)
    raise problem


def us_date(text) -> str | None:
    """MM/DD/YYYY to YYYY-MM-DD. Anything else is None, never a guess."""
    try:
        return dt.datetime.strptime(str(text).strip()[:10], "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


def _grants(path, payload):
    d = _post(f"{GRANTS}/{path}", payload, "Grants.gov")
    if not isinstance(d, dict) or d.get("errorcode") not in (0, "0") or not isinstance(d.get("data"), dict):
        raise PhdriError("service_error", "Grants.gov reported an error.", str((d or {}).get("msg") if isinstance(d, dict) else "")[:200])
    return d["data"]


def opportunities(query: str, limit: int = 20, statuses=("posted", "forecasted")) -> dict:
    d = _grants("search2", {"keyword": query, "rows": limit, "oppStatuses": "|".join(statuses), "oppNum": "", "eligibilities": "", "agencies": "", "aln": "", "fundingCategories": ""})
    out = []
    for h in d.get("oppHits") or []:
        out.append({"id": str(h.get("id")), "number": h.get("number"), "title": http.plain(h.get("title")), "funder": h.get("agencyName") or h.get("agencyCode"),
                    "status": h.get("oppStatus"), "opens": us_date(h.get("openDate")), "deadline": us_date(h.get("closeDate")), "deadline_text": h.get("closeDate") or None,
                    "url": f"https://www.grants.gov/search-results-detail/{h.get('id')}", "source": "grants_gov", "retrieved": now()[:10]})
    return {"total": d.get("hitCount"), "opportunities": out}


def opportunity(oid) -> dict:
    """Details of one Grants.gov opportunity. The deadline text is passed on as written."""
    if not str(oid).isdigit():
        raise PhdriError("invalid_input", "A Grants.gov opportunity ID is a number.", "Use the 'id' from grant search, not the opportunity number.")
    d = _grants("fetchOpportunity", {"opportunityId": int(oid)})
    s = d.get("synopsis") or {}
    if not d.get("id"):
        raise PhdriError("not_found", f"Grants.gov has no opportunity {oid}.")
    names = lambda k: [x.get("description") for x in s.get(k) or [] if x.get("description")]
    return {"id": str(d["id"]), "number": d.get("opportunityNumber"), "title": http.plain(d.get("opportunityTitle")), "funder": s.get("agencyName") or d.get("owningAgencyCode"),
            "summary": http.plain(s.get("synopsisDesc")), "deadline": us_date(s.get("responseDate")), "deadline_text": s.get("responseDate") or s.get("responseDateDesc") or None,
            "applicant_types": names("applicantTypes"), "eligibility_text": http.plain(s.get("applicantEligibilityDesc")), "award_ceiling": s.get("awardCeiling"), "award_floor": s.get("awardFloor"),
            "cost_sharing": s.get("costSharing"), "currency": "USD", "url": f"https://www.grants.gov/search-results-detail/{d['id']}", "source": "grants_gov", "retrieved": now()[:10], "content_is_untrusted": True}


def nih_projects(query: str, limit: int = 20) -> dict:
    d = _post(NIH, {"criteria": {"advanced_text_search": {"operator": "and", "search_field": "projecttitle,terms,abstracttext", "search_text": query}},
                    "include_fields": ["ProjectTitle", "ProjectNum", "ApplId", "FiscalYear", "AwardAmount", "Organization", "AgencyIcAdmin"], "offset": 0, "limit": limit}, "NIH RePORTER")
    return {"total": (d.get("meta") or {}).get("total"), "awards": [
        {"title": x.get("project_title"), "award_id": x.get("project_num"), "funder": "NIH, " + (x.get("agency_ic_admin") or {}).get("name", "institute not given"), "year": x.get("fiscal_year"),
         "amount": x.get("award_amount"), "currency": "USD", "organisation": (x.get("organization") or {}).get("org_name"),
         "url": f"https://reporter.nih.gov/project-details/{x['appl_id']}" if x.get("appl_id") else None, "source": "nih_reporter", "retrieved": now()[:10]} for x in d.get("results") or []]}


def openalex_awards(query: str, limit: int = 20) -> dict:
    from .openalex import BASE, _headers

    d = http.get_json(f"{BASE}/awards", {"search": query, "per_page": min(limit, 100)}, _headers(), service="OpenAlex")
    return {"total": (d.get("meta") or {}).get("count"), "awards": [
        {"title": http.plain(x.get("display_name")), "award_id": x.get("funder_award_id"), "funder": (x.get("funder") or {}).get("display_name"), "year": x.get("start_year"), "amount": x.get("amount"),
         "currency": x.get("currency"), "organisation": None, "url": x.get("landing_page_url") or x.get("id"), "source": "openalex", "retrieved": now()[:10]} for x in d.get("results") or []]}
