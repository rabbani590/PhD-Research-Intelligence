import copy

import pytest

from phdri import defence as D, reported as R
from phdri.common import PhdriError

TEXT = """Abstract
This study proves that peer groups reduce burnout in doctoral students.

Methods
We recruited 48 students at one university by email. Burnout was measured once, after the programme ended.

Results
Members reported lower burnout, t(46) = 1.20, p = .03. In all, 30 of 48 students (72.5%) attended.

Conclusion
Peer groups should be required at every university.
"""


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def quote(q, **k):
    return {"title": "Claim goes beyond the design", "basis": "quote", "quote": q, "severity": "critical", "why": "One measurement cannot show a reduction.", "question": "How do you know that burnout fell?", "to_resolve": "A baseline measure or a weaker claim.", **k}


def missing(*words, **k):
    f = quote("", basis="missing", looked_for=list(words), title="No ethics statement", severity="major", **k)
    f.pop("quote")
    return f


@pytest.fixture
def rec(tmp_path):
    (tmp_path / "paper.md").write_text(TEXT, encoding="utf-8")
    d = tmp_path / "def"
    r = D.start(d, [tmp_path / "paper.md"])
    return d, tmp_path, r


def test_start_gives_each_reviewer_its_leads(rec):
    d, tmp, r = rec
    assert [x["why"][:20] for x in r["leads"]["statistics"]] and len(r["leads"]["statistics"]) == 2 and any("proof claim" in x["why"] for x in r["leads"]["conclusions"])
    assert "[page 1]" in (d / "round-1" / "manuscript.txt").read_text(encoding="utf-8") and code(D.start, d, [tmp / "paper.md"]) == "would_overwrite"
    assert D.status(d)["not_reviewed_yet"] == list(D.REVIEWERS) and code(D.status, tmp) == "no_defence"


def test_challenges_must_rest_on_the_text(rec):
    d, _, _ = rec
    r = D.add(d, {"reviewer": "conclusions", "separate_context": True, "pages_read": [1], "findings": [
        quote("proves that peer groups reduce burnout"), quote("we randomised all of the students"), quote("reduce burnout"), missing("ethics", "consent"), missing("university", "sampling frame")]})
    assert [x["id"] for x in r["saved"]] == ["D1", "D2"] and len(r["refused"]) == 3 and "'university' on page 1" in r["refused"][2]["why"]
    assert r["pages_not_read"] == [] and code(D.add, d, {"reviewer": "conclusions", "pages_read": [1], "findings": []}) == "already_done"
    r = D.add(d, {"reviewer": "methodology", "pages_read": [], "findings": [quote("study proves that peer groups reduce burnout in doctoral")]})
    assert r["saved"][0]["same_text_as"] == "D1" and r["pages_not_read"] == [1]
    s = D.status(d)
    assert s["refused"] == {"count": 3, "of": 6} and not s["reviewed_apart"] and s["unresolved"]["critical"] == ["D1", "D3"]
    bad = copy.deepcopy(quote("x"))
    del bad["to_resolve"]
    assert code(D.add, d, {"reviewer": "evidence", "pages_read": [], "findings": [bad]}) == "invalid_input"


def test_answers_and_verdicts(rec):
    d, tmp, _ = rec
    D.add(d, {"reviewer": "conclusions", "separate_context": True, "pages_read": [1], "findings": [quote("proves that peer groups reduce burnout"), missing("ethics", "consent")]})
    j = dict(outcome="resolved", reason="The new wording claims an association.", by="conclusions reviewer")
    assert code(D.judge, d, "D1", **j) == "no_answer" and code(D.answer, d, "D1", "revise", "Will fix.", "Ana") == "invalid_input"
    D.answer(d, "D1", "revise", "The abstract will say that groups were associated with lower burnout.", "Ana")
    assert code(D.judge, d, "D1", **{**j, "by": "ana"}) == "same_person" and code(D.judge, d, "D1", **j) == "no_new_version"
    assert code(D.revise, d, [tmp / "paper.md"]) == "no_change"
    (tmp / "v2.md").write_text(TEXT + "\nThe ethics committee reviewed the plan.\n", encoding="utf-8")
    assert [x["text"] for x in D.revise(d, [tmp / "v2.md"])["challenged_text"]] == ["unchanged", "words_now_present"]
    assert code(D.judge, d, "D1", **j) == "not_changed"
    (tmp / "v3.md").write_text(TEXT.replace("proves that peer groups reduce", "examines whether peer groups are linked with"), encoding="utf-8")
    assert D.revise(d, [tmp / "v3.md"])["challenged_text"][0]["text"] == "changed_or_removed"
    assert D.judge(d, "D1", **j)["state"] == "resolved" and code(D.answer, d, "D1", "defend", "It was right all along, truly.", "Ana") == "already_done"
    D.answer(d, "D2", "defend", "Ethics review was waived; the letter is in the appendix.", "Ana")
    assert D.judge(d, "D2", "stands", "The manuscript still does not say so.", "conclusions reviewer")["state"] == "open"
    D.report(d, tmp / "r.md")
    text = (tmp / "r.md").read_text(encoding="utf-8")
    assert "not peer review" in text and "## Open challenges" in text and "Not reviewed: methodology, evidence, statistics" in text and "not read again in full by: conclusions" in text
    assert code(D.report, d, tmp / "r.md") == "would_overwrite" and code(D.report, d, tmp / "r.txt") == "bad_format"


