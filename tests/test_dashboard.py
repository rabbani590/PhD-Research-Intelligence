import json
import re

import pytest

from phdri import dashboard, project as P, secure
from phdri.common import PhdriError

DAY = "2026-06-01"


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.setenv("PHDRI_PASSPHRASE", "correct horse battery staple")
    d = tmp_path / "p"
    d.mkdir()
    P.init(d, "Heat <script>alert(1)</script>")
    return d


def test_empty_project_shows_no_progress(proj):
    d = dashboard.collect(proj, "student", today=DAY)
    assert all(d[k] is None for k in ("stage", "milestones", "chapters", "datasets", "publications", "literature", "workflow", "reproducibility")) and d["alerts"] == []
    text = dashboard.page(d)
    assert text.count("Not recorded") == 5 and "%" not in re.sub(r"<style>.*?</style>", "", text, flags=re.S) and "<script>alert" not in text


def test_counts_and_alerts_come_from_records(proj):
    P.add(proj, "student", "milestone", {"title": "Ethics", "due": "2026-05-31"})
    P.add(proj, "student", "milestone", {"title": "Fieldwork", "due": "2026-06-10", "status": "in_progress"})
    P.add(proj, "student", "chapter", {"title": "Intro", "status": "complete"})
    P.add(proj, "student", "chapter", {"title": "Methods", "status": "drafting"})
    P.add(proj, "student", "question", {"text": "Does shade help?", "status": "needs_evidence"})
    P.add(proj, "student", "note", {"text": "private worry"})
    d = dashboard.collect(proj, "supervisor", today=DAY)
    assert (d["chapters"]["done"], d["chapters"]["recorded"]) == (1, 2) and d["stage"]["text"] == "Fieldwork"
    assert [a["level"] for a in d["alerts"]] == ["late", "evidence", "soon"] and "1 day ago" in d["alerts"][0]["text"]
    out = dashboard.write(d, proj / "d.html")
    assert out["private_items_hidden"] and "private worry" not in (proj / "d.html").read_text(encoding="utf-8")
    dashboard.write(d, proj / "d.html")  # its own page may be rebuilt
    (proj / "mine.html").write_text("mine")
    assert code(dashboard.write, d, proj / "mine.html") == "would_overwrite" and code(dashboard.collect, proj, "student", today="soon") == "invalid_input"


def test_quiet_chapter(proj):
    P.add(proj, "student", "chapter", {"title": "Methods", "status": "drafting"})
    assert "no recorded change" in dashboard.collect(proj, "student", today="2099-01-01")["alerts"][0]["text"]


def test_review_in_the_folder(proj):
    from phdri import sysreview

    (proj / "review").mkdir()
    (proj / "review" / "review.json").write_text("{}")
    d = dashboard.collect(proj, "student", today=DAY)
    assert d["literature"] is None and d["could_not_read"][0]["part"] == "literature review"  # damage is reported, not hidden
    (proj / "review" / "review.json").unlink()
    sysreview.init(proj / "review", {"title": "R", "question": "Does shade help?", "reviewers": ["Ann", "Bo"], "criteria": [{"id": "I1", "kind": "include", "text": "people"}, {"id": "E1", "kind": "exclude", "text": "animals"}]})
    d = dashboard.collect(proj, "student", today=DAY)
    assert (d["literature"]["records"], d["literature"]["included_studies"], d["literature"]["last_search"]) == (0, 0, None) and "date not recorded" in dashboard.page(d)


def test_history_keeps_old_wording_and_needs_a_reason(proj):
    q = P.add(proj, "student", "question", {"text": "Why?"})["id"]
    assert code(P.update, proj, "student", q, {"text": "How?"}) == "reason_required"
    P.update(proj, "student", q, {"text": "How?", "why": "Pilot showed it"})
    h = P.history(proj, "student", q)["changes"]
    assert h[0]["changes"]["text"] == ["Why?", "How?"] and h[0]["why"] == "Pilot showed it" and "why" not in P.show(proj, "student")["items"][0]
    assert code(P.update, proj, "student", q, {"history": []}) == "invalid_input"
    n = P.add(proj, "student", "note", {"text": "secret"})["id"]
    P.update(proj, "student", n, {"text": "open", "private": False})
    assert "secret" not in json.dumps(P.show(proj, "supervisor")) + json.dumps(P.history(proj, "supervisor"))
    assert code(P.update, proj, "supervisor", q, {"status": "answered"}) == code(P.add, proj, "supervisor", "chapter", {"title": "x"}) == "permission_denied"
    assert code(P.add, proj, "student", "issue", {"text": "x"}) == "invalid_input"


def test_share_leaves_private_notes_out(proj, tmp_path):
    P.add(proj, "student", "note", {"text": "about my supervisor"})
    P.add(proj, "student", "decision", {"text": "Use interviews"})
    r = P.share(proj, "student", tmp_path / "s.enc")
    assert r["left_out"] == 1 and b"interviews" not in (tmp_path / "s.enc").read_bytes()
    secure.decrypt(tmp_path / "s.enc", tmp_path / "s.json")
    text = (tmp_path / "s.json").read_text(encoding="utf-8")
    assert "Use interviews" in text and "about my supervisor" not in text and code(P.share, proj, "supervisor", tmp_path / "t.enc") == "permission_denied"


