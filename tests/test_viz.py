import subprocess
import sys
from pathlib import Path

import pytest

from phdri import viz
from phdri.common import PhdriError

D = {"g": ["a", "b"] * 10, "s": ["m"] * 10 + ["f"] * 10, "x": list(range(20)), "y": [i * 1.5 + i % 3 for i in range(20)]}
PRISMA = {"identified": {"A": 10}, "duplicates": 2, "screened": 8, "excluded_screening": 3, "sought": 5, "not_retrieved": 0, "assessed": 5, "excluded_fulltext": {"r": 1}, "included_studies": 4}
NODES = [{"id": "a", "label": "Cause", "layer": 0}, {"id": "b", "label": "Middle", "layer": 1}, {"id": "c", "label": "Effect", "layer": 2}]
KINDS = [
    {"kind": "bar", "x": "g", "y": "y", "group": "s"}, {"kind": "bar", "x": "g"}, {"kind": "line", "x": "x", "y": "y"}, {"kind": "scatter", "x": "x", "y": "y", "fit": True}, {"kind": "box", "x": "g", "y": "y"},
    {"kind": "violin", "y": "y", "x": "g"}, {"kind": "histogram", "x": "y", "group": "s"}, {"kind": "heatmap", "columns": ["x", "y"]}, {"kind": "confusion", "y_true": "g", "y_pred": "s"},
    {"kind": "forest", "data": [{"l": "A", "e": 1.2, "a": .8, "b": 1.9}], "label": "l", "estimate": "e", "low": "a", "high": "b", "log_scale": True},
    {"kind": "framework", "nodes": NODES, "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}, {"from": "a", "to": "c", "label": "H3"}, {"from": "c", "to": "a", "style": "dashed"}]},
    {"kind": "workflow", "nodes": NODES}, {"kind": "prisma", "counts": PRISMA},
]


@pytest.mark.parametrize("spec", KINDS, ids=lambda s: s["kind"])
def test_each_kind(tmp_path, spec):
    if spec["kind"] not in viz.DIAGRAMS:
        spec = {"data": D, **spec}
    r = viz.render({**spec, "formats": ["png"], "dpi": 72}, tmp_path)
    assert Path(r["files"][0]).stat().st_size > 2000 and Path(r["script"]).exists() and r["caption"]


def test_script_reproduces_the_figure(tmp_path):
    (tmp_path / "d.csv").write_text("g,y\na,1\na,3\nb,4\nb,6\n")
    r = viz.render({"kind": "bar", "data": "d.csv", "x": "g", "y": "y", "formats": ["png"], "dpi": 72}, tmp_path / "out", base=tmp_path)
    f = Path(r["files"][0])
    first = f.read_bytes()
    f.unlink()
    subprocess.run([sys.executable, r["script"]], check=True, capture_output=True)
    assert f.read_bytes() == first and r["n"] == 4 and "95% confidence" in r["caption"] and len(r["data_sha256"]) == 64


def test_no_code_injection(tmp_path):
    evil = "'''\"\"\"}\nCONFIG = {}\nopen('pwned','w')\n#"
    viz.render({"kind": "scatter", "data": D, "x": "x", "y": "y", "title": evil, "formats": ["png"], "dpi": 72}, tmp_path)
    assert not (tmp_path / "pwned").exists()
    with pytest.raises(PhdriError):
        viz.render({"kind": "scatter", "data": D, "x": "x", "y": "y", "name": "../x"}, tmp_path)


@pytest.mark.parametrize("spec,want", [
    ({"kind": "bar", "x": "g"}, "no_data"), ({"kind": "bar", "x": "nope", "data": D}, "figure_failed"), ({"kind": "bar", "data": D}, "invalid_input"),
    ({"kind": "line", "x": "x", "y": "y", "group": "k", "data": {"x": range(9), "y": range(9), "k": list("abcdefghi")}}, "figure_failed"),
    ({"kind": "prisma", "counts": {**PRISMA, "included_studies": 9}}, "inconsistent_counts"), ({"kind": "framework", "nodes": NODES, "edges": [{"from": "a", "to": "z"}]}, "invalid_input"),
])
def test_errors(tmp_path, spec, want):
    spec = {k: {n: list(v) for n, v in x.items()} if k == "data" else x for k, x in spec.items()}
    with pytest.raises(PhdriError) as e:
        viz.render(spec, tmp_path)
    assert e.value.code == want


def test_illustrative_is_marked(tmp_path):
    r = viz.render({"kind": "bar", "data": D, "x": "g", "illustrative": True, "formats": ["svg"]}, tmp_path)
    assert r["caption"].startswith("ILLUSTRATIVE") and "[ILLUSTRATIVE" in Path(r["files"][0]).read_text(encoding="utf-8")
