"""Release gate for the files: versions agree, the release is described, nothing of the package is missing.

  python scripts/release_check.py [--links]

The tests, the scans and the installation are separate jobs on GitHub. --links also opens every external link (slow, needs the network).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ["ARCHITECTURE", "CONTRIBUTING", "SECURITY_AUDIT", "PRIVACY_POLICY", "THREAT_MODEL", "SECURITY_TEST_REPORT", "TESTING", "ACADEMIC_VALIDATION", "SUPERVISOR_GUIDE", "PHDSCHOLAR_GUIDE", "INSTALLATION", "CHANGELOG", "ACCEPTANCE_REPORT"]


def problems() -> list[str]:
    out = []
    read = lambda p: (ROOT / p).read_text(encoding="utf-8")
    version = re.search(r'__version__ = "(.+?)"', read("scripts/phdri/__init__.py"))[1]
    short = ".".join(version.split(".")[:2])
    if json.loads(read(".claude-plugin/plugin.json"))["version"] != version:
        out.append("The manifest has another version than the code.")
    if not re.search(rf"^## \[?{re.escape(version)}\b", read("docs/CHANGELOG.md"), re.M):
        out.append(f"The changelog does not describe {version}.")
    out += [f"docs/{d}.md is missing." for d in [*DOCS, f"RELEASE_NOTES_{short}"] if not (ROOT / "docs" / f"{d}.md").is_file()]
    skills = [p for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file()]
    if len(skills) != 35:
        out.append(f"{len(skills)} skills in place of 35 (start-here and 34 research skills).")
    n = sum(len(yaml.safe_load(f.read_text(encoding="utf-8"))) for f in (ROOT / "validation" / "scenarios").glob("*.yaml"))
    if n < 200:
        out.append(f"Only {n} academic scenarios.")
    if (ROOT / "docs" / "ACCEPTANCE_REPORT.md").is_file() and version not in read("docs/ACCEPTANCE_REPORT.md"):
        out.append("The acceptance report is for another version.")
    if short not in read("README.md"):
        out.append("The README does not name this version.")
    return out


def links() -> list[str]:
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    files = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    urls = {u.rstrip(".,") for f in files if not f.startswith(("evals/", "tests/", "pilot/sample")) for u in re.findall(r"\]\((https://[^)\s]+)\)", (ROOT / f).read_text(encoding="utf-8"))}
    bad = []
    for u in sorted(urls):
        try:
            urlopen(Request(u, headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=20).close()
        except HTTPError as exc:
            if exc.code in (404, 410):
                bad.append(f"{u}: {exc.code}")
        except OSError as exc:
            bad.append(f"{u}: {type(exc).__name__}")
    print(f"{len(urls)} external links opened.")
    return bad


def main() -> int:
    bad = problems()
    if "--links" in sys.argv:
        bad += links()
    print("\n".join(bad) or "The release files agree.")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