def test_lock_and_unlock(proj, monkeypatch):
    before = {f.name: f.read_bytes() for f in (proj / ".phd-research").iterdir()}
    secure.lock(proj)
    assert not (proj / ".phd-research").exists() and b"alert" not in (proj / "phd-research.locked").read_bytes() and code(P.show, proj, "student") == "no_project"
    monkeypatch.setenv("PHDRI_PASSPHRASE", "some other passphrase")
    assert code(secure.unlock, proj) == "wrong_passphrase" and (proj / "phd-research.locked").exists()
    monkeypatch.setenv("PHDRI_PASSPHRASE", "correct horse battery staple")
    secure.unlock(proj)
    assert {f.name: f.read_bytes() for f in (proj / ".phd-research").iterdir()} == before and not (proj / "phd-research.locked").exists()


def test_encryption_failures(tmp_path, monkeypatch):
    f = tmp_path / "a.txt"
    f.write_text("participants")
    monkeypatch.setenv("PHDRI_PASSPHRASE", "short")
    assert code(secure.encrypt, f) == "weak_passphrase"
    monkeypatch.setenv("PHDRI_PASSPHRASE", "long enough phrase")
    secure.encrypt(f)
    assert f.exists() and code(secure.encrypt, f) == "would_overwrite" and code(secure.decrypt, f, tmp_path / "x") == "bad_format"
    b = bytearray((tmp_path / "a.txt.enc").read_bytes())
    b[-20] ^= 1
    (tmp_path / "a.txt.enc").write_bytes(b)
    assert code(secure.decrypt, tmp_path / "a.txt.enc", tmp_path / "x") == "wrong_passphrase" and not (tmp_path / "x").exists()


def test_damaged_records_give_a_clear_error(tmp_path):
    import phd
    from phdri import lab, workflow

    d = tmp_path / ".phd-research"
    d.mkdir()
    (d / "workflow.json").write_text("{}")
    (d / "lab.jsonl").write_text("")
    assert code(workflow.status, tmp_path) == "invalid_input" and code(lab.status, tmp_path) == "record_altered" and not lab.verify(tmp_path)["intact"]
    (tmp_path / "x.json").write_text("[]")
    for cmd in (["lit", "gaps"], ["lit", "kappa"], ["journal", "assess"]):
        assert phd.main([*cmd, str(tmp_path / "x.json")]) == 1
    assert phd.main(["stats", "power", "--design", "cluster", "--effect", "0.5", "--extra", '{"cluster_size": NaN, "icc": 0.1}']) == 1


def test_counts_are_kept_between_sessions(proj, tmp_path):
    P.add(proj, "student", "chapter", {"title": "Intro", "status": "drafting"})
    P.add(proj, "student", "note", {"text": "private worry"})
    first = dashboard.keep(proj, today="2026-05-01")
    assert first["kept"]["chapters complete"] == 0 and first["kept"]["milestones approved"] is None
    P.update(proj, "student", dashboard.collect(proj, "student")["chapters"]["items"][0]["id"], {"status": "complete"})
    dashboard.keep(proj, today=DAY)
    assert dashboard.keep(proj, today=DAY)["days"] == 2
    log = proj / ".phd-research" / "progress.jsonl"
    log.write_text(log.read_text() + "damaged\n[]\n", encoding="utf-8")
    d = dashboard.collect(proj, "student", today=DAY)
    assert [r["chapters complete"] for r in d["progress"]] == [0, 1] and "Progress over time" in dashboard.page(d) and "private" not in log.read_text()


def test_defence_and_gaps_are_shown(proj, tmp_path):
    from phdri import defence, gapengine

    (tmp_path / "m.md").write_text("Our results prove that shade cools every city in the world.", encoding="utf-8")
    defence.start(proj / "defence", [tmp_path / "m.md"])
    defence.add(proj / "defence", {"reviewer": "conclusions", "pages_read": [1], "findings": [{"title": "Too wide", "basis": "quote", "quote": "shade cools every city in the world", "severity": "critical", "why": "One city was studied, not all.", "question": "Why every city?", "to_resolve": "Limit the claim to the city."}]})
    study = lambda i, n: {"id": f"S{i}", "checked_by": "Ana", "limitations": [{"text": "The sample was small.", "page": n}]}
    r = gapengine.analyse({"question": "shade", "studies": [study(1, 4), study(2, 9)]}, today=DAY)
    gapengine.save(r, proj / "gaps.json")
    d = dashboard.collect(proj, "student", today=DAY)
    assert d["defence"]["unresolved"]["critical"] == 1 and any("critical challenge" in a["text"] for a in d["alerts"]) and d["gaps"]["by_grade"]["unsupported"] == 1
    assert "Defence Mode" in dashboard.page(d) and "Research gaps" in dashboard.page(d)
    assert dashboard.collect(proj, "supervisor", today=DAY)["defence"] is None
    (proj / "gaps.json").write_text('{"gaps": 3}')
    assert dashboard.collect(proj, "student", today=DAY)["could_not_read"][0]["part"] == "research gaps"
