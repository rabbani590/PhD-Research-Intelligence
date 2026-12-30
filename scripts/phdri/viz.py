"""Render figures from a specification. The figure is made by the script that is saved beside it."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .common import PhdriError, check_path, clean, need, read_json, sha256, validate, write_atomic

NEEDS = {"bar": ["x"], "line": ["x", "y"], "scatter": ["x", "y"], "box": ["y"], "violin": ["y"], "histogram": [], "heatmap": [], "forest": ["label", "estimate", "low", "high"],
         "confusion": ["y_true", "y_pred"], "framework": ["nodes", "edges"], "workflow": ["nodes"], "prisma": ["counts"]}
DIAGRAMS = ("framework", "workflow", "prisma")
ERRORS = {"ci95": "95% confidence intervals of the mean (t distribution)", "sd": "standard deviations", "se": "standard errors of the mean"}


def _config(spec: dict, base: Path, out: Path) -> dict:
    kind = spec["kind"]
    absent = [k for k in NEEDS[kind] if spec.get(k) in (None, "", [])]
    if absent:
        raise PhdriError("invalid_input", f"A {kind} figure needs: {', '.join(absent)}.", "See schemas/viz.schema.json.")
    if kind == "histogram" and not (spec.get("x") or spec.get("y")):
        raise PhdriError("invalid_input", "A histogram needs x: the column to count.")
    height = {"confusion": .85, "heatmap": .85}.get(kind, .62) * spec.get("width_mm", 140)
    if kind == "forest":
        height = 40
    c = {"error": "ci95", "width_mm": 140, "height_mm": height, "formats": ["png", "pdf"], "dpi": 300, "name": f"figure_{kind}", "null_value": 0.0, "edges": [], **spec}
    if kind in DIAGRAMS:
        if kind != "prisma":
            ids = [n["id"] for n in c["nodes"]]
            if len(ids) != len(set(ids)):
                raise PhdriError("invalid_input", "Node ids must be unique.")
            loose = [e for e in c["edges"] if e["from"] not in ids or e["to"] not in ids]
            if loose:
                raise PhdriError("invalid_input", f"An edge names an unknown node: {loose[0]}")
            if kind == "framework" and any("layer" not in n for n in c["nodes"]):
                raise PhdriError("invalid_input", "Every framework node needs a 'layer' (0 is leftmost).")
        else:
            from .litreview import prisma

            r = prisma(c["counts"])
            if not r["consistent"]:
                raise PhdriError("inconsistent_counts", "The flow numbers do not add up: " + "; ".join(i["rule"] if "expected" not in i else f"{i['stage']} should be {i['expected']}, given {i['given']}" for i in r["issues"]),
                                 "Correct the counts, or explain the difference in the text, before drawing.")
            c["counts"] = {**c["counts"], "sought": r["counts"]["sought"]}
        return c
    data = c.pop("data", None)
    if isinstance(data, str):
        p = Path(data).expanduser()
        p = check_path(p if p.is_absolute() else (base / p if (base / p).exists() else p))
        if p.suffix.lower() not in (".csv", ".tsv", ".xlsx", ".txt"):
            raise PhdriError("unsupported_type", f"'{p.suffix}' data are not supported.", "Use .csv, .tsv or .xlsx.")
        try:
            rel = Path(os.path.relpath(p, out)).as_posix()
        except ValueError:  # another drive on Windows
            rel = p.as_posix()
        c |= {"data_path": rel, "data_sha256": sha256(p)}
    elif data:
        c["data"] = data
    else:
        raise PhdriError("no_data", "The figure has no data.", "Figures are never drawn from invented values: give a data file or the values.")
    if kind == "forest":
        n = len(data) if isinstance(data, list) else len(next(iter(data.values()))) if isinstance(data, dict) else None
        if n is None:
            from .datasets import load_data

            n = len(load_data(p, c.get("sheet")))
        c["height_mm"] = spec.get("height_mm", 28 + 9 * n)
        c["null_value"] = spec.get("null_value", 1.0 if c.get("log_scale") else 0.0)
    return c


def _caption(c, info) -> str:
    bits = [c.get("title") or "[What the figure shows]"]
    if info.get("n"):
        bits.append(f"n = {info['n']}")
    if c["kind"] in ("bar", "line") and c.get("y") and c["error"] != "none":
        bits.append(("Error bars show " if c["kind"] == "bar" else "Shaded bands show ") + ERRORS[c["error"]])
    bits += [n[0].upper() + n[1:] for n in info.get("notes", [])]
    return ("ILLUSTRATIVE DATA. " if c.get("illustrative") else "SIMULATED DATA. " if c.get("simulated") else "") + ". ".join(b.rstrip(".") for b in bits) + "."


def render(spec: dict, out_dir, base=None) -> dict:
    """spec follows schemas/viz.schema.json. Relative data paths are resolved from `base`."""
    validate(spec, "viz")
    need("matplotlib")
    need("pandas")
    out = check_path(out_dir, must_exist=False)
    out.mkdir(parents=True, exist_ok=True)
    c = clean(_config(spec, Path(base or "."), out))
    source = Path(__file__).with_name("figure_template.py").read_text(encoding="utf-8")
    script = out / f"{c['name']}.py"
    if script.exists() and "written by PhD Research Intelligence" not in script.read_text(encoding="utf-8", errors="replace"):
        raise PhdriError("would_overwrite", f"'{script.name}' exists and was not made by this tool.", "Choose another 'name'.")
    # repr() yields a literal, so text in the specification can never become code
    head, tail = source.split("\nCONFIG = {}\n")
    write_atomic(script, f"{head}\nCONFIG = {c!r}\n{tail}")
    try:
        r = subprocess.run([sys.executable, "-I", str(script)], capture_output=True, text=True, timeout=180, cwd=out, encoding="utf-8", errors="replace",
                           env={**{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "MPLCONFIGDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA")}, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired as exc:
        raise PhdriError("figure_failed", "Drawing took more than three minutes.", "Reduce the number of points.") from exc
    m = re.search(r"^FIGURE_INFO (.*)$", r.stdout, re.M)
    if r.returncode or not m:
        e = re.search(r"^FIGURE_ERROR (.*)$", r.stderr, re.M)
        raise PhdriError("figure_failed", e[1] if e else "The figure script failed: " + (r.stderr.strip().splitlines() or ["no message"])[-1][:300], "Check the specification and the data columns.")
    info = json.loads(m[1])
    return {"files": info["files"], "script": str(script), "caption": _caption(c, info), "n": info["n"], "data_sha256": c.get("data_sha256"), "notes": info["notes"],
            "next": "Look at the figure before using it: check labels, overlaps, axis range and that it answers the question."}


def render_file(path, out_dir) -> dict:
    p = check_path(path)
    return render(read_json(p), out_dir, base=p.parent)
