"""Evidence record: every rule of a claim's standing, on small files with known content."""
import json

import pytest

import phd
from phdri import evidence as ev
from phdri.common import PhdriError

PAPER = "# Sleep study\n\nSleep length was associated with recall (r = .42, n = 84). However, the relation was not found in adults over 60. We recommend a trial."


@pytest.fixture()
def rec(tmp_path):
    (tmp_path / "a.md").write_text(PAPER, encoding="utf-8")
    ev.start(tmp_path, "Sleep and recall")
    ev.add(tmp_path, {"sources": [{"key": "a", "kind": "paper", "citation": "Rao (2021)", "file": "a.md"}],
                      "claims": [{"key": "one", "text": "Sleep length was associated with recall in 84 adults.", "class": "evidence", "evidence": [{"source": "a", "relation": "supports", "quote": "Sleep length was associated with recall (r = .42, n = 84)"}]},
                                 {"text": "Memory may gain from longer sleep.", "class": "interpretation", "based_on": ["one"]},
                                 {"text": "Late light may disturb recall.", "class": "hypothesis", "origin": "model"},
                                 {"text": "Diaries reflect real sleep.", "class": "assumption"}]})
    return tmp_path


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def standing(folder):
    return {r["id"]: r["standing"] for r in ev.status(folder)["items"]}


def test_found_words_are_not_yet_support(rec):
    r = ev.check(rec)
    assert standing(rec) == {"C1": "unverified", "C2": "interpretation", "C3": "model_hypothesis", "C4": "unverified"}
    assert r["items"][0]["verification"] == "words_found" and r["items"][1]["weak_basis"] == ["C1"]
    ev.judge(rec, "C1", "supports", "Asha Rao", "The passage reports exactly this relation")
    assert standing(rec)["C1"] == "directly_supported" and not ev.status(rec)["items"][1]["weak_basis"]


@pytest.mark.parametrize("name", ["Claude", "AI", "an AI", "assistant", "ChatGPT", "gpt-5", " the model "])
def test_no_ai_confirms(rec, name):
    ev.check(rec)
    assert code(ev.judge, rec, "C1", "supports", name, "The passage reports exactly this") == "person_needed"


def test_changed_claim_loses_its_confirmation(rec):
    ev.check(rec)
    ev.judge(rec, "C1", "supports", "Asha Rao", "The passage reports exactly this relation")
    r = ev.revise(rec, "C1", {"text": "Longer sleep improves recall in 84 adults."}, "Clearer for the reader", "Asha Rao")
    assert r["standing"] == "unverified" and r["confirmation_out_of_date"] and r["versions"] == 2
    look = {x["kind"] for x in ev.check(rec)["to_look_at"]}
    assert "stronger_than_source" in look
    assert ev.trace(rec, "C1")["history"][0]["changes"]["text"][0].startswith("Sleep length was")


def test_contradiction_wins_until_answered(rec):
    ev.revise(rec, "C1", {"evidence": [{"source": "S1", "relation": "supports", "quote": "Sleep length was associated with recall"}, {"source": "S1", "relation": "contradicts", "quote": "the relation was not found in adults over 60"}]}, "Added the opposite finding", "Asha Rao")
    ev.check(rec)
    ev.judge(rec, "C1", "supports", "Asha Rao", "The passage reports exactly this relation")
    assert standing(rec)["C1"] == "contradicted"
    ev.judge(rec, "C1", "contradiction_answered", "Asha Rao", "The claim is limited to adults under 60")
    assert standing(rec)["C1"] == "directly_supported"


def test_reader_rejects(rec):
    ev.check(rec)
    ev.judge(rec, "C1", "does_not_support", "Asha Rao", "The table shows another measure")
    assert standing(rec)["C1"] == "contradicted"


def test_invented_quotation_and_changed_file(rec):
    ev.revise(rec, "C1", {"evidence": [{"source": "S1", "relation": "supports", "quote": "Sleep doubled recall in all adults"}]}, "Other passage was chosen", "Asha Rao")
    assert ev.check(rec)["items"][0]["verification"] == "quotation_not_found"
    assert code(ev.judge, rec, "C1", "supports", "Asha Rao", "I believe that it says so") == "quotation_not_found"
    (rec / "a.md").write_text(PAPER + " Edited.", encoding="utf-8")
    assert ev.check(rec)["items"][0]["sources"][0]["location"] == "file_changed"
    (rec / "a.md").unlink()
    assert ev.check(rec)["items"][0]["sources"][0]["location"] == "file_missing"


