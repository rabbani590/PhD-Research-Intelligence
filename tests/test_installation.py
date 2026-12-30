"""Integration: a real installation in Claude Code, and every server tool called over a real connection.

The first part needs the program `claude` but no sign-in: Claude Code names the skills and server tools it loaded before it asks a model.
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {p.name for p in (ROOT / "skills").iterdir() if p.is_dir()}
CLAUDE = shutil.which("claude")
PLUGIN = "phd-research-intelligence"


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    if not CLAUDE:
        pytest.skip("Claude Code is not installed")
    home = tmp_path_factory.mktemp("claude")
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(home / "config"), "PHDRI_PYTHON": sys.executable, "PHDRI_OFFLINE": "1"}
    go = lambda *a, cwd=home: subprocess.run([CLAUDE, *a], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300, stdin=subprocess.DEVNULL)
    r = go("plugin", "marketplace", "add", str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
    r = go("plugin", "install", f"{PLUGIN}@phd-research")
    assert r.returncode == 0, r.stdout + r.stderr
    return go


def test_the_manifest_is_valid():
    if not CLAUDE:
        pytest.skip("Claude Code is not installed")
    r = subprocess.run([CLAUDE, "plugin", "validate", str(ROOT), "--strict"], capture_output=True, text=True, encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout + r.stderr


def test_claude_loads_every_skill_and_tool(installed):
    out = installed("-p", "hello", "--output-format", "stream-json", "--verbose", "--max-turns", "1").stdout
    first = next(json.loads(x) for x in out.splitlines() if '"subtype":"init"' in x)
    assert {s.split(":")[1] for s in first["skills"] if s.startswith(PLUGIN + ":")} == SKILLS
    server = next(s for s in first["mcp_servers"] if "phd-research" in s["name"])
    if server["status"] == "pending":  # Claude Code may start a slow server in the background
        assert "phd-research" in installed("mcp", "list").stdout
    else:
        assert server["status"] == "connected"
        assert len([t for t in first["tools"] if t.startswith("mcp__plugin_phd-research-intelligence_phd-research__")]) == 40


def test_it_can_be_removed_and_leaves_the_project_alone(installed):
    before = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    assert PLUGIN in installed("plugin", "list").stdout
    assert installed("plugin", "uninstall", f"{PLUGIN}@phd-research").returncode == 0
    assert f"{PLUGIN}@" not in installed("plugin", "list").stdout
    assert subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout == before


def _value(s: dict, defs: dict, folder: str):
    s = defs[s["$ref"].split("/")[-1]] if "$ref" in s else s
    if "anyOf" in s:
        s = next((x for x in s["anyOf"] if x.get("type") != "null"), s["anyOf"][0])
    if "enum" in s:
        return s["enum"][0]
    return {"string": folder, "integer": 1, "number": 1.0, "boolean": False, "array": [], "object": {}}.get(s.get("type"), folder)


def test_every_tool_answers_over_the_wire(tmp_path):
    """Called with values of the right type and no sense. Each tool must answer in the agreed form and must not break."""
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters, stdio_client

    async def go():
        p = StdioServerParameters(command=sys.executable, args=[str(ROOT / "integrations" / "mcp_server.py")], env={**os.environ, "PHDRI_OFFLINE": "1", "PHDRI_ALLOWED_ROOTS": str(tmp_path)}, cwd=tmp_path)
        async with stdio_client(p) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            seen = {}
            for t in (await s.list_tools()).tools:
                sc = getattr(t, "inputSchema", None) or t.input_schema
                args = {k: _value(v, sc.get("$defs", {}), str(tmp_path / "none.csv")) for k, v in sc["properties"].items() if k in sc.get("required", [])}
                seen[t.name] = json.loads((await s.call_tool(t.name, args)).content[0].text)
            return seen

    seen = asyncio.run(asyncio.wait_for(go(), 170))
    assert len(seen) == 40
    for name, r in seen.items():
        assert isinstance(r["ok"], bool), name
        if not r["ok"]:
            assert r["error"]["code"] not in ("internal_error", "unexpected_input") and r["error"]["message"], (name, r)


def test_settings_of_the_server_match_the_documents():
    env = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["phd-research"]["env"]
    docs = "".join((ROOT / "docs" / f).read_text(encoding="utf-8") for f in ("INSTALLATION.md", "API_DOCUMENTATION.md", "PRIVACY_POLICY.md"))
    assert not [k for k in env if k != "PYTHONUTF8" and k not in docs]


def test_a_copy_without_the_optional_packages_still_answers(tmp_path):
    """A first start before `pip install`: each command says which package is missing."""
    code = ("import sys, runpy\n"
            "class No:\n"
            "    def find_spec(self, name, path=None, target=None):\n"
            "        if name.split('.')[0] in {'pandas','numpy','scipy','docx','openpyxl','yaml','jsonschema','matplotlib','requests'}: raise ImportError(name)\n"
            "sys.meta_path.insert(0, No())\n"
            f"sys.argv = ['phd.py', 'stats', 'run', '--data', {str(ROOT / 'validation' / 'data' / 'ss_hours.csv')!r}, '--test', 'shapiro', '--params', '{{\"outcome\": \"x\"}}']\n"
            f"runpy.run_path({str(ROOT / 'scripts' / 'phd.py')!r}, run_name='__main__')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=tmp_path)
    assert json.loads(r.stdout)["error"]["code"] == "missing_dependency"
