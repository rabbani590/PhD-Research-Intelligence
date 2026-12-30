"""Published reference values: Fisher's iris data and the R `sleep` data (R documentation, ?t.test)."""
import csv
import json
import shutil
import subprocess

import numpy as np
import pytest

from phdri import datasets, stats
from phdri.common import PhdriError

SLEEP1 = [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0]
SLEEP2 = [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]
SLEEP = {"extra": SLEEP1 + SLEEP2, "group": [1] * 10 + [2] * 10}
near = lambda v, tol=1e-3: pytest.approx(v, abs=tol)


@pytest.fixture(scope="module")
def iris():
    from sklearn.datasets import load_iris

    d = load_iris(as_frame=True)
    f = d.frame.rename(columns=lambda c: c.replace(" (cm)", "").replace(" ", "_"))
    f["species"] = [d.target_names[i] for i in f.pop("target")]
    f["wide"] = np.where(f["sepal_width"] > 3, "yes", "no")
    return f


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def test_welch_sleep():
    r = stats.run("t_independent", {"outcome": "extra", "group": "group"}, data=SLEEP)
    assert r["statistic"]["t"] == near(-1.8608, 1e-4) and r["df"] == near(17.776) and r["p"] == near(0.07939, 1e-5)
    assert r["estimate"]["ci"] == [near(-3.3654832, 1e-5), near(0.2054832, 1e-5)]


def test_paired_sleep():
    r = stats.run("t_paired", {"x": "a", "y": "b"}, data={"a": SLEEP1, "b": SLEEP2})
    assert r["statistic"]["t"] == near(-4.0621, 1e-4) and r["df"] == 9 and r["p"] == near(0.002833, 1e-6)


def test_iris_anova(iris):
    r = stats.run("anova_oneway", {"outcome": "sepal_length", "group": "species"}, data=iris)
    assert r["statistic"]["F"] == near(119.26, .01) and r["df"] == [2, 147] and r["p_text"] == "p < .001"
    assert r["welch"]["F"] == near(138.91, .01) and r["effect_size"]["eta_squared"] == near(0.6187)


def test_iris_correlation_and_regression(iris):
    assert stats.run("pearson", {"x": "sepal_length", "y": "petal_length"}, data=iris)["statistic"]["r"] == near(0.8717538, 1e-6)
    r = stats.run("linear_regression", {"outcome": "petal_width", "predictors": ["petal_length"]}, data=iris)
    b = {c["term"]: c["b"] for c in r["coefficients"]}
    assert b["Intercept"] == near(-0.363076, 1e-5) and b["petal_length"] == near(0.415755, 1e-5)


R_CASES = {
    "t_independent": ({"outcome": "sepal_length", "group": "wide"}, "p.value"),
    "mann_whitney": ({"outcome": "sepal_length", "group": "wide"}, "p.value"),
    "kruskal": ({"outcome": "sepal_length", "group": "species"}, "p.value"),
    "chi_square": ({"x": "species", "y": "wide"}, "p.value"),
    "spearman": ({"x": "sepal_length", "y": "sepal_width"}, "estimate"),
    "wilcoxon": ({"x": "sepal_width", "y": "petal_length"}, "statistic"),
    "friedman": ({"columns": ["sepal_width", "petal_length", "petal_width"]}, "statistic"),
    "shapiro": ({"outcome": "sepal_width"}, "p.value"),
}