def test_decimal_point_matters():
    assert ev.flat("3.5%") != ev.flat("35 %") and ev.flat("1,460 words") == ev.flat("1460 Words") and ev.flat("sleep-\nlength") == ev.flat("Sleep length")


def test_words_left_out_and_numbers(rec):
    ev.revise(rec, "C1", {"text": "The relation was found in 95 adults over 60.", "evidence": [{"source": "S1", "relation": "supports", "quote": "found in adults over 60"}]}, "Test of a bad quotation", "Asha Rao")
    kinds = {x["kind"]: x["text"] for x in ev.check(rec)["to_look_at"]}
    assert "not found" in kinds["words_left_out"] and kinds["numbers_not_in_quotation"] == "95"


def test_pages(tmp_path):
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(tmp_path / "p.pdf"))
    for t in ("Rivers rose by 4.2 metres in the wet season and the", "lower banks were flooded for nine days in total."):
        c.drawString(50, 700, t)
        c.showPage()
    c.save()
    ev.start(tmp_path, "Rivers")
    q = lambda quote, page: {"text": "Rivers rose.", "class": "evidence", "evidence": [{"source": "p", "relation": "supports", "quote": quote, "page": page}]}
    ev.add(tmp_path, {"sources": [{"key": "p", "kind": "paper", "citation": "Das (2020)", "file": "p.pdf"}], "claims": [q("Rivers rose by 4.2 metres", 1), q("Rivers rose by 4.2 metres", 2), q("wet season and the lower banks were flooded", 2), q("Rivers rose by 42 metres", 1)]})
    assert [i["sources"][0]["location"] for i in ev.check(tmp_path)["items"]] == ["on_page", "other_page", "on_page", "not_found"]
    assert any("page is wrong" in p["problem"] for p in ev.status(tmp_path)["problems"])


def test_registry_answers(rec, monkeypatch):
    from phdri import citations

    ev.add(rec, {"sources": [{"key": "x", "kind": "paper", "citation": "Lee (2019)", "doi": "https://doi.org/10.1234/ABC"}], "claims": [{"text": "Naps help recall.", "class": "evidence", "evidence": [{"source": "x", "relation": "supports", "page": 3}]}]})
    answer = {"status": "retracted", "checked": True, "reason": "Marked as retracted.", "notices": [{"type": "retraction"}]}
    monkeypatch.setattr(citations, "verify_doi", lambda *a: answer)
    r = ev.check(rec, online=True)
    assert next(i for i in r["items"] if i["id"] == "C5")["verification"] == "source_problem" and any("retraction" in p["problem"] for p in r["problems"])
    monkeypatch.setattr(citations, "verify_doi", lambda *a: {"status": "unverified", "checked": False, "reason": "offline"})
    ev.check(rec, online=True)
    assert ev.load(rec)["sources"][1]["check"]["status"] == "retracted", "a failed lookup must not wipe a retraction"


def test_refusals(rec):
    assert code(ev.start, rec, "Again") == "would_overwrite"
    assert code(ev.add, rec, {"claims": [{"text": "Rests on nothing known.", "class": "interpretation", "based_on": ["C99"]}]}) == "unknown_claim"
    assert code(ev.add, rec, {"claims": [{"text": "Has no such source.", "class": "evidence", "evidence": [{"source": "S9", "relation": "supports"}]}]}) == "unknown_source"
    assert code(ev.add, rec, {"claims": [{"key": "p", "text": "First of two.", "class": "interpretation", "based_on": ["q"]}, {"key": "q", "text": "Second of two.", "class": "interpretation", "based_on": ["p"]}]}) == "circular"
    assert code(ev.revise, rec, "C1", {"based_on": ["C2"]}, "Try to make a circle", "Asha Rao") == "circular"
    assert code(ev.revise, rec, "C1", {"text": "Something new here."}, "no", "Asha Rao") == "reason_required"
    assert code(ev.revise, rec, "C1", {"id": "C7"}, "Try another number here", "Asha Rao") == "invalid_input"
    assert code(ev.add, rec, {"sources": [{"kind": "paper", "citation": "No locator (2020)"}]}) == "invalid_input"
    assert code(ev.judge, rec, "C4", "contradiction_answered", "Asha Rao", "There is none on record") == "no_contradiction"
    assert len(ev.load(rec)["claims"]) == 4, "a refused addition leaves nothing behind"


