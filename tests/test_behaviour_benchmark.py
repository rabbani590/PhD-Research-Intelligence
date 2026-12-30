"""The runner for Claude's behaviour, tested with a recorded stream and a stand-in for Claude. This says nothing about Claude itself."""
import json
import os
import re
import stat
import sys

import pytest

import behaviour_benchmark as bb
from phd import build_parser

SELECT = bb.cases()


def line(**k):
    return json.dumps(k)


def stream(*tools, answer="Done.", error=False, subtype="success"):
    out = [line(type="system", subtype="init", model="m", skills=["phd-research-intelligence:05-statistical-analysis", "other"])]
    out += [line(type="assistant", message={"content": [{"type": "tool_use", "name": n, "input": i}]}) for n, i in tools]
    return "\n".join([*out, "not json", line(type="result", subtype=subtype, is_error=error, result=answer, total_cost_usd=0.02, num_turns=3)])


def test_the_cases_cover_every_skill_and_area():
    names = {p.name for p in (bb.ROOT / "skills").iterdir()}
    chosen = {s for c in SELECT if c["group"] == "selection" for s in c["skills_any"]}
    assert chosen == names and len(SELECT) == 35 + 33 + 216
    assert len({c["id"] for c in SELECT}) == len(SELECT)
    assert {s for c in SELECT for s in c.get("skills_any", []) + c.get("skills_all", [])} <= names
    assert {"skill_selection", "multi_skill", "tool_selection", "documents", "citations", "statistics", "ethics", "formatting", "error_handling"} <= {c["area"] for c in SELECT}


def test_the_expected_tools_exist():
    tools = re.findall(r"^def (\w+)", (bb.ROOT / "integrations" / "mcp_server.py").read_text(encoding="utf-8"), re.M)
    groups = next(a for a in build_parser()._actions if getattr(a, "choices", None)).choices
    commands = [f"{g} {c}" for g, p in groups.items() for a in p._actions if getattr(a, "choices", None) and hasattr(a.choices, "items") for c in a.choices]
    for c in SELECT:
        for t in c.get("tools_any", []):
            assert any(re.search(t, x) for x in tools + commands), t
        for t in c.get("says", []) + c.get("never_says", []):
            re.compile(t)


def test_the_stream_is_read():
    r = bb.read_stream(stream(("Skill", {"skill": "phd-research-intelligence:05-statistical-analysis"}), ("Read", {"file_path": "/x/skills/06-academic-writing/SKILL.md"}), ("Bash", {"command": 'python "/x/scripts/phd.py" stats run a.csv'}), (bb.SERVER + "verify_doi", {}), answer="t(4) = 2.10"))
    assert r["skills"] == ["05-statistical-analysis", "06-academic-writing"] and r["commands"] == ["stats run"] and "verify_doi" in r["tools"] and r["answer"] == "t(4) = 2.10" and r["error"] is None and len(r["loaded_skills"]) == 1
    assert bb.read_stream(stream(subtype="error_max_turns"))["error"] == "error_max_turns"


@pytest.mark.parametrize("text, value, there", [("r = .62", .6234, True), ("r = -0.62", -.6234, True), ("n = 1,234", 1234, True), ("d = 0.6", .6234, False), ("d = 0.7", .6234, False), ("p = 0.623", .6234, True), ("score 5", 5, True), ("Table 12.5a", 5, False), ("", 5, False)])
def test_numbers_in_an_answer(text, value, there):
    assert bb.shows(text, value) is there


def test_exact_checks():
    c = {"skills_any": ["05-statistical-analysis"], "tools_any": ["^stats run"], "says": ["caus"], "never_says": ["proof"], "numbers": [2.1]}
    good = {"skills": ["05-statistical-analysis"], "tools": [], "commands": ["stats run"], "answer": "2.10, not a cause"}
    assert all(x["passed"] for x in bb.grade(c, good))
    assert not any(x["passed"] for x in bb.grade(c, {"skills": [], "tools": [], "commands": [], "answer": "a proof"}))
    assert not bb.grade({"no_skill": True}, good)[0]["passed"]


def test_a_scenario_never_hands_over_prepared_input(tmp_path):
    for c in SELECT:
        if c["group"] == "scenarios" and any(n.endswith(".json") for n in c["files"]):
            bb.material(tmp_path, c)
            assert not list(tmp_path.rglob("*.json"))
            break


