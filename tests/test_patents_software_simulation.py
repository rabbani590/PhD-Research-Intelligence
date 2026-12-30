"""Skills 25 to 27: patents, research software and simulation."""
import json
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from phdri import patent, simulate, software
from phdri.common import PhdriError

LOG = {"title": "Logistic", "kind": "ode", "states": {"N": {"initial": 10, "equation": "r*N*(1-N/K)"}}, "parameters": {"r": {"value": .3, "low": .05, "high": 2}, "K": {"value": 80, "low": 50, "high": 300}}, "outputs": {"N": "N"}, "time": {"end": 30, "points": 31}}


def test_publication_numbers_get_one_spelling():
    assert patent.number("US 10,123,456 B2") == patent.number("US10123456B2") == "US-10123456-B2"
    assert patent.number("EP3456789A1") == "EP-3456789-A1"


def test_families_join_by_shared_priority():
    base = {"applicants": [], "inventors": [], "classes": [], "members": [], "priority": "2020-01-01"}
    recs = [{**base, "number": "US-1000001-A1", "title": "A", "priority_numbers": ["IN 2020 1"]}, {**base, "number": "EP-2000001-A1", "title": "B", "priority_numbers": ["IN20201"]}, {**base, "number": "WO-2021000001-A1", "title": "C", "priority_numbers": []}]
    r = patent.families(recs)
    assert r["families"] == 2 and sorted(r["groups"][0]) == ["EP-2000001-A1", "US-1000001-A1"]


def test_no_patent_result_gives_an_opinion(tmp_path):
    words = ("is novel", "is patentable", "you may use", "infringes")
    r = json.dumps(patent.claims("1. A vest comprising: a sensor; and a motor.")) + patent.NOTE
    assert not any(w in r for w in words) and "not a legal opinion" in patent.NOTE


def test_patent_search_needs_a_key(monkeypatch):
    from integrations import uspto

    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    with pytest.raises(PhdriError) as e:
        uspto.search("vibration vest")
    assert "USPTO_API_KEY" in str(e.value.message) + str(e.value.hint)


def test_inspect_never_runs_the_code(tmp_path):
    (tmp_path / "bad.py").write_text("open('ran.txt','w').write('x')\nraise SystemExit(3)\n")
    software.inspect(tmp_path)
    assert not (tmp_path / "ran.txt").exists()


