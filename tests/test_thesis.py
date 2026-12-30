import pytest

from phdri import report, thesis
from phdri.common import PhdriError

GOOD = """# Chapter 1: Introduction
RQ1 asks how sleep affects recall. Technology Acceptance Model (TAM) guides the work. The TAM is described in Chapter 2.
# Chapter 2: Methodology
RQ1 is answered with a trial of 84 participants. Figure 2.1 shows the design.
Figure 2.1: Trial design
# Chapter 3: Results
RQ1: recall improved, as Table 3.1 shows.
Table 3.1: Recall by arm
# Chapter 4: Conclusion
RQ1 was answered.
# References
Smith (2019).
"""
BAD = """# Chapter 1: Introduction
RQ1 and RQ2 are posed. We use SEM throughout. See Chapter 9. We analyse behaviour.
Figure 1.1: First
Figure 1.3: Third
Figure 1.3: Third again
# Chapter 3: Methodology
Structural Equation Modelling (SEM) was applied to 200 respondents for RQ1. TODO add details. See Figure 1.7.
# Chapter 2: Results
RQ1 results from 180 respondents. We analyze behavior. Error! Reference source not found.
# Chapter 4: Conclusion
RQ1 was answered [citation needed].
"""


def run(tmp_path, text, **k):
    f = tmp_path / "t.md"
    f.write_text(text, encoding="utf-8")
    return thesis.check([f], **k)


def test_clean_thesis_has_no_errors(tmp_path):
    r = run(tmp_path, GOOD)
    assert r["counts"]["error"] == 0 and r["counts"]["warning"] == 0, r["findings"]
    assert r["chapters"] == [1, 2, 3, 4] and r["captions"] == {"figure": 1, "table": 1}
    assert r["objective_alignment"] == [{"id": "RQ1", "methods": True, "results": True, "conclusion": True}]


@pytest.mark.parametrize("text", ["Figure 1.3 found where Figure 1.2", "Figure 1.3 has two captions", "Figure 1.7, which has no caption", "Figure 1.1 is never mentioned", "Chapter 9", "order [1, 3, 2, 4]",
                                  "RQ2 is not mentioned in: methods, results, conclusion", "SEM is used before", "'respondents': 180", "Mixed spelling", "TODO", "Error! Reference source not found", "[citation needed]"])
def test_problems_found(tmp_path, text):
    assert any(text in f["message"] for f in run(tmp_path, BAD)["findings"])


def test_contents_list_and_plain_captions(tmp_path):
    r = run(tmp_path, """Table of contents
Chapter 1 Introduction ........ 1
List of figures
Figure 1.1 Design ..... 3
# Chapter 1 Introduction
Figure 1.1 shows the design. Figures 1.1 and 1.2 differ.
Figure 1.1 Design
Figure 1.2 Second design
""")
    assert r["counts"]["error"] == r["counts"]["warning"] == 0 and r["captions"]["figure"] == 2, r["findings"]


def test_template_and_docx_format(tmp_path):
    import docx

    r = run(tmp_path, GOOD, template="generic")
    missing = {f["message"] for f in r["findings"] if f["check"] == "required_section"}
    assert any("Abstract" in m for m in missing) and not any("Introduction" in m for m in missing)
    d = docx.Document()
    d.styles["Normal"].font.name = "Arial"
    d.add_heading("Abstract", 1)
    d.add_paragraph("word " * 400)
    d.save(tmp_path / "t.docx")
    msgs = " ".join(f["message"] for f in thesis.check([tmp_path / "t.docx"], template="generic")["findings"])
    assert "left margin" in msgs and "Arial" in msgs and "abstract has about 400" in msgs
    with pytest.raises(PhdriError):
        run(tmp_path, GOOD, template="no-such-university")


def test_citations_against_references(tmp_path):
    pytest.importorskip("phdri.citations")
    refs = tmp_path / "r.bib"
    refs.write_text("@article{a, author={Smith, Jane}, title={Sleep}, year={2019}, journal={J}}\n@article{b, author={Unused, Ann}, title={Z}, year={2001}, journal={J}}")
    r = run(tmp_path, GOOD.replace("RQ1 asks", "Smith (2019) and Jones (2020) disagree. RQ1 asks"), refs=refs)
    assert "Jones" in str(r["citations"]["missing_from_list"]) and r["citations"]["not_cited"] == ["b"]


SPEC = {"title": "Sleep review", "sections": [{"heading": "Findings", "paragraphs": ["Two trials were read."], "claims": ["C1", "C2"], "table": {"columns": ["a|b"], "rows": [["x"]]}}],
        "ledger": {"claims": [{"id": "C1", "type": "evidence", "text": "Recall rose by 12.5% (p = .012).", "source": {"document": "paper.pdf", "page": 3}}, {"id": "C2", "type": "interpretation", "text": "Sleep may help.", "based_on": ["C1"]}]}}


@pytest.mark.parametrize("ext", ["md", "docx"])
def test_report(tmp_path, ext):
    from phdri.documents import full_text, load

    r = report.build(SPEC, tmp_path / f"r.{ext}")
    t = full_text(load(r["file"]))
    assert "paper.pdf, p. 3" in t and "Provenance" in t and "interpretation of C1" in t
    with pytest.raises(PhdriError) as e:
        report.build(SPEC, tmp_path / f"r.{ext}")
    assert e.value.code == "would_overwrite"


def test_report_refuses_unsourced(tmp_path):
    import copy

    s = copy.deepcopy(SPEC)
    del s["ledger"]["claims"][0]["source"]
    with pytest.raises(PhdriError) as e:
        report.build(s, tmp_path / "x.md")
    assert e.value.code == "unsourced_evidence"
    s = copy.deepcopy(SPEC)
    s["sections"][0]["paragraphs"] = ["Accuracy reached 93.4% in our tests."]
    with pytest.raises(PhdriError) as e:
        report.build(s, tmp_path / "x.md")
    assert e.value.code == "unsourced_number" and not (tmp_path / "x.md").exists()


SPINE = """# 1 Introduction

RQ1: Does the filter keep recall under drift?

{h}

# 2 Methods

RQ1 is studied by experiment. H1 is tested with a paired test.

# 3 Detection under drift (RQ1)

{v}

# 4 Conclusion

RQ1 was answered. H1 was supported.
"""


@pytest.mark.parametrize("stated,verdict,missing", [
    ("", "H1 is supported in two of three settings.", True), ("", "| H1 | supported |", True), ("", "We found no support for H1. The results differ between settings in many ways.", True),
    ("H1: The filter keeps recall within two points of the baseline.", "H1 is supported.", False), ("We expect that the filter keeps recall within two points of the baseline (H1).", "H1 is supported.", False),
    ("H1 predicts that recall stays within two points of the baseline.", "H1 is supported.", False)])
def test_hypotheses_need_a_statement_and_named_results_chapters_count(tmp_path, stated, verdict, missing):
    (tmp_path / "t.md").write_text(SPINE.format(h=stated, v=verdict), encoding="utf-8")
    said = [f["message"] for f in thesis.check([tmp_path / "t.md"])["findings"] if f["check"] == "alignment"]
    assert any("H1 is named, but" in m for m in said) == missing
    assert not any("results" in m and "not mentioned" in m for m in said), said
