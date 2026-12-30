"""Meta-analysis against R's metafor on the BCG vaccine trials (tests/data/reference.R)."""
import json
from pathlib import Path

import pytest

from phdri import meta
from phdri.common import PhdriError

DATA = Path(__file__).parent / "data"
BCG = DATA / "bcg.csv"
R = json.loads((DATA / "reference.json").read_text(encoding="utf-8"))
like = lambda v, rel=1e-3: pytest.approx(v, rel=rel, abs=1e-4)


def code(**k):
    with pytest.raises(PhdriError) as e:
        meta.analyse(**k)
    return e.value.code


@pytest.mark.parametrize("method", ["REML", "DL"])
def test_pooled_matches_metafor(method):
    r = meta.analyse(BCG, measure="RR", method=method)
    p, h = r["pooled"], r["heterogeneity"]
    assert [p["estimate"], p["se"], *p["ci"], p["p"], h["tau2"], h["i2"]] == like(R[f"meta_{method}"])


def test_checks_match_metafor():
    r = meta.analyse(BCG, measure="RR", hartung_knapp=False, subgroup="allocation", moderators=["latitude"])
    s = r["small_study_effects"]
    assert r["heterogeneity"]["q"] == like(R["meta_q"][0]) and r["heterogeneity"]["tau2_ci"] == like(R["meta_tau_ci"])
    assert [s["egger"]["statistic"], s["egger"]["p"]] == like(R["meta_egger"]) and [s["trim_and_fill"]["studies_added"], s["trim_and_fill"]["adjusted"]["estimate"]] == like(R["meta_fill"])
    assert [x["estimate"] for x in r["sensitivity"]["leave_one_out"]] == like(R["meta_loo"])
    assert [c["estimate"] for c in r["meta_regression"]["coefficients"]] == like(R["meta_reg"]) and r["subgroups"]["test_between_groups"]["q"] == like(R["meta_sub"][0])
    assert r["pooled"]["back_transformed"]["estimate"] == like(.4894) and any("differ a lot" in a for a in r["advice"])


def test_effect_sizes_match_escalc():
    r = meta.analyse(BCG, measure="OR")
    assert [s["estimate"] for s in r["studies"]] == like(R["or_yi"]) and [s["variance"] for s in r["studies"]] == like(R["or_vi"])
    x = [{"study": "a", "m1": 10, "sd1": 2, "n1": 20, "m2": 8, "sd2": 2.5, "n2": 22}, {"study": "b", "m1": 12, "sd1": 3, "n1": 35, "m2": 11.5, "sd2": 2.8, "n2": 30}]
    e = [meta.effect(q, "SMD") for q in x]
    assert [q[0] for q in e] == like(R["smd_yi"]) and [q[1] for q in e] == like(R["smd_vi"])


def test_by_hand():
    """Two equal studies: fixed effect is their mean and the variance halves."""
    r = meta.analyse(rows=[{"study": "a", "yi": 1, "vi": .5}, {"study": "b", "yi": 3, "vi": .5}], model="fixed")
    assert r["pooled"]["estimate"] == 2 and r["pooled"]["se"] == like(.5) and r["heterogeneity"]["q"] == like(4) and r["heterogeneity"]["i2"] == like(75)
    assert meta.effect({"study": "z", "events1": 0, "n1": 10, "events2": 5, "n2": 10}, "OR")[2] is True
    y, v, _ = meta.effect({"study": "z", "yi": .5, "low": .108, "high": .892}, "GEN")
    assert v == like(.04)


@pytest.mark.parametrize("rows, measure, want", [
    ([{"study": "a", "yi": 1, "vi": 1}], "GEN", "too_few_studies"), ([{"study": "a", "yi": 1, "vi": 1}, {"study": "a", "yi": 2, "vi": 1}], "GEN", "dependent_effects"),
    ([{"study": "a", "yi": 1}, {"study": "b", "yi": 2, "vi": 1}], "GEN", "invalid_input"), ([{"study": "a", "r": 1.2, "n": 30}, {"study": "b", "r": .2, "n": 30}], "COR", "invalid_input"),
    ([{"study": "a", "events1": 0, "n1": 9, "events2": 0, "n2": 9}, {"study": "b", "events1": 1, "n1": 9, "events2": 2, "n2": 9}], "RR", "no_information"),
    ([{"study": "a", "yi": 2, "low": 1.2, "high": 3.9}, {"study": "b", "yi": 2, "vi": 1}], "GEN", "invalid_input"), ([], "GEN", "no_data"), ([{"yi": 1, "vi": 1}] * 2, "GEN", "invalid_input")])
def test_refusals(rows, measure, want):
    assert code(rows=rows, measure=measure) == want


def test_figures(tmp_path):
    for m in ("RR", "RD"):
        r = meta.analyse(BCG, measure=m, out=tmp_path / f"{m}.json")
        f = meta.figures(json.loads(Path(r["file"]).read_text(encoding="utf-8")), tmp_path / m)
        assert all(Path(x).stat().st_size > 5000 for x in f["files"]) and "13 studies" in f["captions"]["forest"]
    with pytest.raises(PhdriError):
        meta.figures(r, tmp_path / "RD")


def test_bcg_trials_give_the_published_result():
    """Colditz et al. 1994, JAMA: relative risk 0.49 (95% CI 0.34 to 0.70)."""
    from math import exp
    from pathlib import Path

    from phdri import meta

    p = meta.analyse(Path(__file__).parent / "data" / "bcg.csv", measure="RR", method="DL", hartung_knapp=False)["pooled"]
    assert [round(exp(v), 3) for v in (p["estimate"], *p["ci"])] == [.490, .345, .695]
