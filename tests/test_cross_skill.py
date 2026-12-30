"""Chains that cross skills: the output of one is the real input of the next."""
import json

import numpy as np
import pandas as pd
import pytest

from phdri import aieval, biblio, career, conference, datasets, disciplines, ethics, geo, impact, kgraph, models, patent, project, rdm, repro, stats, survey, translate, workflow
from phdri.common import PhdriError

DOI = "10.5555/x{}"


def _ris(tmp_path, name="set.ris"):
    rows = [("Rao, A.", "Lee, B.", 2021, "Soil sensors in dry fields", 1, "soil moisture;sensor", 9), ("Lee, B.", "Kim, C.", 2022, "Calibration of cheap probes", 2, "soil moisture;calibration", 4), ("Diaz, D.", "Kim, C.", 2024, "Irrigation with sensors", 3, "irrigation;sensor", 1)]
    t = "".join(f"TY  - JOUR\nAU  - {a}\nAU  - {b}\nPY  - {y}\nTI  - {ti}\nT2  - Soil Journal\nDO  - {DOI.format(i)}\n" + "".join(f"KW  - {k}\n" for k in kw.split(";")) + f"N1  - Cited By :{c}\nER  - \n\n" for a, b, y, ti, i, kw, c in rows)
    (tmp_path / name).write_text(t)
    return str(tmp_path / name)


def test_one_export_serves_mapping_partners_impact_and_career(tmp_path):
    f = _ris(tmp_path)
    data = biblio.load([f])
    assert biblio.overview(data, "2026-01-01")["records"] == 3
    p = conference.partners(data, me=["Rao, Anika"], today="2026-01-01")
    assert "Kim, C." in {c["author"] for c in p["candidates"]} or any(c["author"].startswith("Kim") for c in p["candidates"])
    i = impact.indicators(data, "Scopus", "https://www.scopus.com", "2025-12-30", "soil science", "2026-01-01")
    v = {x["name"]: x["value"] for x in i["indicators"]}
    assert v["Citations, all papers together"] == 14 and v["h index within the export"] == 2
    m = impact.matrix({"title": "Soil", "effects": [{"id": "I1", "text": "Cited by others", "area": "academic"}], "indicators": i["indicators"]}, "2026-01-01")
    assert all(x["problem"] is None for x in m["indicators"]) and m["effects"][0]["state"] == "expected"
    with pytest.raises(PhdriError):
        impact.indicators(data, "Scopus", "https://www.scopus.com", "2027-01-01", today="2026-01-01")


def test_career_record_from_references_and_project(tmp_path):
    (tmp_path / "me.bib").write_text('@article{a, author={Rao, Anika and Lee, Bo}, title={Soil sensors in dry fields}, journal={Soil Journal}, year={2021}, doi={10.5555/x1}}\n@article{b, author={Lee, Bo}, title={Other work}, year={2020}, doi={10.5555/x9}}\n@article{c, author={Rao, Anika}, title={A draft on probes}, year={2025}}\n')
    project.init(tmp_path / "p", "Soil")
    project.add(tmp_path / "p", "student", "publication", {"title": "Probe paper", "status": "submitted"})
    r = career.start({"family": "Rao", "given": "Anika"}, tmp_path / "me.json", [tmp_path / "me.bib"], tmp_path / "p")
    rec = json.loads((tmp_path / "me.json").read_text())
    assert [p["title"] for p in rec["publications"]] == ["Soil sensors in dry fields"] and len(r["to_decide"]) == 3 and any("Probe paper" in x and "submitted" in x for x in r["to_decide"])
    assert career.check(rec, today="2026-01-15")["ready"]
    assert career.support("I am a soil scientist who works with small sensors in dry fields and with farmers in two regions. I have published three papers.", rec)["sentences_to_check"]
    with pytest.raises(PhdriError):
        career.start({"family": "Rao"}, tmp_path / "me.json")


