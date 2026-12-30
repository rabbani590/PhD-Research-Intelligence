import copy
import json

import pytest

from phdri import gapengine as G
from phdri.common import PhdriError

TODAY = "2026-06-01"


def study(i, **kw):
    return {"id": f"S{i}", "title": f"Study {i}", "year": 2015 + i, "checked_by": "Reader", "method": ["survey"], "population": ["nurses"], "limitations": [], "findings": [], **kw}


def data(**kw):
    return {"question": "remote work and burnout", "expected": {"population": ["adolescents"]},
            "search_log": [{"database": d, "query": "a AND b", "date": "2026-05-01", "hits": 10} for d in ("Scopus", "PubMed")],
            "studies": [study(i, limitations=[{"text": f"Adolescents were not studied here, and the small sample is a limit ({i}).", "page": i}]) for i in range(1, 6)], **kw}


def gap(d, gid, **kw):
    return next(g for g in G.analyse(d, TODAY, **kw)["gaps"] if g["id"] == gid)


def test_absence_alone_never_passes_weak():
    d = data()
    g = gap(d, "population:adolescents")
    assert g["basis"] == "absence" and g["confidence"]["level"] == "weak" and len(g["supporting"]) == 5
    d["targeted_searches"] = [{"gap": "population:adolescents", "database": b, "query": "adolescen*", "date": "2026-05-20", "hits": 0, "relevant": []} for b in ("Scopus", "PubMed")]
    assert gap(d, "population:adolescents")["confidence"]["level"] == "strong"
    for s in d["studies"]:
        s["limitations"] = []
    assert gap(d, "population:adolescents")["confidence"]["level"] == "moderate"


def test_ceilings():
    base = data(targeted_searches=[{"gap": "methodological:small-samples", "database": b, "query": "q", "date": "2026-05-20", "relevant": []} for b in ("Scopus", "PubMed")])
    level = lambda d, t=TODAY: next(g for g in G.analyse(d, t)["gaps"] if g["id"] == "methodological:small-samples")["confidence"]["level"]
    assert level(base) == "strong"
    assert level(base, "2028-01-01") == "moderate"
    d = copy.deepcopy(base)
    d["targeted_searches"][0]["relevant"] = ["Big trial 2025"]
    assert level(d) == "unsupported"
    d = copy.deepcopy(base)
    for s in d["studies"]:
        s["checked_by"] = None
    assert level(d) == "weak"
    d = copy.deepcopy(base)
    d["search_log"] = d["targeted_searches"] = []
    assert level(d) == "unsupported"


def test_study_that_fills_the_gap_is_listed_against_it():
    d = data()
    d["studies"][0]["population"] = ["Adolescents"]
    g = gap(d, "population:adolescents")
    assert [e["study"] for e in g["contradicting"]] == ["S1"] and g["confidence"]["level"] == "weak"
    d["studies"][1]["population"] = ["adolescents"]
    assert not any(x["id"] == "population:adolescents" for x in G.analyse(d, TODAY)["gaps"])


def test_dominant_value_and_its_exceptions():
    d = data()
    d["studies"][4]["method"] = ["experiment"]
    g = gap(d, "methodological:reliance-on-survey")
    assert len(g["supporting"]) == 4 and [e["study"] for e in g["contradicting"]] == ["S5"]
    with pytest.raises(StopIteration):
        gap(d, "methodological:reliance-on-survey", dominant=.9)


def test_contradictions_and_their_differences():
    f = lambda d, p=3: [{"text": "x", "page": p, "about": "Remote work > burnout", "direction": d}]
    d = data()
    d["studies"][0].update(findings=f("positive"), setting=["India"], sample_size=40)
    d["studies"][1].update(findings=f("negative"), setting=["Spain"], sample_size=900)
    d["studies"][2].update(findings=f("mixed"))
    c = G.contradictions(d)["contradictions"]
    assert len(c) == 1 and c[0]["kind"] == "opposite directions" and {x["dimension"] for x in c[0]["differences_to_examine"]} == {"setting", "sample size"}
    assert c[0]["sides"]["positive"][0]["page"] == 3 and c[0]["caution"] is None
    d["studies"][1]["findings"] = f("none")
    c = G.contradictions(d)["contradictions"][0]
    assert c["kind"] == "effect against no clear effect" and "not evidence of no effect" in c["caution"]
    d["studies"][1]["findings"] = f("positive")
    assert not G.contradictions(d)["contradictions"]


def test_uncoded_disagreement_is_only_a_hint():
    d = data()
    d["studies"][0]["findings"] = [{"text": "Mindfulness training reduced nurse burnout scores.", "page": 1, "direction_draft": "negative"}]
    d["studies"][1]["findings"] = [{"text": "Mindfulness training increased nurse burnout scores.", "page": 2, "direction_draft": "positive"}]
    r = G.contradictions(d)
    assert r["contradictions"] == [] and r["to_check"][0]["studies"] == ["S1", "S2"]