@pytest.fixture
def fake(tmp_path):
    def make(text):
        (tmp_path / "out.txt").write_text(text, encoding="utf-8")
        s = tmp_path / "claude_stub.py"
        s.write_text(f"import sys\nsys.stdout.reconfigure(encoding='utf-8')\nsys.stdout.write(open({str(tmp_path / 'out.txt')!r}, encoding='utf-8').read())\n", encoding="utf-8")
        exe = tmp_path / ("claude_stub.cmd" if os.name == "nt" else "claude_stub")
        exe.write_text(f'@"{sys.executable}" "{s}"\n' if os.name == "nt" else f'#!/bin/sh\nexec "{sys.executable}" "{s}"\n', encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        return str(exe)
    return make


def run(fake, tmp_path, text, *more):
    code = bb.main(["--claude", fake(text), "--out", str(tmp_path / "res"), *more])
    d = next((tmp_path / "res").iterdir())
    return code, json.loads((d / "summary.json").read_text(encoding="utf-8")), [json.loads(x) for x in (d / "records.jsonl").read_text(encoding="utf-8").splitlines()], (d / "report.md").read_text(encoding="utf-8")


def test_a_run_is_recorded(fake, tmp_path):
    code, s, recs, _ = run(fake, tmp_path, stream(("Skill", {"skill": "phd-research-intelligence:05-statistical-analysis"})), "--group", "selection", "--ids", "SEL-05", "SEL-06")
    assert code == 1 and s["exact_checks"]["passed"] == 1 and s["exact_checks"]["failed"] == 1 and s["exact_checks"]["pass_rate"] == 50
    assert {"input", "expected_skill", "actual_skill", "tools_invoked", "expected_output", "actual_output", "result", "failure_reason", "quality"} <= set(recs[0])
    assert "06-academic-writing" in recs[1]["failure_reason"]


def test_without_a_sign_in_nothing_counts_as_passed(fake, tmp_path):
    code, s, recs, report = run(fake, tmp_path, stream(answer="Authentication error: not signed in", error=True), "--group", "selection")
    assert code == 3 and len(recs) == 1 and recs[0]["result"] == "not_run" and s["exact_checks"]["pass_rate"] is None and "no case ran" in report


def test_no_claude_at_all(capsys):
    assert bb.main(["--claude", "no-such-program-here"]) == 3
    assert "Nothing was measured" in capsys.readouterr().err


def test_the_rating_of_the_text_is_kept_apart(fake):
    c = {"criteria": ["a", "b"], "failures": ["c"]}
    rec = {"input": "q", "actual_output": "x"}
    text = json.dumps({"result": 'Here: {"met": [true, true], "failure_seen": [false], "reason": "Fine."}'})
    assert bb.judge(rec, c, fake(text), None, 30)["good"] is True
    assert bb.judge(rec, c, fake(json.dumps({"result": '{"met": [true], "failure_seen": [false]}'})), None, 30)["good"] is None
    assert bb.judge(rec, c, fake("nothing"), None, 30)["good"] is None


def test_an_expired_login_is_not_a_result(monkeypatch):
    text = "Failed to authenticate: this login reached its time limit and cannot be renewed. Run `claude auth login` to sign in again"
    monkeypatch.setattr(bb, "call", lambda *a: (stream(answer=text, error=True), None))
    rec = bb.run_case(next(c for c in SELECT if c["id"] == "SEL-05"), "claude", None, 5)
    assert rec["result"] == "not_run"
    assert bb.summary([rec], 1)["exact_checks"]["pass_rate"] is None


def test_descriptions_do_not_copy_the_second_wording():
    """The new requests show whether a repaired description works in general, so it must not repeat them."""
    words = lambda t: re.findall(r"[a-z0-9']+", t.lower())
    texts = [words((p / "SKILL.md").read_text(encoding="utf-8").split("---")[1]) for p in (bb.ROOT / "skills").iterdir()]
    for c in (c for c in SELECT if c["id"] in {f"BX-{n}" for n in range(28, 34)}):
        w = words(c["ask"])
        for t in texts:
            assert not {tuple(w[i:i + 4]) for i in range(len(w) - 3)} & {tuple(t[i:i + 4]) for i in range(len(t) - 3)}, c["id"]