def test_patents_sit_beside_papers_in_the_graph(tmp_path):
    (tmp_path / "p.json").write_text(json.dumps([{"number": "US1234567B2", "title": "Soil probe", "applicants": ["Agri Tools Inc"], "inventors": ["Rao, Anika"], "classes": ["G01N 33/24"], "priority": "2020-01-02"}]))
    patent.for_graph([tmp_path / "p.json"], tmp_path / "rec.json")
    (tmp_path / "papers.json").write_text(json.dumps([{"id": "S1", "title": "Soil sensors in dry fields", "authors": ["Rao, Anika"], "year": 2021}]))
    r = kgraph.build([tmp_path / "papers.json", tmp_path / "rec.json"], tmp_path / "g.json")
    g = kgraph.load(tmp_path / "g.json")
    assert {n["type"] for n in g["nodes"]} >= {"paper", "patent", "author", "institution"} and r["file"]
    assert len([n for n in g["nodes"] if n["type"] == "author"]) == 1
    assert any(e["type"] == "held_by" for e in g["edges"]) and kgraph.path(g, "US-1234567-B2", "S1")["length"] == 2


def test_survey_scores_go_into_the_statistics(tmp_path):
    q = {"title": "Trust study", "language": "en", "constructs": [{"id": "trust", "name": "Trust", "definition": "Belief that others act fairly"}],
         "items": [{"id": f"q{i}", "text": f"I trust item number {i}.", "type": "likert", "construct": "trust", "options": ["1", "2", "3", "4", "5"]} for i in range(1, 4)]}
    rng = np.random.default_rng(3)
    base = np.r_[rng.normal(2.4, .5, 30), rng.normal(3.6, .5, 30)]
    pd.DataFrame({**{f"q{i}": np.clip(np.round(base + rng.normal(0, .4, 60)), 1, 5).astype(int) for i in (1, 2, 3)}, "group": ["a"] * 30 + ["b"] * 30}).to_csv(tmp_path / "a.csv", index=False)
    try:
        survey.score(q, tmp_path / "a.csv", tmp_path / "s.csv")
    except PhdriError as exc:
        pytest.fail(f"{exc.message} {exc.hint}")
    col = next(c for c in pd.read_csv(tmp_path / "s.csv").columns if "trust" in c)
    r = stats.run("t_independent", {"outcome": col, "group": "group"}, path=tmp_path / "s.csv")
    assert r["p"] < .001
    assert models.run("reliability", {"items": ["q1", "q2", "q3"]}, path=tmp_path / "a.csv")


def test_the_file_that_is_released_is_the_registered_and_approved_one(tmp_path):
    pd.DataFrame({"yield": [1.0, 2, 3], "plot": ["a", "b", "c"]}).to_csv(tmp_path / "d.csv", index=False)
    rec = {"title": "Yields", "creators": [{"name": "Rao, A."}], "description": "Yields of three plots in one season.", "classification": "public", "personal_data": False, "third_party_material": False, "licence": "CC-BY-4.0", "access": "open", "release_agreed_by": "A. Rao", "repository": "Zenodo", "retention_until": "2040-01-01", "files": [{"file": "d.csv", "description": "yields"}]}
    repro.add_dataset(tmp_path, tmp_path / "d.csv")
    assert not [w for w in rdm.release(rec, tmp_path, tmp_path, "2026-01-01")["also_check"] if "reproducibility" in w]
    pd.DataFrame({"yield": [1.0, 2, 9], "plot": ["a", "b", "c"]}).to_csv(tmp_path / "d.csv", index=False)
    assert [w for w in rdm.release(rec, tmp_path, tmp_path, "2026-01-01")["also_check"] if "reproducibility" in w]
    r = rdm.release({**rec, "personal_data": True, "consent_allows_sharing": True, "identifiers_removed": True}, tmp_path, tmp_path, "2026-01-01")
    assert not r["may_be_shared"] and any("Ethics record" in b for b in r["blocked_by"])


