import json

import pytest

from phdri import sysreview as R, viz
from phdri.common import PhdriError

PROTOCOL = {"title": "T", "question": "Does supervision relate to burnout?", "reviewers": ["Ana Diaz", "Ben Okoro"], "extraction_fields": ["n", "measure"],
            "criteria": [{"id": "I1", "kind": "include", "text": "doctoral students"}, {"id": "E1", "kind": "exclude", "text": "no primary data"}]}
RIS = """TY  - JOUR
AU  - Smith, J.
AU  - Lee, K.
TI  - Burnout and supervision in
      doctoral education
PY  - 2019/03//
JO  - J Ex
SP  - 3
EP  - 9
DO  - 10.1234/a
AB  - We surveyed 300 doctoral students.
ER  - 

TY  - JOUR
TI  - Sleep of geese
PY  - 2018
AB  - Geese were observed.
ER  - 
"""
BIB = '@article{x1, title={Burnout and Supervision in Doctoral Education}, author={Smith, J.}, year={2019}, doi={10.1234/A}, abstract={We {surveyed} 300.}}\n@article{x2, title={Coping in graduate school}, author={Roe, A.}, year={2020}, abstract={Interviews with 20 students.}}'


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def rev(tmp_path):
    d = tmp_path / "rev"
    R.init(d, PROTOCOL)
    (tmp_path / "a.ris").write_text(RIS, encoding="utf-8")
    (tmp_path / "b.bib").write_text(BIB, encoding="utf-8")
    R.import_records(d, tmp_path / "a.ris", "Scopus", "TITLE(burnout)", "2026-01-10", "Ana Diaz", hits=2)
    R.import_records(d, tmp_path / "b.bib", "PubMed", "burnout[ti]", "2026-01-11", "Ana Diaz")
    return d


def both(d, rid, a, b, stage="title_abstract"):
    for who, dec in (("Ana Diaz", a), ("Ben Okoro", b)):
        R.screen(d, who, stage, rid, dec, "E1" if dec == "exclude" else None)


def test_formats(tmp_path, rev):
    recs = R.parse_records(tmp_path / "a.ris")[0]
    assert recs[0]["title"] == "Burnout and supervision in doctoral education" and recs[0]["year"] == 2019 and recs[0]["pages"] == "3-9" and len(recs[0]["authors"]) == 2
    assert R.parse_records(tmp_path / "b.bib")[0][0]["abstract"] == "We surveyed 300."
    n = tmp_path / "p.nbib"
    n.write_text("PMID- 123\nTI  - A trial of\n      naps.\nFAU - Roe, Ann\nDP  - 2021 Mar\nAID - S1 [pii]\nAID - 10.1234/z [doi]\nJT  - Sleep\n\nPMID- 124\nTI  - Other\n", encoding="utf-8")
    p = R.parse_records(n)[0]
    assert len(p) == 2 and p[0]["title"] == "A trial of naps" and p[0]["doi"] == "10.1234/z"
    c = tmp_path / "c.csv"
    c.write_text("Title,Authors,Year,DOI\nOn rivers,\"Roe, A.; Lim, B.\",2020,10.1234/r\n", encoding="utf-8")
    assert R.parse_records(c)[0][0]["authors"] == ["Roe, A.", "Lim, B."]
    c.write_text("a,b\n1,2\n", encoding="utf-8")
    assert code(R.parse_records, c) == "invalid_input"


def test_doi_list_offline(tmp_path, rev):
    f = tmp_path / "d.txt"
    f.write_text("10.1234/q\n10.1234/w\n", encoding="utf-8")
    r = R.import_records(rev, f, "Citation search", "backward citations of R0001", "2026-01-12", "Ana Diaz", other_source=True)
    assert r["imported"] == 2 and "review metadata" in r["warnings"][0]
    assert len(R.status(rev)["without_metadata"]) == 2
    assert R.fill_metadata(rev, "Ana Diaz")["still_missing"][0]["status"] == "offline"


def test_doi_list_online(tmp_path, rev, monkeypatch):
    import integrations.search as S

    monkeypatch.setattr(S, "get_metadata", lambda d: {"title": "Found", "authors": [{"family": "Roe", "given": "A"}], "year": 2020, "container": "J", "doi": d})
    f = tmp_path / "d.txt"
    f.write_text("10.1234/q", encoding="utf-8")
    r = R.parse_records(f)[0][0]
    assert r["title"] == "Found" and r["authors"] == ["Roe, A"] and r["journal"] == "J" and r["metadata_status"] == "ok"