def test_damaged_record(rec):
    (rec[0] / "defence.json").write_text("{}")
    assert code(D.status, rec[0]) == "bad_format"


@pytest.mark.parametrize("text,status", [
    ("t(48) = 2.10, p = .041", "consistent"), ("t(48) = 1.20, p = .03", "decision_error"), ("t(30) = 1.80, p = .041", "one_tailed"), ("t(28) = -2.05; p < .05", "consistent"),
    ("F(2, 57) = 4.10, p = .022", "consistent"), ("F(1, 245) = 0.62, p = 0.45", "inconsistent"), ("F(2, 57) = -4.10, p = .022", "impossible"), ("χ²(1, N = 120) = 3.90, p < .05", "consistent"),
    ("r(98) = −.25, p = .012", "consistent"), ("r(98) = 1.25, p = .012", "impossible"), ("z = 1.96, p = .05", "consistent"), ("t(20) = 2.5, d = 0.8, p = .021", "consistent"),
    ("t(200) = 6.1, p = 5.4 × 10−9", "consistent"), ("t(12) = 9.1, p = .000", "consistent"), ("t(12) = 3.1, p = .000", "inconsistent"), ("t(12) = 1.1, p > .05", "consistent"),
    ("34 of 75 (45.3%)", "consistent"), ("30/75 (45%)", "inconsistent"), ("Of the 34 students in the group, 21 (72.4%)", "inconsistent"), ("of 200 records, 50 (25%)", "consistent"), ("1,200 of 2,400 people (50%)", "consistent"),
    ("OR = 1.5, 95% CI 1.7 to 2.3", "impossible"), ("OR 1.50 (95% CI 0.90 to 2.30, p = .01)", "decision_error"), ("HR = 0.7 (95% CI 0.5–0.9), p = .01", "consistent"),
])
def test_reported_statistics(text, status):
    r = R.check_text([{"page": 3, "text": f"We found this ({text}) in the sample."}])
    got = "consistent" if r["counts"]["consistent"] else r["problems"][0]["status"]
    assert r["checked"] == 1 and got == status


def test_ordinary_numbers_are_left_alone():
    assert R.check_text([{"page": 1, "text": "In 2019 of 2020 records, t (see Table 4) and F(x) = 3 were cited; 5 of 3 (10%); page 34 of 75."}])["checked"] == 0


def test_a_reviewer_whose_challenges_were_all_refused_is_named(rec):
    d, tmp, _ = rec
    D.add(d, {"reviewer": "conclusions", "pages_read": [1], "findings": [quote("these exact words are nowhere in it")]})
    assert D.status(d)["all_refused"] == ["conclusions"]
    D.report(d, tmp / "r.md")
    assert "Every challenge was refused: conclusions" in (tmp / "r.md").read_text(encoding="utf-8")


def test_a_word_file_is_quoted_by_section_and_not_by_a_page_it_does_not_have(tmp_path):
    from phdri.writer import write

    write("## Methods\n\nWe measured forty two nodes once.\n\n## Results\n\nThe filter always wins in every single building.\n", tmp_path / "p.docx")
    D.start(tmp_path / "d", [tmp_path / "p.docx"])
    r = D.add(tmp_path / "d", {"reviewer": "conclusions", "pages_read": [1], "findings": [quote("The filter always wins in every single building.")]})
    assert r["saved"][0]["section"] == "Results"
    D.report(tmp_path / "d", tmp_path / "r.md")
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "section 'Results'" in text and "no fixed pages" in text and ", page 1" not in text
