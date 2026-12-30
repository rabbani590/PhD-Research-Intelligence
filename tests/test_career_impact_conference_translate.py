"""Skills 31 to 34: career, impact, conferences and translation."""
import json

import docx
import pytest

from phdri import career, conference, impact, sources, translate
from phdri.common import PhdriError

REC = {"person": {"family": "Rao", "given": "Anika", "orcid": "0000-0002-1825-0097"}, "education": [{"id": "E1", "title": "MSc Soil Science", "start": "2018", "end": "2020", "evidence": "c"}],
       "publications": [{"title": "Sensors for soil water", "status": "published", "year": 2024, "type": "article", "container": "Soil X", "volume": "3", "pages": "1-9", "authors": [{"family": "Rao", "given": "Anika"}], "doi": "10.1000/abc"},
                        {"title": "Cheap probes", "status": "under review", "authors": [{"family": "Rao", "given": "Anika"}]}, {"title": "A plan", "status": "in preparation", "authors": [{"family": "Rao", "given": "Anika"}]}],
       "funding": [{"title": "Big grant", "role": "co-applicant", "date": "2024", "status": "rejected", "evidence": "m"}], "referees": [{"name": "Prof. One", "agreed_on": "2026-01-01"}, {"name": "Prof. Two"}]}


def test_cv_keeps_status_apart_and_invents_nothing(tmp_path):
    r = career.cv(REC, tmp_path / "cv.md", "faculty")
    t = (tmp_path / "cv.md").read_text()
    assert t.index("## Publications") < t.index("Sensors for soil water") < t.index("## Submitted, under review") < t.index("Cheap probes")
    assert t.index("## Applications not funded or not decided") < t.index("Big grant") and "A plan" not in t and "Prof. Two" not in t and "Prof. One" in t
    assert any("in preparation" in x for x in r["left_out"])
    assert "## Teaching" not in t


def test_narrative_cv_leaves_the_text_to_the_person(tmp_path):
    r = career.cv(REC, tmp_path / "cv.docx", "fellowship", narrative=True)
    assert sum("your answer" in g for g in r["to_complete"]) >= 1 and (tmp_path / "cv.docx").stat().st_size > 5000


def test_online_check_reports_a_doi_of_another_work(monkeypatch):
    from phdri import citations

    monkeypatch.setattr(citations, "verify_doi", lambda *a: {"status": "mismatch", "reason": "The DOI belongs to another record."})
    r = career.check(REC, online=True, today="2026-01-15")
    assert not r["ready"] and "another record" in r["problems"][0]["problem"]


def test_gap_in_time_is_shown_without_judgement():
    r = career.check({**REC, "positions": [{"title": "Assistant", "start": "2022-01", "end": "present", "evidence": "c"}]}, today="2026-01-15")
    assert r["times_without_entry"] == [{"from": "2020-12-28", "to": "2022-01-01"}] and "do not have to explain" in r["note"]


def test_interview_sheet_has_only_gaps_for_answers(tmp_path):
    r = career.interview(REC, tmp_path / "i.md", "faculty")
    assert r["questions"] >= 9 and "not taken from this employer" in (tmp_path / "i.md").read_text()


# ---- impact

def test_case_study_wording_follows_the_state(tmp_path):
    e = lambda i, *ev: {"id": i, "text": f"Effect number {i}", "area": "health", "beneficiaries": "x", "from_research": ["R1"], "evidence": list(ev)}
    src = {"source": "https://example.org/a", "checked_on": "2026-01-01"}
    rec = {"title": "Trial", "research": [{"id": "R1", "text": "Finding"}], "effects": [e("I1", {"what": "Counts", "shows": "change", "value": 1, "baseline": 2, **src}, {"what": "Letter", "shows": "link", **src}), e("I2")]}
    impact.report(rec, tmp_path / "r.md", "case-study", "2026-01-15")
    t = (tmp_path / "r.md").read_text()
    assert t.index("## Demonstrated") < t.index("Effect number I1") < t.index("## Expected; not yet shown") < t.index("The aim is: Effect number I2")
    impact.plan(rec, tmp_path / "p.md", "2026-01-15")
    assert "Measure the state before" in (tmp_path / "p.md").read_text()


# ---- conferences

def test_partners_mark_co_authors_and_leave_out_the_person():
    r = lambda t, au, y, terms, refs=(): {"title": t, "authors": au, "year": y, "terms": terms, "refs": list(refs), "countries": []}
    data = {"records": [r("a", ["Lee, B", "Kim, C"], 2025, ["soil", "sensor"], ["x"]), r("b", ["Rao, A", "Diaz, D"], 2024, ["soil"]), r("c", ["Old, E"], 2001, ["soil"])]}
    mine = {"records": [r("m", ["Rao, A", "Kim, C"], 2024, ["soil", "sensor"], ["x"])]}
    q = conference.partners(data, mine, ["Rao, Anika"], today="2026-01-01")
    by = {c["author"]: c for c in q["candidates"]}
    assert "Rao, A" not in by and q["candidates"][0]["author"] == "Lee, B" and by["Kim, C"]["already_co_author"] and by["Diaz, D"]["already_co_author"] and "nothing about quality" in q["note"]