def test_whole_review(tmp_path, rev):
    d = R.dedupe(rev, "Ana Diaz")
    assert [x["removed"] for x in d["removed"]] == ["R0003"] and d["remaining"] == 3
    both(rev, "R0001", "include", "unclear")
    both(rev, "R0002", "exclude", "exclude")
    both(rev, "R0004", "include", "exclude")
    assert R.conflicts(rev)["conflicts"][0]["record"] == "R0004"
    assert not R.prisma(rev)["complete"] and code(R.prisma, rev, tmp_path / "x.json") == "review_incomplete"
    R.resolve(rev, "R0004", "title_abstract", "include", "students are doctoral", "Chair Person")
    assert code(R.screen, rev, "Ana Diaz", "fulltext", "R0001", "include") == "invalid_state"
    R.fulltext(rev, "R0001", "retrieved", "Ana Diaz")
    R.fulltext(rev, "R0004", "retrieved", "Ana Diaz")
    both(rev, "R0001", "include", "include", "fulltext")
    both(rev, "R0004", "exclude", "exclude", "fulltext")
    p = R.prisma(rev, tmp_path / "flow.json")
    assert p["complete"] and p["check"]["consistent"] and p["counts"]["identified"] == {"Scopus": 2, "PubMed": 2}
    assert p["counts"]["excluded_fulltext"] == {"E1: no primary data": 1} and p["included_reports"] == 1
    assert viz.render_file(tmp_path / "flow.json", tmp_path / "fig")
    k = R.agreement(rev)["pairs"][0]
    assert k["n"] == 3 and k["percent_agreement"] == 33.33
    e = R.export(rev, tmp_path / "in.ris")
    assert e["records"] == 1 and "10.1234/a" in (tmp_path / "in.ris").read_text(encoding="utf-8")
    assert R.export(rev, tmp_path / "all.csv", "all")["records"] == 4
    assert R.parse_records(tmp_path / "in.ris")[0][0]["pages"] == "3-9"


def test_blinding(rev):
    R.screen(rev, "Ana Diaz", "title_abstract", "R0001", "exclude", "E1", "secret note")
    for view in (R.history(rev), R.status(rev), R.queue(rev, "Ben Okoro"), R.conflicts(rev), R.prisma(rev)):
        assert "secret note" not in json.dumps(view, default=str)
    assert R.history(rev)["events"][-1]["data"]["decision"].startswith("hidden")
    R.screen(rev, "Ben Okoro", "title_abstract", "R0001", "include")
    assert "secret note" in json.dumps(R.conflicts(rev))
    assert code(R.screen, rev, "Ana Diaz", "title_abstract", "R0001", "include") == "invalid_state"


def test_ai_is_never_a_reviewer(rev):
    s = R.suggest(rev, "title_abstract", "R0001", "exclude", "E1", "300 doctoral students", "Claude Opus", "Ana Diaz")
    assert s["counts_as_decision"] is False
    assert code(R.suggest, rev, "title_abstract", "R0001", "exclude", "E1", "400 nurses", "Claude", "Ana Diaz") == "quote_not_found"
    assert R.status(rev)["ai_suggestions"] == 1 and R.prisma(rev)["still_open"]["title_abstract_pending"] == 4
    assert "ai_suggestion_not_a_decision" not in R.queue(rev, "Ana Diaz")["records"][0]
    assert "ai_suggestion_not_a_decision" in R.queue(rev, "Ana Diaz", show_suggestions=True)["records"][0]
    for n in ("Claude", "GPT-4", "AI", "LLM screener"):
        assert code(R.person, n) == "human_required"
    assert R.person("Claude Martin") and R.person("Ai Weiwei")
    assert code(R.agreement, rev) == "too_few_cases"


def test_sheet_is_all_or_nothing(tmp_path, rev):
    f = tmp_path / "s.csv"
    R.queue(rev, "Ana Diaz", out=f)
    rows = f.read_text(encoding="utf-8-sig")
    assert rows.count("\n") >= 5
    f.write_text("id,decision,criterion,note\nR0001,include,,\nR0002,exclude,,\n", encoding="utf-8")
    assert code(R.screen, rev, "Ana Diaz", "title_abstract", sheet=f) == "invalid_sheet"
    assert R.status(rev)["judged_by_reviewer"]["Ana Diaz"]["title_abstract"] == 0
    f.write_text("id,decision,criterion,note\nR0001,include,,\nR0002,exclude,E1,\n", encoding="utf-8")
    assert R.screen(rev, "Ana Diaz", "title_abstract", sheet=f)["recorded"] == 2


