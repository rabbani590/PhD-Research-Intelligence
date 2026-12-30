"""Quality evaluation: heavy faults are found, good writing alone verifies nothing."""
from pathlib import Path

import pytest

from phdri import quality as q
from phdri.common import PhdriError

M = Path(__file__).parent / "data" / "defence" / "manuscript.md"
CLEAN = "# Notes\n\nWe interviewed twelve teachers in Pune. The ethics committee approved the study (reference 2026-14) and all gave consent. We selected schools by size. The protocol is in the appendix, and data are available from the repository. The main limitation is the single city.\n"


def rating(score=5, by="Dr Iyer", role="supervisor", dims=q.DIMENSIONS, **k):
    return {"by": by, "role": role, "ratings": {d: {"score": score, "reason": "Read in full against the sources", **k} for d in dims}}


def code(fn, *a):
    with pytest.raises(PhdriError) as e:
        fn(*a)
    return e.value.code


def test_faults_are_found_and_beat_a_kind_reader(tmp_path):
    s = q.start(tmp_path, M)
    d = {r["dimension"]: r for r in s["dimensions"]}
    assert d["academic_accuracy"]["heavy_findings"] >= 1 and d["evidence_quality"]["program_findings"] >= 2 and s["outcome"] == "problems_found"
    s = q.rate(tmp_path, rating())
    assert s["outcome"] == "problems_found" and next(r for r in s["dimensions"] if r["dimension"] == "academic_accuracy")["conflict"]


def test_never_verified(tmp_path):
    (tmp_path / "a.md").write_text(CLEAN, encoding="utf-8")
    assert q.start(tmp_path, tmp_path / "a.md")["outcome"] == "not_fully_evaluated"
    s = q.rate(tmp_path, rating(by="Claude", role="ai"))
    assert s["outcome"] == "not_fully_evaluated" and {r["state"] for r in s["dimensions"]} == {"rated_by_ai_only"}
    s = q.rate(tmp_path, rating())
    assert s["outcome"] == "no_problem_found_by_these_readers" and s["verified"] is False
    s = q.rate(tmp_path, rating(2, "Dr Das", dims=["clarity"]))
    assert s["outcome"] == "problems_found" and next(r for r in s["dimensions"] if r["dimension"] == "clarity")["disagreement"]
    r = q.report(tmp_path, tmp_path / "r.md")
    assert r["open"] == [] and "Scores by people" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_refusals(tmp_path):
    (tmp_path / "a.md").write_text(CLEAN, encoding="utf-8")
    q.start(tmp_path, tmp_path / "a.md")
    assert code(q.start, tmp_path, tmp_path / "a.md") == "would_overwrite"
    assert code(q.rate, tmp_path, rating(by="Claude")) == "person_needed"
    assert code(q.rate, tmp_path, rating(quote="We interviewed ninety teachers")) == "quotation_not_found"
    assert code(q.rate, tmp_path, rating(9)) == "invalid_input"
    (tmp_path / "a.md").write_text(CLEAN + "More.", encoding="utf-8")
    assert code(q.rate, tmp_path, rating()) == "file_changed"
    assert code(q.show, tmp_path / "none") == "no_evaluation"
