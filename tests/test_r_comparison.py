"""Faults found by comparing with R on random datasets (scripts/r_comparison.py), each kept as a test. Reference values are from R 4.3."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import r_comparison
from phdri import models, stats
from phdri.common import PhdriError

near = lambda v, rel=1e-4: pytest.approx(v, rel=rel)


def test_random_datasets_agree_with_r():
    ok = shutil.which("Rscript") and subprocess.run(["Rscript", "-e", f"stopifnot(all(sapply(c({', '.join(repr(p) for p in r_comparison.NEEDS)}), requireNamespace, quietly = TRUE)))"], capture_output=True).returncode == 0
    if not ok:
        pytest.skip("R or one of its packages is not installed")
    r = r_comparison.compare(8, 5)
    assert not {k: v["differ"] for k, v in r.items() if v["differ"]} and sum(v["agree"] for v in r.values()) > 100


def test_p_values_of_rank_tests_are_those_of_r():
    a, b = [1.1, 2.3, 3.7, 4.2, 5.9, 6.1, 7.7, 8.4, 9.3, 10.8, 11.5, 12.9], [2.2, 3.1, 5.5, 6.6, 7.1, 8.8, 9.9, 12.1, 13.3, 14.4, 15.2, 16.7]
    r = stats.run("mann_whitney", {"outcome": "y", "group": "g"}, data={"y": a + b, "g": ["a"] * 12 + ["b"] * 12})
    assert r["p"] == near(0.1978081) and r["p_method"] == "exact"
    r = stats.run("wilcoxon", {"x": "a", "y": "b"}, data={"a": [1, 2, 3, 4, 5, 6, 7, 8], "b": [2, 2, 5, 3, 8, 9, 9, 12]})
    assert r["p"] == near(0.04141764) and "correction" in r["p_method"]


def test_equal_differences_stay_equal():
    """0.3 - 0.2 is not 0.2 - 0.1 for a computer. Ranks must not depend on that."""
    x, y = np.array([3, 5, 7, 9, 12, 15]), np.array([2, 4, 9, 7, 9, 11])
    p = [stats.run("wilcoxon", {"x": "a", "y": "b"}, data={"a": x * k, "b": y * k})["p"] for k in (1, .1, .001)]
    assert p[0] == p[1] == p[2]


def test_spearman_in_small_samples_counts_all_orders():
    r = stats.run("spearman", {"x": "a", "y": "b"}, data={"a": [1, 2, 3, 4, 5], "b": [2, 1, 4, 3, 5]})
    assert r["p"] == near(0.1333333) and "exact" in r["p_method"]


@pytest.mark.parametrize("k", [1, 1e-6, 1e9])
def test_units_do_not_change_a_result(k):
    """In v3.0 a predictor in small or large units was refused as separation or as a repeated column."""
    g = np.random.default_rng(1)
    x, z = g.normal(size=80), g.normal(size=80)
    d = {"x": x * k, "z": z / k, "y": x + g.normal(size=80), "b": (x + g.normal(size=80) > 0).astype(int), "t": np.arange(80) + 1., "e": [1, 0, 1, 1] * 20}
    one = {**d, "x": x, "z": z}
    for f, name, p in ((stats, "linear_regression", {"outcome": "y", "predictors": ["x", "z"]}), (stats, "logistic_regression", {"outcome": "b", "predictors": ["x", "z"]}), (models, "cox", {"time": "t", "event": "e", "predictors": ["x", "z"]}), (models, "moderation", {"x": "x", "moderator": "z", "y": "y"})):
        a, b = f.run(name, p, data=d)["coefficients"], f.run(name, p, data=one)["coefficients"]
        assert [c["p"] for c in a] == near([c["p"] for c in b]) and next(c["b"] for c in a if c["term"].startswith("x")) * k == near(next(c["b"] for c in b if c["term"].startswith("x")))


def test_bayesian_interval_of_a_large_effect():
    """BayesFactor gives a 95% interval of 6.10 to 11.41 for g = 9 (200,000 draws). v3.0 cut the interval off, and never ended for very large t."""
    s = lambda n: (np.arange(n) - (n - 1) / 2) / np.arange(n).std(ddof=1)
    r = models.run("bayes_t", {"outcome": "y", "group": "g"}, data={"y": [*(s(12) + 9), *s(14)], "g": ["a"] * 12 + ["b"] * 14})
    assert r["effect_size"]["credible_interval"] == near([6.10, 11.41], 5e-3) and r["log10_bayes_factor"] == near(14.43203)
    r = models.run("bayes_t", {"outcome": "y", "group": "g"}, data={"y": [*(s(30) + 1000), *s(30)], "g": ["a"] * 30 + ["b"] * 30})
    assert r["bayes_factor_10"] > 1e100 and json.dumps(r, allow_nan=False)


N = float("inf")
@pytest.mark.parametrize("test, params, data, why", [
    ("t_one_sample", {"outcome": "a"}, {"a": [1, 2, N, 4]}, "not_finite"), ("t_paired", {"x": "a", "y": "b"}, {"a": [.1, .2, .3, .7], "b": [.2, .3, .4, .8]}, "no_variation"),
    ("mann_whitney", {"outcome": "a", "group": "g"}, {"a": [1] * 6, "g": list("aaabbb")}, "no_variation"), ("friedman", {"columns": ["a", "b", "c"]}, {k: [1, 2, 3] for k in "abc"}, "no_variation"),
    ("levene", {"outcome": "a", "group": "g"}, {"a": [1, 2, 3, 5], "g": list("aabb")}, "no_variation"), ("anova_factorial", {"outcome": "y", "factors": ["g", "h"]}, {"y": [1.] * 16, "g": list("ab") * 8, "h": list("aabb") * 4}, "no_variation"),
    ("linear_regression", {"outcome": "y", "predictors": ["x"]}, {"y": [3] * 20, "x": list(range(20))}, "no_variation"), ("linear_regression", {"outcome": "y", "predictors": ["y"]}, {"y": list(range(20))}, "invalid_input"),
    ("logistic_regression", {"outcome": "y", "predictors": ["x", "z"]}, {"y": [0, 1] * 20, "x": list(range(40)), "z": list(range(0, 80, 2))}, "collinear")])
def test_no_number_without_a_basis(test, params, data, why):
    with pytest.raises(PhdriError) as e:
        stats.run(test, params, data=data)
    assert e.value.code == why
