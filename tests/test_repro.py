import json
import shutil

import pytest

from phdri import repro
from phdri.common import PhdriError

SEEDED = "import os, random\nrandom.seed(int(os.environ['PHDRI_SEED']))\nopen('o.csv', 'w').write('m\\n%r\\n' % random.random())\n"


@pytest.fixture
def proj(tmp_path):
    (tmp_path / "d.csv").write_text("id,v\n1,2\n2,3\n3,4\n", encoding="utf-8")
    (tmp_path / "a.py").write_text(SEEDED, encoding="utf-8")
    return tmp_path


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def test_versions_and_diff(proj):
    a = repro.add_dataset(proj, "d.csv", snapshot=True)["dataset"]
    assert not repro.add_dataset(proj, "d.csv")["new"]
    (proj / "d.csv").write_text("id,v,w\n1,2,0\n2,9,0\n4,5,0\n", encoding="utf-8")
    b = repro.add_dataset(proj, "d.csv", parent=a["id"])["dataset"]
    d = repro.diff(proj, a["id"], b["id"], "id")  # the old content comes from the snapshot
    assert (d["rows_added"], d["rows_removed"], d["rows_changed"]) == (1, 1, 1) and d["cells_changed_by_column"] == {"v": 1} and d["columns_added"] == ["w"]
    assert "cells" not in d and repro.diff(proj, a["id"], b["id"], "id", True)["cells"] == [{"row": "2", "column": "v", "from": 3, "to": 9}]


def test_lost_version_and_bad_key(proj):
    a = repro.add_dataset(proj, "d.csv")["dataset"]["id"]
    (proj / "d.csv").write_text("id,v\n1,2\n1,3\n", encoding="utf-8")
    b = repro.add_dataset(proj, "d.csv", snapshot=True)["dataset"]["id"]
    assert code(repro.diff, proj, a, b, "id") == "version_lost"
    assert code(repro.diff, proj, b, b, "id") == "bad_key"


def test_run_check_and_trace(proj):
    repro.add_dataset(proj, "d.csv")
    r = repro.run(proj, ["python", "a.py"], ["d.csv"], ["o.csv"], seed=5)
    assert r["status"] == "succeeded" and r["outputs"][0]["written"] and r["code"][0]["path"] == "a.py"
    before = (proj / "o.csv").read_bytes()
    c = repro.check(proj, r["id"])
    assert c["verdict"] == "matched_exactly" and c["same_environment"] and (proj / "o.csv").read_bytes() == before
    t = repro.trace(proj, "o.csv")
    assert t["complete"] and t["chain"]["made_by"]["from"][0]["dataset"]["id"] == "D1" and t["chain"]["made_by"]["repeat_checks"] == ["matched_exactly"]


def test_unseeded_script_does_not_match_and_original_survives(proj):
    (proj / "a.py").write_text("import random\nopen('o.csv', 'w').write('m\\n%r\\n' % random.random())\n", encoding="utf-8")
    r = repro.run(proj, ["python", "a.py"], [], ["o.csv"])
    assert any("sets no seed" in w for w in r["warnings"])
    before = (proj / "o.csv").read_bytes()
    c = repro.check(proj, r["id"], tolerance=1e-9)
    assert c["verdict"] == "did_not_match" and (proj / "o.csv").read_bytes() == before
    assert (proj / ".phd-research" / "rerun" / r["id"] / "o.csv").exists()
    repro.report(proj, "r.md")
    assert "0 of 1 successful run(s)" in (proj / "r.md").read_text(encoding="utf-8")


def test_tolerance(proj):
    # The value changes on each run in the tenth decimal: a counter file is the hidden state.
    (proj / "a.py").write_text("import pathlib, json\np = pathlib.Path('n.txt'); n = int(p.read_text()) + 1 if p.exists() else 0; p.write_text(str(n))\nopen('o.json', 'w').write(json.dumps({'m': [1 + n * 1e-10], 'k': 'a'}))\n", encoding="utf-8")
    r = repro.run(proj, ["python", "a.py"], [], ["o.json"])
    assert repro.check(proj, r["id"])["verdict"] == "did_not_match"
    assert repro.check(proj, r["id"], tolerance=1e-8)["verdict"] == "matched_within_tolerance"
    assert repro.check(proj, r["id"], tolerance=1e-12)["verdict"] == "did_not_match"


def test_stale_output_is_not_credited(proj):
    (proj / "o.csv").write_text("old\n", encoding="utf-8")
    (proj / "a.py").write_text("print('nothing written')\n", encoding="utf-8")
    r = repro.run(proj, ["python", "a.py"], [], ["o.csv"])
    assert any("was not written by this run" in w for w in r["warnings"])
    assert code(repro.check, proj, r["id"]) == "no_outputs"
    assert not repro.trace(proj, "o.csv")["complete"]


def test_changed_input_blocks_a_repeat(proj):
    r = repro.run(proj, ["python", "a.py"], ["d.csv"], ["o.csv"], seed=1)
    (proj / "d.csv").write_text("id,v\n1,1\n", encoding="utf-8")
    assert code(repro.check, proj, r["id"]) == "inputs_changed"
    v = repro.verify(proj)
    assert [p["path"] for p in v["problems"]] == ["d.csv"] and not v["all_unchanged"]


