import json

import pytest
import requests

from integrations import funding, http
from phdri import grants
from phdri.common import PhdriError

OPP = {"title": "T", "url": "https://example.org/call", "retrieved": "2026-01-01", "deadline": "2026-03-01"}


class Net:
    def __init__(self):
        self.replies, self.sent = [], []

    def post(self, url, json=None, **kw):
        self.sent.append((url, json))
        body, status = self.replies.pop(0)
        r = requests.Response()
        r.status_code, r._content = status, body.encode() if isinstance(body, str) else __import__("json").dumps(body).encode()
        return r

    def get(self, url, params=None, **kw):
        return self.post(url, params)


@pytest.fixture
def net(monkeypatch):
    monkeypatch.delenv("PHDRI_OFFLINE")
    n = Net()
    monkeypatch.setattr(http, "session", lambda: n)
    monkeypatch.setattr(http, "_last", {})
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    return n


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


# Shape taken from the sample on grants.gov/api/common/search2
HIT = {"id": "219999", "number": "TEST-ABC", "title": "Test &amp; title", "agencyCode": "HHS", "agencyName": "Health & Human Services", "openDate": "10/11/2023", "closeDate": "", "oppStatus": "posted", "docType": "synopsis", "alnist": ["93.223"]}


def test_grants_gov_search_never_invents_a_deadline(net):
    net.replies += [({"errorcode": 0, "msg": "ok", "data": {"hitCount": 2, "oppHits": [HIT, {**HIT, "id": "2", "closeDate": "12/31/2099"}]}}, 200)]
    r = grants.search("rural health")
    a, b = r["opportunities"]
    assert a["deadline"] is None and a["check"]["state"] == "no_deadline_recorded" and a["title"] == "Test & title"
    assert b["deadline"] == "2099-12-31" and b["check"]["state"] == "open" and b["url"].endswith("/2") and len(b["retrieved"]) == 10
    url, sent = net.sent[0]
    assert url == "https://api.grants.gov/v1/api/search2" and sent["keyword"] == "rural health" and sent["oppStatuses"] == "posted|forecasted"


def test_opportunity_details(net):
    net.replies += [({"errorcode": 0, "data": {"id": 289999, "opportunityNumber": "N", "opportunityTitle": "T", "synopsis": {
        "agencyName": "HHS", "synopsisDesc": "<p>Text</p>", "responseDateDesc": "Rolling", "awardCeiling": "10", "applicantTypes": [{"id": "01", "description": "County governments"}]}}}, 200)]
    r = funding.opportunity("289999")
    assert r["deadline"] is None and r["deadline_text"] == "Rolling" and r["applicant_types"] == ["County governments"] and r["summary"] == "Text"
    assert code(funding.opportunity, "ABC-1") == "invalid_input"


def test_past_awards(net):
    net.replies += [({"meta": {"total": 1}, "results": [{"appl_id": 5, "project_num": "R01", "project_title": "Sleep", "fiscal_year": 2024, "award_amount": 100, "organization": {"org_name": "U"}, "agency_ic_admin": {"name": "NHLBI"}}]}, 200),
                    ({"meta": {"count": 1}, "results": [{"id": "https://openalex.org/G1", "display_name": "Rivers", "funder": {"display_name": "NSF"}, "start_year": 2023, "amount": None}]}, 200)]
    r = grants.search("sleep", "nih_reporter")
    assert r["awards"][0]["organisation"] == "U" and r["funders"] == {"NIH, NHLBI": 1} and "not open calls" in r["note"]
    r = grants.search("rivers", "openalex")
    assert r["awards"][0]["amount"] is None and r["funders"] == {"NSF": 1}


def test_failures_are_named(net):
    net.replies += [("<html>", 200), ({"errorcode": 5, "msg": "bad"}, 200)] + [("", 503)] * 3 + [("", 429)] * 3 + [("", 400)]
    got = [code(funding.opportunities, "x") for _ in range(5)]
    assert got == ["service_error"] * 3 + ["rate_limited", "service_error"] and not net.replies


def test_offline():
    assert code(grants.search, "x") == "offline"


def test_us_date():
    assert funding.us_date("02/30/2026") is None and funding.us_date("Rolling") is None and funding.us_date("02/03/2026") == "2026-02-03"


def crit(**k):
    return {"id": k.pop("id", "c"), "text": "t", "quote": "q", "url": "https://e.org", **k}