def test_cleaned_data_reach_a_model_and_its_report(tmp_path):
    rng = np.random.default_rng(1)
    x = rng.normal(size=160)
    pd.DataFrame({"x": x, "z": rng.normal(size=160), "y": (x + rng.normal(0, .7, 160) > 0).astype(int)}).to_csv(tmp_path / "d.csv", index=False)
    assert datasets.profile(tmp_path / "d.csv")["complete_rows"] == 160
    aieval.split(tmp_path / "d.csv", "y", tmp_path / "s.csv")
    r = aieval.cross_validate(tmp_path / "s.csv", "y", models=("baseline", "linear"), split="split", folds=3, inner=2)
    assert r and repro.add_dataset(tmp_path, tmp_path / "s.csv")["new"]


def test_masked_places_can_still_be_analysed(tmp_path):
    rng = np.random.default_rng(2)
    pd.DataFrame({"lon": 77 + rng.random(40) * .2, "lat": 13 + rng.random(40) * .2, "v": rng.normal(size=40)}).to_csv(tmp_path / "p.csv", index=False)
    m = geo.mask(tmp_path / "p.csv", tmp_path / "m.geojson", 200, 800, seed=1, x="lon", y="lat", crs="EPSG:4326")
    assert m and abs(geo.autocorrelation(tmp_path / "m.geojson", "v", k=5)["moran_i"]) < .5


def test_references_survive_translation(tmp_path):
    from phdri import citations

    (tmp_path / "s.md").write_text("Water fell (Rao, 2021).\n\n## References\n\nRao, A. (2021). Soil sensors in dry fields. Soil Journal, 3, 1-9.\n")
    (tmp_path / "t.md").write_text("Das Wasser nahm ab (Rao, 2021).\n\n## Literatur\n\nRao, A. (2021). Soil sensors in dry fields. Soil Journal, 3, 1-9.\n")
    refs = [{"id": "rao2021", "type": "article", "title": "Soil sensors in dry fields", "authors": [{"family": "Rao", "given": "A."}], "year": 2021, "container": "Soil Journal"}]
    assert not translate.compare(tmp_path / "s.md", tmp_path / "t.md", "en", "de")["errors"]
    for f in ("s.md", "t.md"):
        assert not citations.check_citations((tmp_path / f).read_text().split("##")[0], refs)["missing_from_list"]


@pytest.mark.parametrize("w", sorted(set(workflow.load_all()) - {"lifecycle"}))
def test_every_workflow_can_be_finished(w, tmp_path):
    """Walk through each plan in order, with files for its artifacts, until nothing is left."""
    p = workflow.plan(w, approach="quantitative", human=True, folder=tmp_path)
    (tmp_path / "f.txt").write_text("x")
    for s in p["steps"]:
        assert s["id"] in workflow.status(tmp_path)["ready"], (w, s["id"])
        workflow.complete(tmp_path, s["id"], {a: tmp_path / "f.txt" for a in s["produces"]}, "Anika Rao" if s.get("gate") == "researcher" else None)
    assert workflow.status(tmp_path)["complete"]


def test_lifecycle_puts_ethics_before_data():
    s = {x["id"]: x for x in workflow.plan("lifecycle", approach="qualitative", human=True)["steps"]}
    assert "ethics_evidence" in s["collect"]["requires"] and s["ethics"]["skill"].startswith("21") and s["analyse_qual"]["skill"].startswith("16")
    assert "ethics_evidence" not in {x["id"]: x for x in workflow.plan("lifecycle", approach="qualitative", human=False)["steps"]}["collect"]["requires"]


def test_every_pack_sets_every_new_skill_for_its_field():
    seen = {}
    for d in disciplines.list_packs():
        s = disciplines.load_pack(d)["skill_settings"]
        assert len(s) == 14 and all(len(v["use"]) >= 2 for v in s.values())
        for k, v in s.items():
            assert (key := (k, tuple(v["use"]))) not in seen, (d, seen[key])  # settings are written for the field, not copied
            seen[key] = d
    assert disciplines.setting("medical-health", "30")["skill"] == "30-ai-model-evaluation" and "TRIPOD+AI" in str(disciplines.setting("medical-health", "30"))
    with pytest.raises(PhdriError):
        disciplines.setting("medical-health", "05")
