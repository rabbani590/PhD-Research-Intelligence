"""Supervisor Review Mode on the made-up manuscript with planted problems."""
import json
from pathlib import Path

import pytest

import phd
from phdri import evidence, supervision as sv
from phdri.common import PhdriError

M = Path(__file__).parent / "data" / "defence" / "manuscript.md"


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def point(title="The conclusion is causal", area="findings", severity="critical", quote="The results prove that shared writing hours raise productivity", **k):
    return {"title": title, "area": area, "basis": "quote", "quote": quote, "severity": severity, "why": "Students chose their own group, so motivation can explain it.", "revision": "Word it as an association in abstract and conclusion.", **k}


def reading(pages, findings=(), areas=None, **k):
    return {"pages_read": pages, "areas": areas if areas is not None else {a: {"judgement": "sound", "reason": "Read in full, no remark"} for a in sv.AREAS}, "strengths": [], "findings": list(findings), "questions": [], **k}


@pytest.fixture()
def rev(tmp_path):
    r = sv.start(tmp_path, [M], "Writing hours", "A. Scholar")
    return tmp_path, list(range(1, r["pages"] + 1)), r


def test_leads_reach_the_right_area(rev):
    lead = rev[2]["leads"]
    assert any("1.40" in x["text"] for x in lead["statistics"]) and any("gap claim" in x["why"] or "novelty" in x["why"] for x in lead["gap"])
    assert any("list of references" in x["text"] for x in lead["citations"]) and set(lead) == set(sv.AREAS) and len(sv.AREAS) == 13


def test_a_point_must_stand_in_the_text(rev):
    f, pages, _ = rev
    r = sv.add(f, reading(pages, [point(), point("Same words again"), point("Invented words", quote="We asked every student twice about it"),
                                   {"title": "No ethics approval", "area": "methodology", "basis": "missing", "looked_for": ["ethics committee", "consent"], "severity": "critical", "why": "Nothing on approval was found there.", "revision": "Add the committee and the reference."}],
                          strengths=[{"text": "The sample size was planned in advance", "quote": "We planned the sample for a difference of 0.7 standard deviations"}, {"text": "A very large sample was used", "quote": "Ten thousand students took part here"}]))
    assert [x["id"] for x in r["saved"]] == ["R1"] and len(r["refused"]) == 4 and r["strengths"] == 1


def test_readiness_rule(rev):
    f, pages, _ = rev
    assert sv.status(f)["readiness"] == "review_incomplete"
    sv.add(f, reading(pages[:-1] or [], areas={}))
    assert sv.status(f)["readiness"] == "review_incomplete"
    sv.add(f, reading(pages))
    assert sv.status(f)["readiness"] == "no_open_point" and "not an approval" in sv.status(f)["because"]
    for sev, want, q in (("minor", "minor_revision", "Doctoral students often report that they put off writing"), ("moderate", "revision", "No advice on writing was given"), ("major", "major_revision", "Words written per month were reported by the students themselves"), ("critical", "not_ready", "have lasting benefits after the sessions end")):
        sv.add(f, reading(pages, [point(f"Point of weight {sev}", severity=sev, quote=q)]))
        assert sv.status(f)["readiness"] == want


def test_only_the_supervisor_decides(rev):
    f, pages, _ = rev
    sv.add(f, reading(pages, [point()]))
    assert code(sv.decide, f, "R1", "confirmed", "Claude") == "person_needed" and code(sv.decide, f, "R1", "dropped", "Dr Iyer") == "reason_required"
    assert code(sv.conclude, f, "Dr Iyer", "Ready after the changes above") == "points_undecided"
    assert code(sv.decide, f, "R1", "solved", "Dr Iyer", "It is fixed now") == "no_new_version"
    assert sv.decide(f, "R1", "confirmed", "Dr Iyer", severity="major")["severity"] == "major"
    sv.conclude(f, "Dr Iyer", "Revise the conclusions, then send again")
    assert sv.status(f)["supervisor_decision"]["by"] == "Dr Iyer" and sv.status(f)["readiness"] == "major_revision"


def test_new_version(rev):
    f, pages, _ = rev
    sv.add(f, reading(pages, [point()]))
    assert code(sv.revise, f, [M]) == "no_change"
    new = f / "v2.md"
    new.write_text(M.read_text(encoding="utf-8").replace("The results prove that shared writing hours raise productivity", "Attendance was associated with higher productivity"), encoding="utf-8")
    r = sv.revise(f, [new])
    assert r["points"][0]["text"] == "changed_or_removed" and sv.status(f)["readiness"] == "review_incomplete", "a new text has to be read again"
    sv.decide(f, "R1", "solved", "Dr Iyer", "Now worded as an association")
    assert sv.status(f)["solved"] == ["R1"]


@pytest.mark.parametrize("ext", ["md", "docx"])
def test_ten_parts(rev, ext):
    from phdri.documents import load

    f, pages, _ = rev
    sv.add(f, reading(pages, [point(), point("Records are not independent", "statistics", "major", "the 408 attendance records of the writing group were treated as independent observations")], questions=["Why was no measure taken before the sessions?"]))
    r = sv.report(f, f / f"review.{ext}")
    t = load(r["file"])["pages"][0]["text"]
    for h in ("1. Executive summary", "2. Research strengths", "3. Critical issues", "4. Methodological concerns", "5. Evidence gaps", "6. Citation issues", "7. Recommended revisions", "8. Priority classification", "9. Questions for the scholar", "10. Overall readiness assessment"):
        assert h in t, h
    assert "DRAFT" in t and "does not replace" in t and r["to_complete"] and t.count("R1. ") == 1


def test_with_an_evidence_record(tmp_path):
    e, s = tmp_path / "e", tmp_path / "s"
    evidence.start(e, "Writing hours")
    r = sv.start(s, [M], evidence=e)
    assert any("evidence record" in x["why"] for x in r["leads"]["findings"])


def test_command_line_and_damage(tmp_path, capsys):
    assert phd.main(["supervision", "status", str(tmp_path)]) == 1 and json.loads(capsys.readouterr().out)["error"]["code"] == "no_supervision"
    (tmp_path / "supervision.json").write_text("{}", encoding="utf-8")
    assert phd.main(["supervision", "status", str(tmp_path)]) == 1 and json.loads(capsys.readouterr().out)["error"]["code"] == "bad_format"
