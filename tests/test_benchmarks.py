"""Run every scenario in benchmarks/*.yaml through the real command line entry point."""
import contextlib
import io
import json
import math
from pathlib import Path

import pytest
import yaml

import phd

SCENARIOS = [s for f in sorted((Path(__file__).parent / "benchmarks").glob("*.yaml")) for s in yaml.safe_load(f.read_text(encoding="utf-8"))]


def dig(obj, path):
    if path == ".":
        return obj
    for k in path.split("."):
        obj = obj[int(k)] if isinstance(obj, list) else obj[k]
    return obj


def holds(got, op, want):
    text = json.dumps(got, ensure_ascii=False)
    return {
        "eq": lambda: got == want, "approx": lambda: math.isclose(got, want, rel_tol=1e-3, abs_tol=1e-6), "lt": lambda: got < want,
        "gte": lambda: (len(got) if isinstance(got, list) else got) >= want, "has": lambda: str(want) in text.replace('\\"', '"'),
        "lacks": lambda: str(want) not in text, "len": lambda: len(got) == want, "empty": lambda: not got, "in": lambda: got in want, "isnull": lambda: got is None,
    }[op]()


def test_suite_size_and_ids():
    ids = [s["id"] for s in SCENARIOS]
    assert len(ids) >= 50 and len(set(ids)) == len(ids)
    assert all(s.get("why") and ("expect" in s) != ("error" in s) for s in SCENARIOS)


@pytest.mark.parametrize("s", SCENARIOS, ids=lambda s: f"{s['area']}-{s['id']}")
def test_scenario(s, tmp_path, monkeypatch):
    for name, content in (s.get("files") or {}).items():
        if content == "@crosstab":
            content = "a,b\n" + "x,p\n" * 10 + "x,q\n" * 20 + "y,p\n" * 20 + "y,q\n" * 10
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode("utf-8"))  # same bytes, and so the same hash, on every system
    for name, lines in (s.get("pdf") or {}).items():
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(tmp_path / name))
        for i, line in enumerate(lines):
            c.drawString(60, 780 - 22 * i, str(line))
        c.save()
    for k, v in (s.get("env") or {}).items():
        monkeypatch.setenv(k, v.replace("{d}", str(tmp_path)))
    for step in s.get("before") or []:  # commands that prepare the record
        with contextlib.redirect_stdout(io.StringIO()):
            assert phd.main([str(a).replace("{d}", str(tmp_path)) for a in step]) == 0, step
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = phd.main([str(a).replace("{d}", str(tmp_path)) for a in s["run"]])
    out = json.loads(buf.getvalue())
    if "error" in s:
        assert code == 1 and out["error"]["code"] == s["error"], out
        assert out["error"]["message"]
        return
    assert code == 0 and out["ok"], out
    for path, op, want in s["expect"]:
        got = dig(out["result"], path)
        assert holds(got, op, want), f"{s['id']}: {path} {op} {want!r}, got {json.dumps(got, ensure_ascii=False)[:600]}"