def test_same_source_is_kept_once(rec):
    assert ev.add(rec, {"sources": [{"kind": "document", "citation": "Copy", "file": "a.md"}]})["sources"] == ["S1"]


def test_ledger_both_ways(rec, tmp_path_factory, capsys):
    ev.check(rec)
    ev.judge(rec, "C1", "supports", "Asha Rao", "The passage reports exactly this relation")
    r = ev.ledger(rec, rec / "ledger.json")
    assert r["as_assumption"] == ["C3", "C4"]
    from phdri.integrity import check_claims

    assert not [p for p in check_claims(json.loads((rec / "ledger.json").read_text(encoding="utf-8")))["problems"] if p["id"] != "C1"]
    new = tmp_path_factory.mktemp("n")
    assert ev.start(new, "From a ledger", rec / "ledger.json")["claims"] == 4 and standing(new)["C1"] == "unverified", "support is not carried over without the passage"


def test_coverage_and_report(rec):
    (rec / "draft.md").write_text("# Results\n\nSleep length was associated with recall in 84 adults. Recall improved by 31% after naps. The room was quiet and pleasant for all. Others agree (Lee, 2019).\n\n# References\n\nLee (2019). Naps improve recall by 12%.\n", encoding="utf-8")
    ev.check(rec)
    c = ev.coverage(rec, [rec / "draft.md"])
    assert c["checkable_sentences"] == 2 and c["not_in_record"] == 2 and c["sentences"][0]["sentence"].startswith("Recall improved by 31%")
    (rec / "d2.md").write_text("Adults had better recall. Sleep length was associated with recall in 84 adults (Rao, 2021).", encoding="utf-8")
    assert ev.coverage(rec, [rec / "d2.md"])["in_record_but_not_supported"] == 1
    t = ev.report(rec, rec / "r.md")
    text = (rec / "r.md").read_text(encoding="utf-8")
    assert t["by_standing"]["model_hypothesis"] == 1 and all(f"## {ev.STANDING[k]}" in text for k in ("interpretation", "model_hypothesis", "unverified"))


