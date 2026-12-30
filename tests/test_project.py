import json

import pytest

from phdri import project as P
from phdri import workflow as W
from phdri.common import PhdriError


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def proj(tmp_path):
    P.init(tmp_path, "My thesis")
    return tmp_path


def test_permissions(proj):
    m = P.add(proj, "student", "milestone", {"title": "Chapter 1", "due": "2026-01-10"})["id"]
    n = P.add(proj, "student", "note", {"text": "worried about supervisor"})["id"]
    d = P.add(proj, "student", "decision", {"text": "Use interviews"})["id"]
    assert code(P.update, proj, "student", m, {"status": "approved"}) == "permission_denied"
    assert code(P.add, proj, "student", "milestone", {"title": "x", "status": "approved"}) == "permission_denied"
    assert code(P.add, proj, "student", "feedback", {"text": "great"}) == "permission_denied"
    assert code(P.update, proj, "supervisor", d, {"text": "Use survey"}) == "permission_denied"
    assert code(P.update, proj, "supervisor", m, {"title": "x"}) == "permission_denied"
    assert code(P.update, proj, "supervisor", m, {"status": "approved"}) == "invalid_state"
    assert code(P.update, proj, "supervisor", n, {"text": "x"}) == "not_found"
    assert code(P.export, proj, "supervisor", proj / "x.json") == code(P.erase, proj, "supervisor", "My thesis") == "permission_denied"
    P.update(proj, "student", m, {"status": "submitted"})
    assert P.update(proj, "supervisor", m, {"status": "approved", "comment": "Good"})["status"] == "approved"
    f = P.add(proj, "supervisor", "feedback", {"text": "Tighten section 2"})["id"]
    assert code(P.update, proj, "student", f, {"text": "All fine"}) == "permission_denied"
    assert P.update(proj, "student", f, {"status": "addressed", "response": "Done"})["response"] == "Done"
    assert P.report(proj, "student")["progress_pct"] == 100


def test_private_notes_hidden(proj):
    P.add(proj, "student", "note", {"text": "SECRET-PRIVATE"})
    P.add(proj, "student", "note", {"text": "open note", "visibility": "shared"})
    for view in (P.show(proj, "supervisor"), P.report(proj, "supervisor")):
        assert "SECRET-PRIVATE" not in json.dumps(view)
    assert "open note" in json.dumps(P.show(proj, "supervisor")) and "SECRET-PRIVATE" in json.dumps(P.show(proj, "student"))


def test_report_export_erase(proj):
    P.add(proj, "student", "milestone", {"title": "Late", "due": "2026-01-01"})
    P.add(proj, "student", "action", {"title": "Email library", "due": "2026-03-01"})
    r = P.report(proj, "student", today="2026-02-01")
    assert [o["title"] for o in r["overdue"]] == ["Late"] and len(r["open_actions"]) == 1
    P.export(proj, "student", proj / "copy.json")
    assert code(P.erase, proj, "student", "wrong") == "not_confirmed"
    P.erase(proj, "student", "My thesis")
    assert not P.store(proj, False).exists() and (proj / "copy.json").exists()


def test_validation_and_audit(proj):
    assert code(P.add, proj, "student", "milestone", {"title": "x", "due": "2026-02-31"}) == "invalid_input"
    assert code(P.add, proj, "student", "note", {"id": "N1", "text": "x"}) == "invalid_input"
    assert code(P.add, proj, "student", "milestone", {"title": "x", "status": "finished"}) == "invalid_input"
    assert code(P.init, proj, "again") == "project_exists"
    P.add(proj, "student", "note", {"text": "PRIVATE-WORDS"})
    audit = json.loads(P.store(proj).read_text())["audit"]
    assert [a["action"] for a in audit] == ["init", "add note"] and "PRIVATE-WORDS" not in json.dumps(audit)
    assert (proj / ".phd-research" / ".gitignore").read_text() == "*\n"


def test_workflows_load_and_link_to_skills():
    assert {"lifecycle", "systematic-review", "empirical-paper", "thesis-finalisation"} <= set(W.load_all())


def test_plan_respects_approach():
    ids = lambda **k: {s["id"] for s in W.plan("lifecycle", **k)["steps"]}
    qual, quant, theory = ids(approach="qualitative"), ids(approach="quantitative"), ids(approach="theoretical", human=False)
    assert "analyse_quant" not in qual and "analyse_qual" in qual and "analyse_quant" in quant
    assert "develop_theory" in theory and "ethics" not in theory and "ethics" in qual
    p = W.plan("lifecycle", approach="qualitative")
    assert p["question"] and any("Not used for qualitative" in s["reason"] for s in p["skipped"])
    assert code(W.plan, "lifecycle", approach="vibes") == "invalid_input" and code(W.plan, "nope", approach="mixed") == "unknown_workflow"


def test_gates(tmp_path):
    W.plan("thesis-finalisation", approach="mixed", folder=tmp_path)
    f = tmp_path / "r.md"
    f.write_text("report")
    assert code(W.complete, tmp_path, "supervisor", {"supervisor_feedback": f}) == "prerequisite_missing"
    assert code(W.complete, tmp_path, "check") == "artifact_required"
    W.complete(tmp_path, "check", {"consistency_report": f})
    assert code(W.complete, tmp_path, "supervisor") == "artifact_required"
    W.complete(tmp_path, "supervisor", {"supervisor_feedback": f})
    W.complete(tmp_path, "references", {"reference_audit": f})
    assert code(W.complete, tmp_path, "revise", {"final_thesis": f}) == "confirmation_required"
    assert W.complete(tmp_path, "revise", {"final_thesis": f}, "Asha")["ready"] == ["viva"]
    f.write_text("edited")
    s = W.status(tmp_path)
    assert not s["complete"] and all(c["problem"] == "changed since completion" for c in s["changed_artifacts"])


def test_private_flag_controls_what_the_supervisor_sees(tmp_path):
    P.init(tmp_path, "T")
    P.add(tmp_path, "student", "note", {"text": "secret worry", "private": True})
    P.add(tmp_path, "student", "note", {"text": "default is private"})
    shared = P.add(tmp_path, "student", "note", {"text": "open note", "private": False})
    seen = str(P.show(tmp_path, "supervisor")) + str(P.report(tmp_path, "supervisor"))
    assert "open note" in seen and "secret worry" not in seen and "default is private" not in seen
    P.update(tmp_path, "student", shared["id"], {"private": True})
    assert "open note" not in str(P.show(tmp_path, "supervisor"))
    with pytest.raises(PhdriError):
        P.add(tmp_path, "student", "action", {"title": "x", "private": True})