def test_checklist_counts_back_and_proposal_leaves_gaps(tmp_path):
    d = {"conferences": [{"name": "Soil", "source": "https://example.org", "checked_on": "2026-01-10", "dates": {"paper": "2026-03-01"}}]}
    r = conference.checklist(d, "Soil", tmp_path / "c.md", "2026-01-15")
    t = (tmp_path / "c.md").read_text()
    assert r["days_left"] == 45 and "2026-01-15" in t and "patent question" in t
    p = conference.proposal({"title": "Joint work"}, tmp_path / "p.md")
    assert any("authorship" in g for g in p["to_complete"])


def test_deadlines_do_not_trust_old_records():
    r = sources.deadlines([{"name": "A", "source": "https://example.org", "checked_on": "2025-01-01", "dates": {"paper": "2026-03-01"}}], "2026-01-15")
    assert r[0]["days_left"] == 45 and "check it again" in r[0]["warning"]


# ---- translation

@pytest.mark.parametrize("text,lang,value", [("1.204,5", "de", 1204.5), ("1,204.5", "en", 1204.5), ("1 204,5", "fr", 1204.5), ("१,२०४.५", "hi", 1204.5), ("١٬٢٠٤٫٥", "ar", 1204.5), ("３.５", "ja", 3.5)])
def test_numbers_in_each_notation(text, lang, value):
    assert value in translate._numbers(text, lang)[0][1]


def test_protect_and_restore_give_back_the_same_text(tmp_path):
    s = "See $a_1 = b$ and \\cite{rao} in `x = 1` with p < .001 (Rao et al., 2021) at https://example.org/a. It cost $5 and $6."
    (tmp_path / "s.md").write_text(s)
    r = translate.protect(tmp_path / "s.md", tmp_path / "p.md")
    m = (tmp_path / "p.md").read_text()
    assert set(r["protected"]) == {"equation", "latex", "code", "statistic", "citation", "link"} and "$5 and $6" in m
    translate.restore(tmp_path / "p.md", r["key"], tmp_path / "o.md")
    assert (tmp_path / "o.md").read_text() == s


def test_word_file_keeps_tables_pictures_and_equations(tmp_path):
    from docx.oxml import parse_xml
    from PIL import Image

    Image.new("RGB", (40, 30), "red").save(tmp_path / "i.png")
    d = docx.Document()
    d.add_heading("Soil water", 1)
    p = d.add_paragraph("We measured ")
    p.add_run("soil water").bold = True
    d.add_picture(str(tmp_path / "i.png"))
    t = d.add_table(1, 2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Depth", "3.5"
    q = d.add_paragraph("Equation here ")
    q._p.append(parse_xml('<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:r><m:t>x</m:t></m:r></m:oMath>'))
    d.save(tmp_path / "s.docx")
    r = translate.pull(tmp_path / "s.docx", tmp_path / "g.json")
    g = json.loads((tmp_path / "g.json").read_text())
    assert [x["source"] for x in g["segments"]] == ["Soil water", "We measured soil water", "Depth"] and r["by_hand"] == 1
    for x, y in zip(g["segments"], ("ماء التربة", "قسنا ماء التربة", "العمق")):
        x["translation"] = y
    (tmp_path / "g.json").write_text(json.dumps(g))
    before = (tmp_path / "s.docx").read_bytes()
    w = translate.push(tmp_path / "s.docx", tmp_path / "g.json", tmp_path / "t.docx", "ar")
    e = docx.Document(tmp_path / "t.docx")
    assert w["translated"] == 3 and w["paragraphs_with_mixed_formatting"] == 1 and (tmp_path / "s.docx").read_bytes() == before
    assert e.paragraphs[0].text == "ماء التربة" and e.tables[0].cell(0, 0).text == "العمق" and len(e.inline_shapes) == 1 and "w:bidi" in e.paragraphs[0]._p.xml and "oMath" in e.element.xml
    d.add_paragraph("New")
    d.save(tmp_path / "s.docx")
    with pytest.raises(PhdriError) as x:
        translate.push(tmp_path / "s.docx", tmp_path / "g.json", tmp_path / "u.docx", "ar")
    assert x.value.code == "file_changed"


def test_terms_and_abbreviations(tmp_path):
    (tmp_path / "s.md").write_text("Soil water content (SWC) was high. Soil water content fell. Soil water content rose again, and SWC was read twice.")
    translate.terms(tmp_path / "s.md", tmp_path / "g.csv")
    t = (tmp_path / "g.csv").read_text(encoding="utf-8-sig")
    assert "SWC" in t and "soil water content" in t.lower() and "\nsoil," not in t


def test_quality_report_asks_for_a_reader(tmp_path):
    (tmp_path / "s.md").write_text("The dose was 5 mg.\n")
    (tmp_path / "t.md").write_text("La dose était de 5 mg.\n")
    r = translate.compare(tmp_path / "s.md", tmp_path / "t.md", "en", "fr", out=tmp_path / "q.md")
    assert r["nothing_found"] and any("read in full" in g for g in r["to_complete"])