def test_new_python_project_passes_its_own_test(tmp_path):
    software.scaffold(tmp_path / "n", "python", "heatflow")
    r = software.test(tmp_path / "n", [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
    assert r["result"] == "passed" and r["counts"]["run"] >= 1


def test_a_failing_test_is_reported_as_failing(tmp_path):
    (tmp_path / "test_x.py").write_text("def test_x():\n    assert 1 == 2\n")
    r = software.test(tmp_path, [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
    assert r["result"] == "failed" and r["counts"]["failed"] == 1


@pytest.mark.parametrize("language,tool", [("c", "gcc"), ("cpp", "g++"), ("r", "Rscript")])
def test_new_projects_pass_in_other_languages(tmp_path, language, tool):
    if not shutil.which(tool) or sys.platform == "win32" or (language != "r" and not shutil.which("cmake")):
        pytest.skip(f"{tool} is not installed")
    software.scaffold(tmp_path / "n", language, "heatflow")
    if language == "cpp":
        with pytest.raises(PhdriError) as e:
            software.test(tmp_path / "n")
        assert e.value.code == "not_built"
        for c in (["cmake", "-B", "build"], ["cmake", "--build", "build"]):
            subprocess.run(c, cwd=tmp_path / "n", check=True, capture_output=True, timeout=300)
    assert software.test(tmp_path / "n")["result"] == "passed"


def test_growth_order_is_found_from_times():
    d = {"commands": ["slow", "fast"], "runs": [{"command": c, "size": n, "seconds": k * n ** p * (1 + j / 100)} for c, k, p in ((0, 1e-7, 2), (1, 1e-5, 1)) for n in (1000, 2000, 4000, 8000) for j in range(4)]}
    r = software.analyse(d)
    assert abs(r["growth"][0]["exponent"] - 2) < 1e-6 and abs(r["growth"][1]["exponent"] - 1) < 1e-6
    assert [c["reads"] for c in r["comparisons"]][-1] == "second is faster"


def test_calibration_recovers_known_parameters(tmp_path):
    t = np.arange(0, 31.)
    pd.DataFrame({"t": t, "N": 100 / (1 + 9 * np.exp(-.5 * t)) + np.random.default_rng(1).normal(0, 1, 31)}).to_csv(tmp_path / "m.csv", index=False)
    got = {p["parameter"]: p for p in simulate.calibrate(LOG, tmp_path / "m.csv")["parameters"]}
    assert got["r"]["ci95"][0] < .5 < got["r"]["ci95"][1] and abs(got["K"]["estimate"] - 100) < 2


def test_products_of_parameters_are_reported_as_inseparable(tmp_path):
    m = {"title": "Two rates", "kind": "ode", "states": {"y": {"initial": 0, "equation": "a*b"}}, "parameters": {"a": {"value": 1, "low": .1, "high": 10}, "b": {"value": 1, "low": .1, "high": 10}}, "outputs": {"y": "y"}, "time": {"end": 10, "points": 11}}
    pd.DataFrame({"t": range(11), "y": [6 * t + (.1 if t % 2 else -.1) for t in range(11)]}).to_csv(tmp_path / "m.csv", index=False)
    assert simulate.calibrate(m, tmp_path / "m.csv")["warnings"]


def test_generated_python_agrees_with_the_solver(tmp_path):
    (tmp_path / "c.py").write_text(simulate.code(LOG, "python")["code"])
    out = subprocess.run([sys.executable, str(tmp_path / "c.py")], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert abs(float(out.stdout.split()[-1].split(",")[-1]) - simulate.run(LOG)["outputs"]["N"]["last"]) < 1e-3


@pytest.mark.skipif(not shutil.which("Rscript"), reason="R is not installed")
def test_generated_r_parses(tmp_path):
    (tmp_path / "c.R").write_text(simulate.code(LOG, "r")["code"])
    out = subprocess.run(["Rscript", "-e", f"invisible(parse('{(tmp_path / 'c.R').as_posix()}'))"], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr


@pytest.mark.parametrize("bad", ["__import__('os')", "a.b", "(1).__class__", "x[0]", "lambda: 1", "open('f')", "'a'*9"])
def test_expressions_cannot_run_code(bad):
    with pytest.raises(PhdriError):
        simulate.compile_expr(bad, {"a", "x"})


def test_oscillating_meshes_are_not_called_converged():
    assert simulate.grid([9000, 4000, 1000], [1.0, 1.2, 1.1])["warnings"]


@pytest.mark.parametrize("eq", ["9**9**9**9", "T**(T**(T**T))", "exp(exp(exp(T)))", "T.__class__", "(lambda: 1)()", "[x for x in (1,)]", "'a'*10**10", "open('x')", "k" + "*k" * 900, "k" + "+k" * 5000])
def test_hostile_equations_end_quickly(eq):
    """A model file can come from anybody. It must neither run code nor keep the computer busy."""
    import time

    m = {"title": "Hostile", "kind": "ode", "states": {"T": {"initial": 90, "equation": eq}}, "parameters": {"k": {"value": .5}}, "outputs": {"T": "T"}, "time": {"start": 0, "end": 60, "points": 5}}
    t = time.monotonic()
    try:
        simulate.run(m)
    except PhdriError as exc:
        assert exc.code in ("bad_expression", "not_finite", "invalid_input", "solver_failed")
    assert time.monotonic() - t < 15


def test_damaged_patent_table_is_refused(tmp_path):
    (tmp_path / "p.csv").write_bytes(b"id,title,assignee,inventor/author,priority date\nUS-1234567-B2,Pro\x00be,Agri,Rao,2020-01-02\n\"US-1,\x0d\x0dx")
    try:
        patent.load(tmp_path / "p.csv")
    except PhdriError as exc:
        assert exc.code in ("corrupt_file", "invalid_input", "empty_file")
