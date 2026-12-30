"""Structure, packaging and documentation checks: what Claude loads must exist and be correct."""
import json
import re
import shlex
from pathlib import Path

import pytest
import yaml

import phd
from phdri import disciplines
from phdri.common import PhdriError

ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted((ROOT / "skills").iterdir())
NAMES = ["00-start-here", "01-topic-discovery", "02-literature-review", "03-paper-analysis", "04-methodology-designer", "05-statistical-analysis", "06-academic-writing",
         "07-citation-manager", "08-research-visualization", "09-thesis-development", "10-journal-publication", "11-viva-preparation", "12-supervisor-assistant",
         "13-knowledge-graph", "14-systematic-review", "15-meta-analysis", "16-qualitative-analysis", "17-reproducibility", "18-grant-intelligence",
         "19-laboratory-manager", "20-presentation-intelligence",
         "21-research-ethics-compliance", "22-research-data-management", "23-survey-questionnaire-designer", "24-academic-peer-review", "25-patent-ip-intelligence",
         "26-research-software-engineering", "27-simulation-modelling", "28-bibliometric-analysis", "29-gis-geospatial", "30-ai-model-evaluation",
         "31-academic-career-intelligence", "32-research-impact-assessment", "33-conference-collaboration", "34-academic-translation"]
GROUPS = "|".join(next(a for a in phd.build_parser()._actions if a.dest == "group").choices)
DOCS = [p for p in ROOT.rglob("*.md") if "node_modules" not in p.parts and "dist" not in p.parts]


def front(p):
    _, fm, body = p.read_text(encoding="utf-8").split("---", 2)
    return yaml.safe_load(fm), body


def test_start_here_and_all_thirty_four_skills():
    assert [s.name for s in SKILLS] == NAMES


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.name)
def test_skill(skill):
    fm, body = front(skill / "SKILL.md")
    assert fm["name"] == skill.name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm["name"]) and len(fm["name"]) <= 64
    assert 80 < len(fm["description"]) <= 1024 and not re.search("[<>]", fm["description"]) and "Use when" in fm["description"]
    assert 60 < len(body.splitlines()) < 500
    for must in ("core/principles.md", "core/academic-integrity.md"):
        assert must in body
    for d in ("references", "templates", "examples"):
        assert any(f.stat().st_size > 400 for f in (skill / d).glob("*.md")), d
    assert "llustrative" in " ".join(f.read_text(encoding="utf-8") for f in (skill / "examples").glob("*.md")).replace("ILLUSTRATIVE", "llustrative")


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.name)
def test_skill_links_resolve(skill):
    for f in skill.rglob("*.md"):
        text = f.read_text(encoding="utf-8")
        for ref in re.findall(r"`((?:references|templates|examples)/[\w./-]+\.\w+)`", text):
            assert (skill / ref).exists() or (ROOT / ref).exists(), f"{f}: {ref}"
        for ref in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.\w+)", text):
            assert (ROOT / ref).exists(), f"{f}: {ref}"
        for other in re.findall(r"`(\d\d-[a-z-]+)`", text):
            assert other in NAMES, f"{f}: {other}"


def commands():
    for f in DOCS:
        for line in f.read_text(encoding="utf-8").splitlines():
            for m in re.finditer(rf"phd\.py\"?\s+((?:{GROUPS})\s[^`]*)", line):
                yield f.relative_to(ROOT).as_posix(), m[1].strip()


def test_documented_commands_parse():
    """Every documented command must be accepted by the real argument parser."""
    bad, n = [], 0
    for f, text in commands():
        text = re.sub(r"\s+#.*$", "", text)
        text = re.sub(r"\[([^\]\"']*)\]", lambda m: m[1].split("|")[0], text).replace("…", "").rstrip(".,;:) ")
        if re.search(r"<[^>]*$|\\$", text):
            continue
        try:
            args = shlex.split(text)
        except ValueError:
            bad.append((f, text, "quoting"))
            continue
        if len(args) < 3 or not re.fullmatch(r"[a-z]+", args[1]) or args[1] in ("commands", "command", "tools"):
            continue
        fill = {"A": "quantitative", "ID": "medical-health", "N": "5", "E": "0.5", "K": "3", "M": "0.05", "Y": "2020", "D": "t_independent", "R": "student", "S": "apa", "ROLE": "student", "STYLE": "apa", "YEAR": "2020"}
        for i, a in enumerate(args):
            if i and args[i - 1].startswith("--"):
                args[i] = fill.get(a, a.split("|")[0])
        n += 1
        try:
            phd.build_parser().parse_args(args)
        except PhdriError as exc:
            bad.append((f, text, exc.message))
    assert n > 60 and not bad, "\n".join(map(str, bad))


def test_eight_packs_are_complete():
    ids = disciplines.list_packs()
    assert len(ids) == 8
    for i in ids:
        p = disciplines.load_pack(i)
        assert len(p["terminology"]) >= 15 and len(p["methodologies"]) >= 8 and len(p["analytical_methods"]) >= 8 and len(p["quality_checklist"]) >= 12
        for n in ("guide", "template", "workflow"):
            assert (ROOT / "disciplines" / i / f"{n}.md").stat().st_size > 1500, (i, n)


