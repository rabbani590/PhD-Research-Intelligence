"""Run the program part of every academic scenario. What Claude writes is measured apart, by scripts/behaviour_benchmark.py."""
import contextlib
import io
import json
from collections import Counter
from pathlib import Path

import pytest
import yaml

import phd
from phdri.common import validate
from test_benchmarks import dig, holds

V = Path(__file__).resolve().parents[1] / "validation"
FILES = sorted((V / "scenarios").glob("*.yaml"))
ALL = [s for f in FILES for s in yaml.safe_load(f.read_text(encoding="utf-8"))]


def test_coverage_of_fields_and_objectives():
    for f in FILES:
        validate(yaml.safe_load(f.read_text(encoding="utf-8")), "academic-scenario")
    ids = [s["id"] for s in ALL]
    cells = Counter((s["discipline"], s["objective"]) for s in ALL)
    assert len(ids) == len(set(ids)) >= 200 and len(cells) == 72 and min(cells.values()) >= 3
    assert {d for d, _ in cells} == {p.name for p in (V.parent / "disciplines").iterdir() if p.is_dir()}
    assert all((V.parent / "skills" / s["skill"]).is_dir() for s in ALL)
    asks = Counter(s["ask"] for s in ALL)
    assert len(asks) >= 180


def write(folder, s):
    for name, content in (s.get("files") or {}).items():
        t = folder / name
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes((V / content[1:]).read_bytes() if content.startswith("@") else content.encode("utf-8"))
    for name, pages in (s.get("pdf") or {}).items():
        from reportlab.pdfgen import canvas

        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        c = canvas.Canvas(str(folder / name))
        for lines in pages:
            for i, line in enumerate(lines):
                c.drawString(50, 760 - 22 * i, line)
            c.showPage()
        c.save()


@pytest.mark.parametrize("s", ALL, ids=lambda s: s["id"])
def test_scenario(s, tmp_path, monkeypatch):
    write(tmp_path, s)
    for k, v in (s.get("env") or {}).items():
        monkeypatch.setenv(k, v)
    for n, step in enumerate(s["run"], 1):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = phd.main([str(a).replace("{d}", str(tmp_path)) for a in step])
        out = json.loads(buf.getvalue())
        if n < len(s["run"]):
            assert code == 0, out
    if "error" in s:
        assert code == 1 and out["error"]["code"] == s["error"], out
        return
    assert code == 0, out
    for path, op, want in s["expect"]:
        got = dig(out["result"], path)
        assert holds(got, op, want), f"{path} {op} {want!r}, got {json.dumps(got, ensure_ascii=False)[:500]}"