def test_command_line(rec, capsys):
    assert phd.main(["evidence", "judge", str(rec), "--id", "C1", "--outcome", "supports", "--by", "AI", "--reason", "It fits very well indeed"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "person_needed"
    assert phd.main(["evidence", "status", str(rec)]) == 0


def test_coverage_splits_sentences_at_claim_marks(tmp_path):
    ev.start(tmp_path / "e", "Marks")
    (tmp_path / "r.md").write_text("The first group scored 10 points higher (p = .01). [C1: data.csv, page 3] The second group lost 45% of its members. [C2: data.csv]", encoding="utf-8")
    c = ev.coverage(tmp_path / "e", [tmp_path / "r.md"])
    assert c["checkable_sentences"] == 2 and not any("[C" in x["sentence"] for x in c["sentences"])


def test_italics_reach_word_and_stars_that_mean_something_else_stay(tmp_path):
    import docx

    from phdri import report as rep, writer

    rep.build({"title": "T", "sections": [{"heading": "One", "paragraphs": ["Plain."]}], "references": ["Rao, A. (2021). A title. *Journal of Tests*, *4*(2)."]}, tmp_path / "a.docx")
    p = next(p for p in docx.Document(str(tmp_path / "a.docx")).paragraphs if p.text.startswith("Rao"))
    assert p.text == "Rao, A. (2021). A title. Journal of Tests, 4(2)." and [r.text for r in p.runs if r.italic] == ["Journal of Tests", "4"]
    writer.write("Two * three * four, and * p < .05, ** p < .01.\n", tmp_path / "b.docx")
    assert "Two * three * four, and * p < .05, " in docx.Document(str(tmp_path / "b.docx")).paragraphs[0].text


@pytest.mark.parametrize("text,evidence,gone", [
    ("H1 is supported for A2, A3 and A4, but not for A1", "Recall rose by 4 points in A2", ["A1", "A3", "A4"]), ("It holds for A1 and A2", "Both rose in A1 to A3", []), ("The F1 score rose", "Recall rose", []),
    ("H1 and H2 are supported", "Recall rose", [])])
def test_an_interpretation_may_not_judge_what_its_evidence_leaves_out(text, evidence, gone):
    from phdri.integrity import check_claims

    r = check_claims({"claims": [{"id": "1", "type": "evidence", "text": evidence, "source": {"doi": "10.1000/x"}}, {"id": "2", "type": "interpretation", "text": text, "based_on": ["1"]}]})
    said = " ".join(p["problem"] for p in r["problems"] if p["id"] == "2")
    assert r["passed"] == (not gone) and all(g in said for g in gone)


def _build(tmp_path, *paragraphs, **section):
    from phdri import report as rep

    out = tmp_path / "r.md"
    out.unlink(missing_ok=True)
    rep.build({"title": "T", "sections": [{"heading": "One", "paragraphs": list(paragraphs), **section}]}, out)
    return out.read_text(encoding="utf-8")


@pytest.mark.parametrize("text", ["2.1 Sampling and sites", "Section 2.1 describes the sites.", "See Sections 2.1, 2.2 and 3.4 for details.", "As shown in Chapter 4.2 and in Figure 3.1.", "Appendix B.2 and \u00a7 2.1 hold the rest.", "3.2.1 Coding of answers"])
def test_section_numbers_are_not_results(tmp_path, text):
    assert text in _build(tmp_path, text)


@pytest.mark.parametrize("text", ["The mean was 2.1.", "2.1 points separated the groups.", "Section 2.1 reports a mean of 4.5 points.", "In Section 3, 2.1 points were lost.", "Scores rose by 2.1 in Section 4.", "Table 2.1 shows that 45% left.", "2.1 Mean rise in all of the groups, which is a large effect.",
                                  "The section scored 2.1 on average.", "2.1 Points were lost by group B"])
def test_real_results_are_still_refused(tmp_path, text):
    with pytest.raises(PhdriError) as e:
        _build(tmp_path, text)
    assert e.value.code == "unsourced_number"


@pytest.mark.parametrize("given,shown", [("Table 1. Mean scores", "Table 1. Mean scores"), ("Table 4.2: Mean scores", "Table 1. Mean scores"), ("Mean scores", "Table 1. Mean scores"), ("Table of means", "Table 1. Table of means"), ("Tab. 3 Mean scores", "Table 1. Mean scores")])
def test_a_typed_caption_number_is_not_doubled(tmp_path, given, shown):
    text = _build(tmp_path, table={"caption": given, "columns": ["a"], "rows": [["x"]]})
    assert shown in text.split("\n")


def test_a_typed_figure_number_is_not_doubled(tmp_path):
    import docx
    from PIL import Image

    from phdri import report as rep

    Image.new("RGB", (9, 9)).save(tmp_path / "f.png")
    spec = {"title": "T", "sections": [{"heading": "One", "figure": str(tmp_path / "f.png"), "figure_caption": "Figure 1. Recall by week", "table": {"caption": "Table 7. Means", "columns": ["a"], "rows": [["x"]]}}]}
    rep.build(spec, tmp_path / "r.docx")
    said = [p.text for p in docx.Document(str(tmp_path / "r.docx")).paragraphs if p.style.name == "Caption"]
    assert said == ["Table 1. Means", "Figure 1. Recall by week"]
    assert "Figure 1. Recall by week" in _build(tmp_path, **{k: v for k, v in spec["sections"][0].items() if k != "heading"}).split("\n")


def test_a_claim_from_a_data_file_needs_a_test_and_not_a_page():
    from phdri.integrity import check_claims

    ask = lambda src: [p["problem"] for p in check_claims({"claims": [{"id": "1", "type": "evidence", "text": "Recall rose", "source": src}]})["problems"]]
    assert ask({"document": "data/main.csv", "test": "Wilcoxon signed-rank"}) == [] == ask({"document": "main.XLSX", "test": "mean of 30 seeds"})
    assert "test or computation" in ask({"document": "data/main.csv"})[0] and "page" not in ask({"document": "data/main.csv"})[0]
    assert "without page or section" in ask({"document": "paper.pdf"})[0] and "without page or section" in ask({"document": "paper.pdf", "test": "t-test"})[0]
