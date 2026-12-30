#!/usr/bin/env python3
"""Build one self-contained ZIP per skill, for uploading single skills to the Claude app.

The plugin is the better choice: these copies each carry the shared files and must be uploaded again after an update.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARED = ("core", "disciplines", "scripts", "schemas", "templates", "integrations")
VAR = "${CLAUDE_PLUGIN_ROOT}/"
MAX_FILES = 200  # a user reported that the Claude app refuses larger skills; the limit is not in its documentation
MAINTAINER = {"behaviour_benchmark.py", "build_skills.py", "extraction_check.py", "live_check.py", "meta_check.py", "r_comparison.py", "release_check.py", "review_replay.py"}


def build(out) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shared = [f for d in SHARED for f in sorted((ROOT / d).rglob("*")) if f.is_file() and "__pycache__" not in f.parts and not (f.parent == ROOT / "scripts" and f.name in MAINTAINER)]
    shared += [ROOT / "requirements.txt", ROOT / "LICENSE"]
    made = []
    for skill in sorted((ROOT / "skills").iterdir()):
        target = out / f"{skill.name}.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(skill.rglob("*")):
                if f.is_file():
                    text = f.read_text(encoding="utf-8").replace(VAR, "shared/")
                    if f.name == "SKILL.md":
                        text += ("\n## Standalone copy\n\nPaths that begin with `shared/` are inside this skill's own folder. Run commands from that folder. "
                                 "Other numbered skills may not be installed; if one is needed and missing, say so and continue with the shared principles.\n")
                    z.writestr(f"{skill.name}/{f.relative_to(skill).as_posix()}", text)
            for f in shared:
                rel = f"{skill.name}/shared/{f.relative_to(ROOT).as_posix()}"
                z.writestr(rel, f.read_text(encoding="utf-8").replace(VAR, "shared/")) if f.suffix == ".md" else z.write(f, rel)
        with zipfile.ZipFile(target) as z:
            if len(z.namelist()) > MAX_FILES:
                raise SystemExit(f"{target.name} holds {len(z.namelist())} files; the limit is {MAX_FILES}.")
        made.append(target)
    return made


if __name__ == "__main__":
    for p in build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist"):
        print(p)