@pytest.mark.skipif(not shutil.which("Rscript"), reason="R is not installed")
def test_generated_r_code_agrees(iris, tmp_path):
    f = tmp_path / "iris.csv"
    iris.to_csv(f, index=False)
    lines = []
    for t, (params, field) in R_CASES.items():
        src = stats.equivalent_code(t, params, f.as_posix())["r"].split("\n")
        lines += src[:-1] + [f"cat('{t}', suppressWarnings(({src[-1].split('  #')[0]})${field}), '\\n', sep=' ')"]
    fac = stats.equivalent_code("anova_factorial", {"outcome": "sepal_length", "factors": ["species", "wide"]}, f.as_posix())["r"].rsplit("\n", 1)
    lines += [fac[0], "cat('factorial', (" + fac[1].split("  #")[0] + ")[['Pr(>F)']][-1], '\\n')"]
    lev = stats.equivalent_code("levene", {"outcome": "sepal_length", "group": "species"}, f.as_posix())["r"].split("\n")[-1].split("; ")
    lines += [lev[0], f"cat('levene', ({lev[1]})[[1]][['F value']][1], '\\n')"]
    log = stats.equivalent_code("logistic_regression", {"outcome": "wide", "predictors": ["sepal_length"]}, f.as_posix())["r"].split("\n")[-1].split("; ")[0]
    lines += [log, "cat('logistic', coef(m), '\\n')"]
    script = tmp_path / "check.R"
    script.write_text("\n".join(lines))
    out = subprocess.run(["Rscript", "--vanilla", str(script)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    R = {l.split()[0]: [float(x) for x in l.split()[1:]] for l in out.stdout.strip().split("\n") if l.split()}
    for t, (params, field) in R_CASES.items():
        r = stats.run(t, params, data=iris)
        ours = r["p"] if field == "p.value" else next(iter(r["statistic"].values()))
        if t == "wilcoxon":  # R reports V, the positive rank sum; we report the smaller sum
            n = int((iris.sepal_width != iris.petal_length).sum())
            assert ours == near(min(R[t][0], n * (n + 1) / 2 - R[t][0]))
        else:
            assert ours == pytest.approx(R[t][0], rel=1e-3), t
    terms = stats.run("anova_factorial", {"outcome": "sepal_length", "factors": ["species", "wide"]}, data=iris)["terms"]
    assert [t["p"] for t in terms] == [pytest.approx(x, rel=1e-3) for x in R["factorial"]]
    assert stats.run("levene", {"outcome": "sepal_length", "group": "species"}, data=iris)["statistic"]["F"] == near(R["levene"][0])
    coef = stats.run("logistic_regression", {"outcome": "wide", "predictors": ["sepal_length"]}, data=iris)["coefficients"]
    assert [c["b"] for c in coef] == [near(x, 1e-3) for x in R["logistic"]]


def test_fisher_tea():
    """Agresti's tea-tasting table: p = 0.4857, conditional odds ratio = 6.408 (R ?fisher.test)."""
    d = {"guess": ["m"] * 4 + ["t"] * 4, "truth": ["m"] * 3 + ["t"] + ["m"] + ["t"] * 3}
    r = stats.run("fisher", {"x": "guess", "y": "truth"}, data=d)
    assert r["p"] == near(0.4857, 1e-4) and r["effect_size"]["odds_ratio_conditional"] == near(6.408309, 1e-3)


def test_power():
    assert stats.power("t_independent", .5)["n_per_group"] == 64
    assert stats.power("anova", .25, groups=3)["n_per_group"] == 53
    assert stats.power("survey_proportion", margin=.05)["n_total"] == 385
    assert stats.power("survey_proportion", margin=.05, population=1000)["n_total"] == 278
    assert code(stats.power, "t_independent") == "effect_required"


def test_adjust():
    assert stats.adjust_p([.01, .04, .03])["adjusted"] == [near(.03), near(.06), near(.06)]
    assert stats._holm([.01, .04, .03]) == [near(.03), near(.06), near(.06)]


@pytest.mark.parametrize("test,params,data,want", [
    ("t_independent", {"outcome": "y", "group": "g"}, {"y": [1, 2, 3], "g": ["a", "b", "c"]}, "wrong_groups"),
    ("t_independent", {"outcome": "y", "group": "z"}, {"y": [1, 2], "g": ["a", "b"]}, "unknown_column"),
    ("t_independent", {"outcome": "y", "group": "g"}, {"y": ["p", "q"] * 3, "g": ["a", "b"] * 3}, "not_numeric"),
    ("t_independent", {"outcome": "y", "group": "g"}, {"y": [1] * 6, "g": ["a", "b"] * 3}, "no_variation"),
    ("t_independent", {"outcome": "y"}, {"y": [1, 2]}, "invalid_input"),
    ("magic", {}, {"y": [1]}, "unknown_test"),
    ("pearson", {"x": "a", "y": "b"}, None, "no_data"),
    ("logistic_regression", {"outcome": "y", "predictors": ["x"]}, {"y": [0] * 10 + [1] * 10, "x": list(range(20))}, "separation"),
    ("linear_regression", {"outcome": "y", "predictors": ["a", "b"]}, {"y": [1, 3, 2, 5, 4, 6], "a": [1, 2, 3, 4, 5, 6], "b": [2, 4, 6, 8, 10, 12]}, "collinear"),
    ("anova_factorial", {"outcome": "y", "factors": ["a", "b"]}, {"y": [1, 2, 3, 4, 5, 6], "a": ["p", "p", "q", "q", "p", "p"], "b": ["r", "r", "r", "r", "s", "s"]}, "empty_cells"),
])
def test_errors(test, params, data, want):
    assert code(stats.run, test, params, data=data) == want


def test_no_significance_shopping_and_missing_rows():
    r = stats.run("chi_square", {"x": "a", "y": "b"}, data={"a": ["x", "x", "y", "y", "x", None], "b": ["m", "n", "m", "n", "m", "m"]})
    assert any("too small" in a for a in r["advice"]) and any("1 row(s) with missing" in a for a in r["advice"])


def test_formula_injection_in_column_names():
    d = {"y": [1, 2, 3, 4, 5.5, 6], "__import__('os').system('echo x')": [2, 1, 4, 3, 6, 5]}
    r = stats.run("linear_regression", {"outcome": "y", "predictors": [list(d)[1]]}, data=d)
    assert r["coefficients"][1]["term"] == list(d)[1]
    assert code(stats.equivalent_code, "shapiro", {"outcome": "y`); system('x"}) == "invalid_input"


def test_ml():
    rng = np.random.default_rng(0)
    t = rng.integers(0, 2, 200)
    a, b = np.where(rng.random(200) < .9, t, 1 - t), np.where(rng.random(200) < .7, t, 1 - t)
    r = stats.ml_evaluate(data={"y_true": t, "y_pred": a, "b": b}, y_pred_b="b", boot=300)
    m = r["metrics"]["accuracy"]
    assert m["value"] == near((a == t).mean()) and m["ci95"][0] < m["value"] < m["ci95"][1]
    assert r["comparison"]["p"] < .001 and r["majority_class_baseline"] == near(max(t.mean(), 1 - t.mean()))
    assert json.dumps(r)


@pytest.fixture
def raw(tmp_path):
    f = tmp_path / "raw.csv"
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["patient_name", "age", "group", "score"])
        w.writerows([[f"P{i}", -999 if i == 3 else 20 + i, " A" if i % 2 else "a", "" if i > 24 else i * 1.5] for i in range(30)])
        w.writerow(["P29", 49, " A", ""])
    return f


def test_profile_and_privacy(raw):
    r = datasets.profile(raw)
    assert r["privacy_flags"][0]["column"] == "patient_name" and r["duplicate_rows"] == 1
    age = next(c for c in r["columns"] if c["column"] == "age")
    assert -999 in age["possible_missing_codes"] and any("case or spaces" in n for n in r["notes"])


def test_missing(raw):
    r = datasets.missing(raw)
    assert r["columns"]["score"]["missing"] == 6 and r["linked"][0]["related_to"] == "age"
    assert "biased" in r["interpretation"]


def test_clean_keeps_original(raw, tmp_path):
    before = raw.read_bytes()
    r = datasets.clean_data(raw, [{"op": "drop_duplicates"}, {"op": "recode_missing", "columns": ["age"], "values": [-999]}, {"op": "trim_text"}], tmp_path / "out.csv")
    assert raw.read_bytes() == before and r["rows"] == 30 and r["log"][1]["new_missing_values"] == 1
    assert code(datasets.clean_data, raw, [], raw) == "would_overwrite"
    assert code(datasets.clean_data, raw, [{"op": "exclude_rows", "column": "age", "values": [22]}], tmp_path / "o.csv") == "reason_required"


@pytest.mark.parametrize("text, cols", [("o\ny\ny\nn\n", 1), ("a;b\n1;2\n", 2), ("a|b\n1|2\n", 2), ('"x, y",b\n1,2\n', 2), ("a\tb\n1\t2\n", 2)])
def test_separator_comes_from_the_header(tmp_path, text, cols):
    f = tmp_path / "d.csv"
    f.write_text(text, encoding="utf-8")
    assert len(datasets.load_data(f).columns) == cols


def test_short_names_of_designs_are_understood():
    import phdri.stats as m

    assert m.power("paired", .5) == m.power("t_paired", .5) and m.power("independent", .5) == m.power("t_independent", .5)
