"""Improvements that a test run of version 3.1 asked for: clearer advice, one scale, labels, formats."""

import pytest

from phdri import career, defence, disciplines as D, gapengine, integrity, journals, litreview, papers, present, qualitative as Q, report, repro, viz
from phdri.common import PhdriError


# ---- 01: a method that does not suit the approach
@pytest.mark.parametrize("field,approach,method", [
    ("arts-humanities", "interpretive", "randomised controlled trial"), ("arts-humanities", "interpretive", "controlled experiment"), ("physical-sciences", "experimental", "semi-structured interviews"),
    ("social-sciences", "qualitative", "finite element simulation"), ("medical-health", "quantitative", "close reading"), ("engineering-technology", "experimental", "thematic analysis")])
def test_an_unsuitable_method_is_explained_and_a_better_one_named(field, approach, method):
    r = D.fit(field, approach, method)
    assert r["verdict"] == "mismatch" and approach in " ".join(r["reasons"]) and len(" ".join(r["reasons"])) > 120
    assert r["better"] and all(b["name"] in [m["name"] for m in D.load_pack(field)["methodologies"]] and b["when"] for b in r["better"])


def test_a_method_from_another_field_that_suits_the_approach_is_possible():
    r = D.fit("arts-humanities", "qualitative", "semi-structured interviews")
    assert r["verdict"] in ("fits", "possible")
    r = D.fit("life-sciences", "quantitative", "cohort study")
    assert r["verdict"] in ("fits", "possible")


def test_an_unheard_method_is_still_not_rejected():
    r = D.fit("social-sciences", "qualitative", "zorbing protocol")
    assert r["verdict"] == "unknown_method" and "not a rejection" in " ".join(r["reasons"]) and r["better"]


# ---- 02: one scale
def test_both_gap_commands_use_the_same_scale():
    log = [{"database": d, "query": "a AND b", "date": "2026-01-05"} for d in ("Scopus", "PubMed")]
    ask = lambda n, l: litreview.gaps({"studies": [{"id": str(i), "p": "x", "m": "y"} for i in range(n)], "dimensions": ["p", "m"], "search_log": l})
    assert [ask(12, [])["grade"], ask(12, log[:1])["grade"], ask(12, log)["grade"]] == ["unsupported", "weak", "moderate"]
    assert all(ask(n, l)["grade"] in gapengine.GRADES for n in (2, 12) for l in ([], log[:1], log)) and "aimed" in ask(12, log)["grade_reason"]


# ---- 03: samples that are not people
@pytest.mark.parametrize("text,n,unit", [
    ("We tested 48 sensor nodes in one building.", 48, "sensor nodes"), ("Soil was taken from 120 plots.", 120, "plots"), ("We used 36 male mice.", 36, "male mice"), ("Data came from 1,204 weather stations.", 1204, "weather stations"),
    ("The corpus holds 85 letters.", 85, "letters"), ("We compared 12 lithium-ion batteries.", 12, "lithium-ion batteries"), ("In all, 60 concrete specimens were broken.", 60, "concrete specimens"), ("We enrolled 84 participants.", 84, "participants")])
def test_samples_that_are_not_people(tmp_path, text, n, unit):
    (tmp_path / "p.md").write_text(f"# A title for the paper\n\n# Methods\n\n{text}\n", encoding="utf-8")
    assert (n, unit) in [(s["n"], s["unit"]) for s in papers.analyse(tmp_path / "p.md")["sample_sizes"]]


@pytest.mark.parametrize("text", ["It ran for 30 days in the plots.", "We used 5 kg of soil samples.", "See Table 4 plots.", "It rose by 12.5 nodes.", "In 2019 sensors were replaced.", "It took 20 minutes per device."])
def test_other_numbers_are_no_sample(tmp_path, text):
    (tmp_path / "p.md").write_text(f"# A title for the paper\n\n# Methods\n\n{text}\n", encoding="utf-8")
    assert papers.analyse(tmp_path / "p.md")["sample_sizes"] == []


# ---- 10 and 31: a refusal says what to do
def test_short_texts_get_a_hint():
    for call in (lambda: journals.match("Too short.", [{"name": "J", "scope": "a b c d e f"}]), lambda: career.support("Too short.", {"person": {"family": "Rao", "given": "A"}})):
        with pytest.raises(PhdriError) as e:
            call()
        assert e.value.code == "invalid_input" and "20 words" in e.value.message + e.value.hint and len(e.value.hint) > 30 and "2 words" in e.value.message


# ---- 11, 16 and the other reports: Word files
def _words(p):
    import docx

    d = docx.Document(str(p))
    return [x.text for x in d.paragraphs], [x.style.name for x in d.paragraphs]