def test_amendment_and_history(rev):
    R.screen(rev, "Ana Diaz", "title_abstract", "R0001", "include")
    a = R.amend(rev, "change", {"id": "I1", "text": "doctoral or master's students"}, "too few studies", "Ana Diaz")
    assert a["decisions_already_made"] == 1 and R.status(rev)["deviations"][0]["before"]["text"] == "doctoral students"
    R.amend(rev, "retire", {"id": "E1"}, "not needed", "Ana Diaz")
    assert code(R.screen, rev, "Ana Diaz", "title_abstract", "R0002", "exclude", "E1") == "unknown_criterion"
    f = rev / "review.json"
    f.write_text(f.read_text(encoding="utf-8").replace("too few studies", "other"), encoding="utf-8")
    assert not R.history(rev)["intact"]
    assert code(R.screen, rev, "Ana Diaz", "title_abstract", "R0004", "include") == "history_changed"


def test_manual_duplicates_links_and_extraction(tmp_path, rev):
    R.duplicate(rev, "R0001", "R0003", True, "Ana Diaz")
    for i in ("R0001", "R0004"):
        both(rev, i, "include", "include")
        R.fulltext(rev, i, "retrieved", "Ana Diaz")
        both(rev, i, "include", "include", "fulltext")
    both(rev, "R0002", "exclude", "exclude")
    R.link(rev, "Smith 2019", ["R0001", "R0004"], "Ana Diaz")
    p = R.prisma(rev)
    assert p["included_reports"] == 2 and p["included_studies"] == 1 and "2 reports describe 1" in p["warnings"][0]
    assert code(R.extract, rev, "R0002", "Ana Diaz", {"n": {"value": 1, "page": 1}}) == "invalid_state"
    assert code(R.extract, rev, "R0001", "Ana Diaz", {"n": {"value": 300}}) == "page_required"
    R.extract(rev, "R0001", "Ana Diaz", {"n": {"value": 300, "page": 4}, "measure": {"value": "MBI", "page": 5}})
    R.extract(rev, "R0001", "Ben Okoro", {"n": {"value": "310", "page": 4}, "measure": {"value": "mbi.", "page": 5}})
    c = R.compare_extraction(rev)
    assert c["double_extracted"] == 2 and c["open"] == 1 and c["agreement_pct"] == 50
    assert "UNSETTLED" in json.dumps(R.evidence_table(rev)["rows"][0])
    R.settle(rev, "R0001", "n", "300", "4", "Chair Person", "310 is before exclusions")
    row = R.evidence_table(rev, tmp_path / "t.xlsx")["rows"]
    assert row[0]["n"] == "300" and row[0]["n (page)"] == "4" and row[1]["n"] == "NOT EXTRACTED"


def test_kept_apart_pairs_stay_apart(rev):
    R.duplicate(rev, "R0001", "R0003", False, "Ana Diaz")
    r = R.dedupe(rev, "Ana Diaz")
    assert not r["removed"] and not any(set(x["records"]) == {"R0001", "R0003"} for x in r["possible"])


@pytest.mark.parametrize("name, text", [
    ("wos.txt", "FN Clarivate Analytics Web of Science\nVR 1.0\nPT J\nAU Li, Wei\n   Dou, Zhi\nTI Soil fauna at\n   Lake Taihu\nSO ECOLOGY\nBP 1\nEP 9\nDI 10.1000/x\nPY 2020\nAB Wet soil.\nER\n\nPT J\nAU Roy, M\nTI Second\nPY 2019\nER\n\nEF\n"),
    ("wos.ciw", "PT J\nAU Li, Wei\n   Dou, Zhi\nTI Soil fauna at\n   Lake Taihu\nDI 10.1000/x\nPD DEC\nPY 2020\nER\nPT J\nTI Second\nPY 2019\nER\n"),
    ("endnote.txt", "\nTY  - JOUR\nAU  - Li, Wei\nAU  - Dou, Zhi\nDA  - Jun\nDO  - 10.1000/x\nTI  - Soil fauna at Lake Taihu\nPY  - 2020\nER  - \nTY  - JOUR\nTI  - Second\nDA  - 2019/03/01\nER  - \n"),
    ("pubmed.txt", "PMID- 1\nDP  - 2020 Jan\nTI  - Soil fauna at\n      Lake Taihu\nFAU - Li, Wei\nFAU - Dou, Zhi\nLID - 10.1000/x [doi]\n\nPMID- 2\nTI  - Second\nDP  - 2019\n"),
    ("embase.csv", "Title,Author Names,Source,DOI\nSoil fauna at Lake Taihu,Li W.; Dou Z.,Ecology (2020) 45:1 (1-9),10.1000/x\nSecond,,Ecology (2019) 1,\n"),
])
def test_tagged_text_exports(tmp_path, name, text):
    """Shapes taken from real exports, with invented content."""
    (tmp_path / name).write_text(text, encoding="utf-8")
    r, _ = R.parse_records(tmp_path / name)
    assert [(x["title"], x["year"]) for x in r] == [("Soil fauna at Lake Taihu", 2020), ("Second", 2019)] and r[0]["doi"] == "10.1000/x" and len(r[0]["authors"]) == 2