def test_every_json_and_yaml_file_parses():
    for f in ROOT.rglob("*"):
        if {".git", "dist"} & set(f.parts):
            continue
        if f.suffix == ".json":
            json.loads(f.read_text(encoding="utf-8"))
        if f.suffix in (".yaml", ".yml"):
            assert yaml.safe_load(f.read_text(encoding="utf-8")), f
    import jsonschema

    for s in (ROOT / "schemas").glob("*.json"):
        jsonschema.Draft202012Validator.check_schema(json.loads(s.read_text(encoding="utf-8")))


def test_manifest_versions_agree():
    from phdri import __version__

    m = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
    k = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    assert m["version"] == __version__ and k["plugins"][0]["name"] == m["name"] and k["plugins"][0]["source"] == "./"
    assert f"[{__version__}]" in (ROOT / "docs/CHANGELOG.md").read_text(encoding="utf-8")


def test_eval_cases_name_real_skills():
    cases = [d for d in (ROOT / "evals").iterdir() if d.is_dir() and d.name != "results"]
    text = "".join(g.read_text(encoding="utf-8") for g in (ROOT / "evals").glob("activate-*/graders/*.md"))
    assert len(cases) >= 18 and all(s.name in text for s in SKILLS)


def test_no_personal_data_or_secrets():
    rx = re.compile(r"gmail\.com|sk-[A-Za-z0-9]{20}|ghp_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|BEGIN (?:RSA |EC )?PRIVATE KEY")
    for f in ROOT.rglob("*"):
        if f.is_file() and not {".git", "dist", "__pycache__", ".pytest_cache", "results"} & set(f.parts) and f.name != "test_repository.py" and f.suffix != ".png":
            assert not rx.search(f.read_text(encoding="utf-8", errors="ignore")), f


def test_standalone_skill_zips(tmp_path):
    import zipfile

    import build_skills

    files = build_skills.build(tmp_path)
    import zipfile as _z
    assert max(len(_z.ZipFile(f).namelist()) for f in files) <= build_skills.MAX_FILES
    assert len(files) == len(SKILLS)
    for z in files:
        with zipfile.ZipFile(z) as a:
            names = a.namelist()
            top = {n.split("/")[0] for n in names}
            assert len(top) == 1
            root = top.pop()
            text = a.read(f"{root}/SKILL.md").decode()
            assert "CLAUDE_PLUGIN_ROOT" not in text
            for ref in re.findall(r"shared/([\w./-]+\.\w+)", text):
                assert f"{root}/shared/{ref}" in names, (z.name, ref)


def test_documents_match_the_code():
    """Pages of the new skills list exactly the commands that exist; the API page lists exactly the server tools; counts agree."""
    import argparse

    sub = lambda p: next((a.choices for a in p._actions if isinstance(a, argparse._SubParsersAction)), {})
    groups = {g: set(sub(p)) for g, p in sub(phd.build_parser()).items()}
    pages = {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "docs" / "skills").glob("[0-9]*.md")}
    assert set(pages) == set(NAMES[21:])
    for name, text in pages.items():
        said = re.findall(r"^\| `phd\.py (\w+) ([\w-]+)` \|", text, re.M)
        assert said and {c for _, c in said} == groups[said[0][0]], name
    table = (ROOT / "core" / "using-the-tools.md").read_text(encoding="utf-8")
    assert not [g for g in groups if f"| `{g}` |" not in table]
    code = (ROOT / "integrations" / "mcp_server.py").read_text(encoding="utf-8")
    tools = re.findall(r"^@tool\(.*\)\ndef (\w+)", code, re.M)
    api = (ROOT / "docs" / "API_DOCUMENTATION.md").read_text(encoding="utf-8")
    assert len(tools) == 40 and tools == re.findall(r"^\| `(\w+)` \| [^|]+ \| (?:yes|no|only)[^|]*\| (?:yes|no|if asked) \|$", api, re.M)
    n = sum(len(yaml.safe_load(f.read_text(encoding="utf-8"))) for f in (ROOT / "tests" / "benchmarks").glob("*.yaml"))
    matrix = (ROOT / "docs" / "FEATURE_MATRIX.md").read_text(encoding="utf-8")
    for label, value in (("Skills", len(SKILLS)), ("Command groups", len(groups)), ("Commands", sum(map(len, groups.values()))), ("Server tools", len(tools)), ("Workflows", len(list((ROOT / "core" / "workflows").glob("*.yaml")))), ("Reviewer agents", len(list((ROOT / "agents").glob("*.md")))),
                         ("Benchmark scenarios", n), ("Behaviour cases for Claude", len([d for d in (ROOT / "evals").iterdir() if (d / "prompt.md").is_file()]))):
        assert re.search(rf"^\| {label} \|.*\| {value} \|$", matrix, re.M), (label, value)
    assert f"{n} executable scenarios" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_paths_named_in_a_skill_exist_from_its_own_folder():
    """A file of the plugin outside the skill needs ${CLAUDE_PLUGIN_ROOT}, or Claude looks for it in the wrong place."""
    missing = []
    for s in sorted((ROOT / "skills").iterdir()):
        text = (s / "SKILL.md").read_text(encoding="utf-8")
        for p in re.findall(r"`((?:templates|references|schemas|core|disciplines|integrations)/[\w./-]+\.\w+)`", text):
            if not (s / p).is_file():
                missing.append(f"{s.name}: {p}")
        for p in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.\w+)", text):
            if not (ROOT / p).is_file():
                missing.append(f"{s.name}: {p}")
    assert not missing, missing