def test_defence_and_theme_and_gap_reports_as_word(tmp_path):
    (tmp_path / "m.md").write_text("# Results\n\nThe filter always wins in every building.\n", encoding="utf-8")
    defence.start(tmp_path / "d", [tmp_path / "m.md"])
    defence.report(tmp_path / "d", tmp_path / "d.docx")
    text, style = _words(tmp_path / "d.docx")
    assert text[0].startswith("Defence report") and "Heading 1" in style and not any(t.startswith("#") for t in text)
    r = gapengine.analyse({"question": "q", "studies": [{"id": "1", "limitations": [{"text": "a <small sample> was used"}]}, {"id": "2", "limitations": [{"text": "small sample"}]}]}, "2026-01-01")
    gapengine.report(r, tmp_path / "g.docx")
    assert any("small sample" in t for t in _words(tmp_path / "g.docx")[0]) and not any("&lt;" in t for t in _words(tmp_path / "g.docx")[0])
    for bad in (lambda: defence.report(tmp_path / "d", tmp_path / "d.pdf"), lambda: gapengine.report(r, tmp_path / "g.pdf")):
        with pytest.raises(PhdriError) as e:
            bad()
        assert e.value.code == "bad_format" and ".docx" in e.value.message + e.value.hint


def test_theme_trace_as_word_is_a_real_word_file(tmp_path):
    (tmp_path / "i.txt").write_text("Interviewer: How is it?\n\nAna: The battery ran out every week and nobody warned us.\n", encoding="utf-8")
    p = tmp_path / "q"
    Q.init(p, "Interviews")
    Q.import_transcripts(p, [tmp_path / "i.txt"], "Me")
    Q.codebook_set(p, {"name": "outage", "definition": "power is lost"}, "Me", "first")
    c = Q.code(p, "outage", "D1", 2, "The battery ran out every week", "Me")
    Q.theme(p, {"name": "Silence", "claim": "Nobody warns", "support": [c["coding"]["id"]], "contrary": [], "contrary_note": "Looked for in all transcripts"}, "Me")
    Q.trace(p, tmp_path / "t.docx")
    assert any("The battery ran out" in t for t in _words(tmp_path / "t.docx")[0])
    with pytest.raises(PhdriError) as e:
        Q.trace(p, tmp_path / "t.pdf")
    assert e.value.code == "bad_format"


def test_a_reproducibility_report_as_word(tmp_path):
    repro.environment(tmp_path)
    repro.report(tmp_path, tmp_path / "r.docx")
    assert _words(tmp_path / "r.docx")[0][0] == "Reproducibility report"


# ---- SIMULATED is a result of a model; ILLUSTRATIVE is an invented example
def _spec(*pars, claims=()):
    return {"title": "T", "sections": [{"heading": "One", "paragraphs": list(pars), "claims": [c["id"] for c in claims]}], **({"ledger": {"claims": list(claims)}} if claims else {})}


def test_simulated_does_not_excuse_a_missing_source(tmp_path):
    report.build(_spec("ILLUSTRATIVE: recall fell by 4.5 points."), tmp_path / "a.md")
    with pytest.raises(PhdriError) as e:
        report.build(_spec("SIMULATED: recall fell by 4.5 points."), tmp_path / "b.md")
    assert e.value.code == "unsourced_number" and "SIMULATED" in e.value.hint
    with pytest.raises(PhdriError) as e:
        present.build({"type": "conference", "title": "T", "minutes": 5, "slides": [{"title": "SIMULATED recall fell to 45%"}]}, tmp_path / "o.pptx")
    assert e.value.code == "unsourced_number" and "SIMULATED" in e.value.hint


def test_what_rests_on_simulated_results_says_so(tmp_path):
    ev = {"id": "C1", "type": "evidence", "text": "SIMULATED: recall fell by 4.5 points", "source": {"document": "main.csv", "test": "mean of 30 seeds"}}
    ask = lambda text: [p["problem"] for p in integrity.check_claims({"claims": [ev, {"id": "I1", "type": "interpretation", "text": text, "based_on": ["C1"]}]})["problems"]]
    assert ask("In the simulation the filter loses recall") == [] == ask("SIMULATED: the filter loses recall")
    assert any("simulated" in p for p in ask("The filter loses recall"))
    report.build(_spec(claims=[ev]), tmp_path / "r.md")
    assert "Simulated results: C1" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_simulated_figures_carry_their_own_label(tmp_path):
    s = {"kind": "bar", "x": "g", "y": "y", "data": {"g": ["a", "a", "b", "b"], "y": [1, 2, 3, 4]}, "formats": ["svg"]}
    r = viz.render({**s, "simulated": True}, tmp_path / "s")
    assert r["caption"].startswith("SIMULATED DATA.") and "ILLUSTRATIVE" not in r["caption"] and "SIMULATED DATA" in open(r["files"][0], encoding="utf-8").read()
    with pytest.raises(PhdriError):
        viz.render({**s, "simulated": True, "illustrative": True}, tmp_path / "t")


def test_simulated_is_no_unfinished_text(tmp_path):
    from phdri import thesis

    (tmp_path / "t.md").write_text("# Chapter 1 Introduction\n\nSIMULATED: recall fell.\n", encoding="utf-8")
    assert not [f for f in thesis.check([tmp_path / "t.md"])["findings"] if f["check"] == "placeholder"]
