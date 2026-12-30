"""The pilot kit. All answers here are made up for the test (ILLUSTRATIVE) and are no pilot result."""
import re
from pathlib import Path

import docx
import pytest

from phdri import pilot
from phdri.common import PhdriError

ROOT = Path(__file__).resolve().parents[1]


def filled(tmp_path, role, code, name=None, consent="Yes", **a):
    p = tmp_path / (name or f"{code}.docx")
    pilot.form(role, p)
    d = docx.Document(str(p))
    for t in d.tables:
        for r in t.rows:
            k = r.cells[0].text
            v = {"A1": code, "A2": consent, **a}.get(k)
            if v is not None:
                r.cells[2].text = str(v)
    d.save(p)
    return p


@pytest.mark.parametrize("role", list(pilot.ROLES))
def test_the_shipped_forms_are_current(role, tmp_path):
    pilot.form(role, tmp_path / "f.docx")
    read = lambda p: [[c.text for c in r.cells] for t in docx.Document(str(p)).tables for r in t.rows]
    text = lambda p: [x.text for x in docx.Document(str(p)).paragraphs]
    assert read(tmp_path / "f.docx") == read(ROOT / "pilot" / "forms" / f"{role}.docx") and text(tmp_path / "f.docx") == text(ROOT / "pilot" / "forms" / f"{role}.docx")
    assert len({q[0] for q in pilot.questions(role)}) == len(pilot.questions(role))


def test_forms_become_ratings_problems_and_a_report(tmp_path):
    a = filled(tmp_path, "scholar", "PS-01", R1=4, R3=2, R5="na", T1M="20 min", T1U=60, T2M=30, T2U=20, C1=5, C2=1, P1A="Check my | references", P1B="It named a wrong journal", P1E=4, P2B="Slow", I1="Write to me at a.b@example.org", W1="Yes, for checking")
    b = filled(tmp_path, "supervisor", "SU-01", R1=5, R3="good", C1=2, C2=9)
    r = pilot.collect(tmp_path / "p", [a, b])
    assert len(r["added"]) == 2 and r["issues"] == 2 and not r["refused"]
    assert r["added"][0]["personal_removed"][0]["what"] == "email address" and {u["question"] for u in r["added"][1]["unclear"]} == {"R3", "C2"}
    s = pilot.summary(tmp_path / "p")
    assert next(x for x in s["ratings"] if x["id"] == "R3") | {"area": ""} == {"id": "R3", "area": "", "n": 1, "median": 2, "lowest": 2, "highest": 2, "low_ratings": 1}
    assert s["time"]["median_minutes_saved"] == 15 and s["time"]["tasks_slower_with_plugin"] == 1 and s["references"] == {"checked_by_hand": 5, "wrong": 1, "share_wrong_percent": 20.0}
    assert s["issues"]["by_priority"]["critical"] == 1 and s["issues"]["open_critical_or_high"] == ["PI-001"]
    out = tmp_path / "r.md"
    pilot.report(tmp_path / "p", out)
    t = out.read_text(encoding="utf-8")
    assert "example.org" not in t and "PS-01" not in t and "SU-01" not in t and "wrong journal" in t


def test_no_form_no_result(tmp_path):
    s = pilot.summary(tmp_path)
    assert s["people"] == 0 and "no pilot result" in s["reading"] and all(x["median"] is None for x in s["ratings"])
    pilot.report(tmp_path, tmp_path / "r.md")
    assert "Ratings" not in (tmp_path / "r.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("code, consent, more, why", [("PS-01", "", {"R1": 3}, "does not say yes"), ("PS-01", "no", {"R1": 3}, "does not say yes"), ("Ana Silva", "yes", {"R1": 3}, "no valid code"), ("PS-01", "yes", {}, "no answers")])
def test_a_form_that_must_not_count(tmp_path, code, consent, more, why):
    f = filled(tmp_path, "scholar", code, "f.docx", consent, **more)
    r = pilot.collect(tmp_path / "p", [f])
    assert not r["added"] and why in r["refused"][0]["why"] and r["forms"] == 0


def test_markdown_form_twice_and_withdrawal(tmp_path):
    f = tmp_path / "f.md"
    pilot.form("reviewer", f)
    t = f.read_text(encoding="utf-8")
    for k, v in {"A1": "AR-02", "A2": "yes", "R2": "3", "P1B": "Wrong \\| page"}.items():
        t = re.sub(rf"(?m)^(\| {k} \|.*\|)  \|$", lambda m: f"{m[1]} {v} |", t)
    f.write_text(t, encoding="utf-8")
    p = tmp_path / "p"
    assert pilot.collect(p, [f])["issues"] == 1 and "already" in pilot.collect(p, [f])["refused"][0]["why"]
    assert pilot.withdraw(p, "ar-02")["problems_deleted"] == 1
    assert pilot.summary(p)["people"] == 0 and "page" not in (p / "pilot.json").read_text(encoding="utf-8")
    with pytest.raises(PhdriError):
        pilot.withdraw(p, "AR-02")


def test_a_problem_is_closed_only_with_a_reason(tmp_path):
    p = tmp_path / "p"
    pilot.collect(p, [filled(tmp_path, "assistant", "RA-01", P1B="Lost a row", P1E=2)])
    for bad in ({"status": "fixed"}, {"status": "done"}, {"status": "retested", "note": "works again now"}, {"priority": "urgent"}):
        with pytest.raises(PhdriError):
            pilot.issue(p, "PI-001", **bad)
    pilot.issue(p, "PI-001", "reproduced")
    pilot.issue(p, "PI-001", "fixed", "Reader changed in 3.1.0")
    x = pilot.issue(p, "PI-001", "retested", "RA-01 tried it again")
    assert [h["status"] for h in x["history"]] == ["new", "reproduced", "fixed", "retested"]


def test_the_answers_in_the_guide_are_right():
    from phdri import stats
    g = (ROOT / "pilot" / "ORGANISER_GUIDE.md").read_text(encoding="utf-8")
    r = stats.run("t_independent", {"outcome": "score", "group": "group"}, path=str(ROOT / "pilot" / "sample" / "scores.csv"))
    assert f"t({r['df']:.1f}) = {r['statistic']['t']:.2f}, {r['p_text']}" in g and f"g = {abs(r['effect_size']['hedges_g']):.2f}" in g
    assert (ROOT / "pilot/sample/manuscript.md").read_text(encoding="utf-8") == (ROOT / "tests/data/defence/manuscript.md").read_text(encoding="utf-8")