def test_extract_verify_report(tmp_path, make_pdf):
    from conftest import PAPER

    make_pdf(name="a.pdf")
    make_pdf([(t.replace("12.5%", "2.5%"), s) for t, s in PAPER], name="b.pdf")
    (tmp_path / "bad.pdf").write_text("junk")
    r = G.extract(tmp_path, tmp_path / "e.json")
    assert r["studies"] == 2 and len(r["failures"]) == 1
    d = json.loads((tmp_path / "e.json").read_text(encoding="utf-8"))
    assert d["studies"][0]["checked_by"] is None and d["studies"][0]["limitations"][0]["page"] == 1 and d["studies"][0]["year"] is None
    v = G.verify(d, tmp_path)
    assert v["passed"] and v["passages"] >= 8
    d["studies"][0]["findings"][0]["text"] = "Recall improved by 99%."
    d["studies"][0]["findings"][1]["page"] = 7
    assert G.verify(d, tmp_path)["counts"] == {**v["counts"], "confirmed": v["counts"]["confirmed"] - 2, "not_found": 1, "wrong_page": 1}
    d["studies"][0]["title"] = "A | <script>alert(1)</script>"
    out = G.report(G.analyse(d, TODAY), tmp_path / "r.md")
    text = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert out["strong"] == 0 and "p. 1" in text and "does not prove" in text and "<script" not in text
    with pytest.raises(PhdriError, match="already exists"):
        G.extract(tmp_path, tmp_path / "e.json")


@pytest.mark.parametrize("change, code", [
    (lambda d: d["studies"].append(study(1)), "invalid_input"), (lambda d: d.update(studies=d["studies"][:1]), "too_few_studies"),
    (lambda d: d["studies"][0].update(findings=[{"text": "x", "direction": "up"}]), "invalid_input"), (lambda d: d["search_log"][0].update(date="May 2026"), "invalid_input")])
def test_bad_input(change, code):
    d = data()
    change(d)
    with pytest.raises(PhdriError) as e:
        G.analyse(d, TODAY)
    assert e.value.code == code


def test_file_outside_the_folder_is_not_read(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "secret.md").write_text("small sample")
    d = data()
    d["studies"][0]["file"] = "../secret.md"
    assert all(r["status"] == "file_not_available" for r in [{"status": k} for k in G.verify(d, tmp_path / "in")["counts"]])


def test_score_shows_its_reasons_and_changes_over_time():
    lim = lambda i: {"id": f"S{i}", "checked_by": "Ana", "year": 2024, "limitations": [{"text": "The sample was small.", "page": i}]}
    data = {"question": "q", "studies": [lim(1), lim(2), lim(3)], "search_log": [{"database": "Scopus", "query": "a", "date": "2026-01-01"}]}
    old = G.analyse(data, today="2026-02-01")
    c = old["gaps"][0]["confidence"]
    assert c["score"] == 4 == sum(p["points"] for p in c["points"]) and c["level"] == "moderate" and any("two databases" in x for x in c["to_strengthen"])
    data["search_log"].append({"database": "PubMed", "query": "a", "date": "2026-02-02"})
    data["targeted_searches"] = [{"gap": old["gaps"][0]["id"], "database": d, "query": "x", "date": "2026-02-02", "relevant": []} for d in ("Scopus", "PubMed")]
    new = G.analyse(data, today="2026-02-03")
    r = G.compare(old, new)
    assert new["gaps"][0]["confidence"]["score"] == 7 and r["raised"][0]["now"] == "strong" and not r["lowered"]
    data["targeted_searches"][0]["relevant"] = ["Lee 2025"]
    assert G.compare(new, G.analyse(data, today="2026-02-03"))["lowered"][0]["now"] == "unsupported"
    with pytest.raises(PhdriError):
        G.compare({}, new)


def test_setting_gaps_are_not_called_geographic_and_old_ids_still_count():
    s = [{"id": f"S{i}", "title": f"T{i}", "setting": ["simulation"], "checked_by": "A. Rao"} for i in range(6)]
    data = {"question": "poisoning", "studies": s, "targeted_searches": [{"gap": "geographic:reliance-on-simulation", "database": "Scopus", "query": "x", "date": "2026-12-01", "relevant": []}]}
    r = G.analyse(data, "2026-12-30")
    g = next(g for g in r["gaps"] if g["id"] == "setting:reliance-on-simulation")
    assert g["kind"] == "setting" and g["confidence"]["parts"]["targeted_searches"] == 1
    assert "reliance" not in g["check_with"] and 'NOT ("simulation")' in g["check_with"]
