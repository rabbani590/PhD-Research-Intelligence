import pytest

from phdri import litreview as L
from phdri.common import PhdriError

SPEC = {"concepts": [{"name": "burnout", "terms": ["burnout", "job stress"]}, {"name": "nurses", "terms": ["nurse*", "nursing staff"]}], "databases": ["scopus", "wos", "pubmed", "ieee", "generic"], "from_year": 2015}


def test_strategy():
    s = L.search_strategy(SPEC)["strings"]
    assert s["scopus"] == 'TITLE-ABS-KEY((burnout OR "job stress") AND (nurse* OR "nursing staff")) AND PUBYEAR > 2014'
    assert s["wos"].startswith("TS=((burnout OR") and "PY=(2015-" in s["wos"]
    assert '"job stress"[tiab]' in s["pubmed"] and '"2015"[dp]' in s["pubmed"]
    assert '"All Metadata":"job stress"' in s["ieee"]
    with pytest.raises(PhdriError):
        L.search_strategy({"concepts": []})


def test_dedupe_is_conservative():
    r = L.dedupe([
        {"title": "Sleep and memory in adults", "year": 2020, "doi": "10.1/A"},
        {"title": "Sleep & memory in adults", "year": 2020, "doi": "https://doi.org/10.1/a", "abstract": "text"},
        {"title": "Sleep and Memory in Adults", "year": 2020},
        {"title": "Sleep and memory in older adults", "year": 2020, "doi": "10.1/b"},
        {"title": "Editorial", "year": 2020, "doi": "10.1/c"}, {"title": "Editorial", "year": 2020, "doi": "10.1/d"},
        {"title": "Sleep and memory in adults", "year": 2020, "doi": "10.1/preprint"},
    ])
    assert r["removed_count"] == 2 and len(r["unique"]) == 5
    assert r["unique"][0]["abstract"] == "text"
    assert any(p["indexes"] == [0, 6] for p in r["possible_duplicates"])


GOOD = {"identified": {"Scopus": 120, "PubMed": 80}, "other_sources": 5, "duplicates": 45, "screened": 160, "excluded_screening": 110, "sought": 50, "not_retrieved": 2, "assessed": 48, "excluded_fulltext": {"population": 30}, "included_studies": 18}


def test_prisma():
    assert L.prisma(GOOD)["consistent"]
    r = L.prisma({**GOOD, "duplicates": 40, "included_studies": 20})
    assert [(i["stage"], i["difference"]) for i in r["issues"]] == [("records screened", -5), ("studies included", 2)]
    with pytest.raises(PhdriError):
        L.prisma({**GOOD, "screened": -1})


def test_kappa():
    """Cohen (1960)-style 2x2 table 20/5/10/15: kappa = 0.4."""
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    r = L.kappa({"rater_a": a, "rater_b": b})
    assert r["kappa"] == pytest.approx(.4) and r["percent_agreement"] == 70 and r["ci95"][0] < .4 < r["ci95"][1] and len(r["disagreements"]) == 15
    from sklearn.metrics import cohen_kappa_score

    assert r["kappa"] == pytest.approx(cohen_kappa_score(a, b))
    assert L.kappa({"rater_a": ["y", "y"], "rater_b": ["y", "y"]})["kappa"] is None


def studies(n):
    return [{"id": i, "population": ["nurses", "doctors"][i % 2], "method": ["survey", "interview"][i % 2]} for i in range(n)]


LOG = [{"database": d, "query": "burnout", "date": "2026-01-01", "hits": 10} for d in ("Scopus", "PubMed")]


@pytest.mark.parametrize("n,log,grade", [(12, [], "unsupported"), (12, LOG[:1], "preliminary"), (9, LOG, "preliminary"), (10, LOG, "supported"), (12, [{"database": "Scopus"}, {"database": "PubMed"}], "unsupported"), (12, [LOG[0], LOG[0]], "preliminary")])
def test_gap_grades(n, log, grade):
    r = L.gaps({"studies": studies(n), "dimensions": ["population", "method"], "expected": {"method": ["experiment"]}, "search_log": log})
    assert r["grade"] == grade and "novel" not in str(r).lower()
    assert {"population": "nurses", "method": "interview"} in [c["combination"] for c in r["candidate_gaps"]]
    assert r["expected_but_absent"] == {"method": ["experiment"]}
