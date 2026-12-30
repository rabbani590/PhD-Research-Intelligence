"""Every skill says when it is used, asks little, names one result, and copes with missing tools or files."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted((ROOT / "skills").iterdir())
NUMBERS = {s.name[:2] for s in SKILLS}
SIMILAR = [("02", "14", "15", "28"), ("06", "09"), ("11", "24", "12"), ("05", "30"), ("21", "22", "23")]


def read(s):
    _, fm, body = (s / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
    return yaml.safe_load(fm)["description"], body


def part(body, head):
    m = re.search(rf"^## {head}\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    assert m, head
    return m[1]


BY = {s.name[:2]: s for s in SKILLS}


def test_all_descriptions_fit_the_list_that_claude_loads():
    """Claude Code gives the list 1% of the context window, about 8,000 characters at 200,000 tokens, and drops descriptions beyond that."""
    assert sum(len(f"- phd-research-intelligence:{s.name}: ") + len(read(s)[0]) for s in SKILLS) <= 8000


@pytest.mark.parametrize("s", [s for s in SKILLS if s.name[:2] != "00"], ids=lambda s: s.name)
def test_review_points(s):
    desc, body = read(s)
    assert "Use when" in desc
    others = re.findall(r": (\d\d)\b", desc)
    assert others and set(others) <= NUMBERS - {s.name[:2]}
    q = part(body, "First questions")
    assert re.findall(r"^(\d)\. ", q, re.M) == ["1", "2", "3"] and "already answer" in q
    assert part(body, "Outputs").strip().startswith("**Main result:**")
    f = part(body, "If something is missing")
    assert all(re.search(rf"- \*\*{w}:\*\* \w", f) for w in ("Python", "Internet", "Files"))
    assert len(body.splitlines()) <= 160


@pytest.mark.parametrize("group", SIMILAR, ids="-".join)
def test_similar_skills_send_to_each_other(group):
    for a in group:
        desc, body = read(BY[a])
        which = re.search(r"- \*\*Which skill\?\*\* (.*)", body)[1]
        assert set(re.findall(r"`(\d\d)-", which)) & set(group) - {a}
        assert set(re.findall(r": (\d\d)\b", desc)) & set(group) - {a}


def words(t):
    return re.findall(r"[a-z0-9']+", t.lower())


def test_descriptions_do_not_copy_the_test_questions():
    """A description that repeats a test question would make the measured selection worthless."""
    for d in (ROOT / "evals").glob("activate-*"):
        w = words((d / "prompt.md").read_text(encoding="utf-8").split("---", 2)[2])
        runs = {tuple(w[i:i + 4]) for i in range(len(w) - 3)}
        for s in SKILLS:
            v = words(read(s)[0])
            assert not runs & {tuple(v[i:i + 4]) for i in range(len(v) - 3)}, (d.name, s.name)

def test_start_here_asks_three_things_and_hands_over():
    desc, body = read(BY["00"])
    q = part(body, "First questions")
    found = re.findall(r"^\d\. (.*)", q, re.M)
    assert len(found) == 3 and all(any(w in x.lower() for x in found) for w in ("field", "stage", "deadline"))
    assert "names no task" in desc and "Use when" in desc
    first = part(body, r"Is this the right skill\?")
    assert "names a task" in first and "without a question" in first
    assert "one step" in part(body, "Workflow").lower()
    named = set(re.findall(r"`(\d\d)-", (BY["00"] / "references" / "which-step.md").read_text(encoding="utf-8")))
    assert named == NUMBERS - {"00"}, "every skill can be reached"
    assert len(body.splitlines()) <= 100


# With many other skills installed, Claude Code cuts each description. On one computer with 209 skills, 51 to 57 characters were left.
START = {"00": "lost", "01": "topic", "02": "literature review", "03": "summarise.*paper", "04": "design.*study", "05": "statistic", "06": "edit.*sentence", "07": "references", "08": "figures", "09": "thesis",
         "10": "journal.*offers", "11": "viva", "12": "supervision", "13": "links between papers", "14": "screen.*systematic", "15": "meta-analysis", "16": "interview", "17": "repeat", "18": "funding", "19": "laboratory",
         "20": "slides.*posters.*without", "21": "ethics.*consent", "22": "research data", "23": "questionnaires", "24": "peer review", "25": "patents", "26": "code", "27": "simulation", "28": "bibliometrics", "29": "maps.*coordinates",
         "30": "machine-learning", "31": "job.*cv", "32": "impact", "33": "conferences", "34": "translate"}


@pytest.mark.parametrize("n", sorted(NUMBERS))
def test_the_first_words_are_enough(n):
    assert re.search(START[n], read(BY[n])[0][:50], re.I), read(BY[n])[0][:50]


def test_the_server_tells_claude_to_load_the_skill():
    """The instructions of the server are not cut when the list of skills is long."""
    text = (ROOT / "integrations" / "mcp_server.py").read_text(encoding="utf-8")
    assert re.search(r"load the matching skill .* before you answer", text)