def test_failure_timeout_and_no_shell(proj):
    (proj / "bad.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
    r = repro.run(proj, ["python", "bad.py"])
    assert r["status"] == "failed" and r["exit_code"] == 3 and code(repro.check, proj, r["id"]) == "invalid_state"
    (proj / "slow.py").write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    assert repro.run(proj, ["python", "slow.py"], timeout=1)["status"] == "timed_out"
    (proj / "echo.py").write_text("import sys\nprint(sys.argv[1])\n", encoding="utf-8")
    r = repro.run(proj, ["python", "echo.py", "x; echo hacked > h.txt"])
    assert "x; echo hacked" in r["stdout_end"] and not (proj / "h.txt").exists()
    assert code(repro.run, proj, ["python", "a.py", "--api-key=abc"]) == "secret_in_command"
    assert code(repro.run, proj, ["no-such-program-x"]) == "command_not_found"


def test_environment(proj):
    e = repro.environment(proj, lock="lock.txt")
    assert "numpy==" in (proj / "lock.txt").read_text(encoding="utf-8")
    assert repro.environment(proj, compare=e["environment"])["comparison"]["same"]
    assert repro.environment(proj)["environment"] == e["environment"]
    a = {"python": "3.10", "platform": "x", "machine": "y", "packages": {"p": "1", "q": "1"}, "r": None}
    d = repro._env_diff(a, {**a, "packages": {"p": "2"}})
    assert not d["same"] and d["packages_changed"] == {"p": ["1", "2"]} and d["packages_missing"] == ["q"]


@pytest.mark.parametrize("name,text,state", [
    ("a.py", "import numpy as np\nx = np.random.normal()\n", "no seed"), ("b.py", "rng = np.random.default_rng(4)\nx = rng.normal()\n", "seed found"),
    ("c.py", "np.random.seed(1)\nx = np.random.normal()\n", "seed found"), ("d.py", "x = np.random.normal()\nnp.random.seed(1)\n", "seed set after first use"),
    ("e.py", "rng = np.random.default_rng()\n", "no seed"), ("f.py", "a = train_test_split(\n    X, y,\n    random_state=3)\n", "seed found"), ("g.py", "# np.random.normal()\nx = 1\n", "no random use found"),
    ("h.R", "x <- rnorm(5)\n", "no seed"), ("i.R", "set.seed(1)\nx <- sample(1:9)\n", "seed found"), ("j.py", "train_test_split(X, random_state=None)\n", "no seed")])
def test_seed_scan(tmp_path, name, text, state):
    (tmp_path / name).write_text(text, encoding="utf-8")
    assert repro.scan_seeds([tmp_path / name])["files"][0]["state"] == state


def nb(tmp_path, cells):
    f = tmp_path / "n.ipynb"
    f.write_text(json.dumps({"nbformat": 4, "metadata": {"kernelspec": {"language": "python"}}, "cells": [{"cell_type": "code", "source": [s], "execution_count": n, "outputs": o} for s, n, o in cells]}), encoding="utf-8")
    return repro.notebook(f)


def test_notebook(tmp_path):
    assert nb(tmp_path, [("x = 1", 1, []), ("x + 1", 2, [])])["ready_to_repeat"]
    r = nb(tmp_path, [("x = 1", 5, []), ("x = '/home/me/d.csv'", 2, [{"output_type": "error"}]), ("import random\nrandom.random()", None, [])])
    text = " ".join(r["issues"])
    assert not r["ready_to_repeat"] and all(w in text for w in ("out of order", "not run", "error", "one computer", "no seed"))


def test_log_is_stated_not_checked(proj):
    e = repro.log(proj, {"name": "lr 0.1", "params": {"lr": .1}, "metrics": {"f1": .8}, "inputs": ["d.csv"]})
    assert e["entry"]["inputs"][0]["sha256"] and "No seed" in e["note"] and "not computed" in e["note"]
    assert code(repro.log, proj, {"name": "x", "p": 1}) == "invalid_input"


@pytest.mark.skipif(not shutil.which("Rscript"), reason="R is not installed")
def test_r_script(proj):
    (proj / "m.R").write_text("set.seed(as.integer(Sys.getenv('PHDRI_SEED')))\nwrite.csv(data.frame(x = rnorm(3)), 'r.csv', row.names = FALSE)\n", encoding="utf-8")
    r = repro.run(proj, ["Rscript", "m.R"], [], ["r.csv"], seed=2)
    assert r["status"] == "succeeded", r["stderr_end"]
    assert repro.check(proj, r["id"])["verdict"] == "matched_exactly"


@pytest.mark.parametrize("code,state", [
    ("def f(rng):\n    return rng.binomial(1, .5)\n\nrng = np.random.default_rng(seed)\nf(rng)\n", "seed found"),
    ("gen = np.random.default_rng()\nx = gen.normal()\n", "no seed"),
    ("a = np.random.default_rng(1)\nb = np.random.default_rng()\nx = b.normal()\n", "a generator without a seed"),
    ("r = random.Random(3)\nx = r.choice(y)\n", "seed found"), ("def f(rng):\n    return rng.normal()\n", "generator made elsewhere"),
    ("g = np.random.Generator(np.random.PCG64())\n", "no seed"), ("G = Generator()\nx = G.normal()\n", "no random use found"), ("r = np.random.default_rng(None)\nr.random()\n", "no seed")])
def test_generators_kept_in_a_variable(tmp_path, code, state):
    (tmp_path / "s.py").write_text(code, encoding="utf-8")
    r = repro.scan_seeds([tmp_path / "s.py"])
    assert r["files"][0]["state"] == state and bool(r["need_attention"]) == (state in repro.UNSEEDED)