@pytest.mark.parametrize("rule,who,want", [
    ({"field": "country", "op": "in", "value": ["India", "Nepal"]}, {"country": "india"}, "met"),
    ({"field": "age", "op": "lte", "value": 35}, {"age": 36}, "not_met"),
    ({"field": "age", "op": "lte", "value": 35}, {}, "unknown"),
    ({"field": "phd", "op": "eq", "value": True}, {"phd": False}, "not_met"),
    ({"field": "phd_date", "op": "within_years", "value": 5}, {"phd_date": "2021-03-01"}, "met"),
    ({"field": "phd_date", "op": "within_years", "value": 5}, {"phd_date": "2021-02-28"}, "not_met"),
])
def test_rules(rule, who, want):
    r = grants.eligibility({"opportunity": OPP, "applicant": who, "criteria": [crit(rule=rule)]})
    assert r["criteria"][0]["status"] == want
    assert r["verdict"] == {"met": "meets_recorded_criteria", "not_met": "not_eligible_as_recorded", "unknown": "unclear"}[want]


def test_untraced_or_unsupported_answers_stay_unknown():
    r = grants.eligibility({"opportunity": OPP, "criteria": [{"id": "a", "text": "x", "answer": "met", "evidence": "e"}, crit(id="b", answer="met"), crit(id="d", answer="met", evidence="letter")]})
    assert [c["status"] for c in r["criteria"]] == ["unknown", "unknown", "met"] and r["to_resolve"] == ["a", "b"]


def money(**k):
    return {"opportunity": OPP, "budget": {"currency": "EUR", "years": 2, "items": [
        {"name": "Assistant", "category": "staff", "cost": "1000.10", "quantity": 3, "inflate": True, "justification": "j", "source": "s"}, {"name": "Laser", "category": "equipment", "cost": 500, "years": [1], "justification": "j", "source": "s"}],
        "inflation": "0.03", "indirect": {"rate": 0.25, "exclude_categories": ["equipment"], "source": "s"}}, **k}


def test_budget_by_hand():
    r = grants.budget(money())
    # staff 3000.30 then 3090.309 -> 3090.31; base excludes equipment; 25% = 750.075 -> 750.08 and 772.5775 -> 772.58
    assert r["direct_by_year"] == ["3500.30", "3090.31"] and r["indirect_by_year"] == ["750.08", "772.58"]
    assert r["total"] == "8113.27" and r["within_limits"] is None


def test_budget_limits():
    r = grants.budget(money(limits={"max_total": 8000, "max_indirect_rate": 0.2, "excluded_categories": ["Equipment"], "max_years": 1, "currency": "EUR"}))
    assert len(r["problems"]) == 4 and "113.27" in r["problems"][0] and r["within_limits"] is False
    r = grants.budget(money(limits={"max_total": 1, "currency": "USD"}))
    assert "No exchange rate" in r["problems"][0] and len(r["problems"]) == 1


def test_budget_refuses_bad_input():
    m = money()
    m["budget"]["indirect"]["rate"] = 25
    assert code(grants.budget, m) == "invalid_input"
    m = money()
    m["budget"]["items"][0]["years"] = [3]
    assert code(grants.budget, m) == "invalid_input"


def test_requirements():
    d = {"opportunity": {**OPP, "internal_deadline": "2026-02-15"}, "requirements": [
        {"name": "CV", "status": "ready", "url": "https://e.org"}, {"name": "Letter", "due": "2026-01-10", "url": "https://e.org"}, {"name": "Data plan", "due": "2026-02-20"}]}
    r = grants.requirements(d, "2026-01-20")
    assert r["outstanding"] == ["Letter", "Data plan"] and r["days_to_internal_deadline"] == 26 and r["requirements"][0]["overdue"]
    text = " ".join(r["warnings"])
    assert "after the deadline: Data plan" in text and "19 days old" in text
    assert grants.requirements(d, "2026-03-02")["call"]["state"] == "closed"


def test_proposal_docx(tmp_path):
    import docx

    d = docx.Document()
    d.add_heading("1. Aims", 1)
    d.add_paragraph("one two three four five six")
    d.add_heading("Detail", 2)
    d.add_paragraph("seven eight")
    d.add_heading("Impact", 1)
    d.add_paragraph("[Describe who benefits and how.]")
    d.save(tmp_path / "p.docx")
    g = {"opportunity": OPP, "requirements": [{"name": "Aims", "kind": "section", "max_words": 7}, {"name": "Impact", "kind": "section"}, {"name": "Ethics", "kind": "section"}, {"name": "Case", "kind": "section", "heading": "Detail", "max_pages": 2}]}
    r = grants.check_proposal(tmp_path / "p.docx", g)
    s = {x["section"]: x for x in r["sections"]}
    assert s["Aims"]["words"] == 8 and s["Aims"]["over_limit"] and s["Impact"]["state"] == "incomplete" and s["Ethics"]["state"] == "missing"
    assert not r["complete"] and "2 page" in r["not_checked"][0]


def test_template_is_valid():
    from phdri import ROOT

    d = grants.load(ROOT / "skills/18-grant-intelligence/templates/grant.json")
    assert grants.eligibility(d)["verdict"] == "unclear" and grants.budget(d)["total"]
    json.dumps(grants.requirements(d))
