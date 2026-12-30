"""The 17 server tools for skills 21 to 34: results, permissions, and what they refuse."""
import asyncio
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("mcp")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)) if str(ROOT) not in sys.path else None
from integrations import mcp_server as M  # noqa: E402

NEW = {"research_ethics_check", "generate_consent_document", "create_data_management_plan", "validate_dataset_metadata", "generate_questionnaire", "review_academic_manuscript", "search_patent_prior_art", "analyse_research_software",
       "benchmark_research_algorithm", "run_simulation_workflow", "perform_bibliometric_analysis", "analyse_geospatial_dataset", "evaluate_ai_model", "prepare_academic_cv", "assess_research_impact", "discover_academic_conferences", "translate_academic_document"}
READ_ONLY = {"research_ethics_check", "validate_dataset_metadata", "search_patent_prior_art", "analyse_research_software", "benchmark_research_algorithm", "perform_bibliometric_analysis", "evaluate_ai_model", "discover_academic_conferences"}


def T(skill, name):
    return json.loads((next((ROOT / "skills").glob(f"{skill}-*")) / "templates" / name).read_text(encoding="utf-8"))


def ok(r):
    assert r["ok"], r["error"]
    json.dumps(r)
    return r["result"]


def code(r):
    assert not r["ok"]
    return r["error"]["code"]


def tree(p):
    return {str(f.relative_to(p)): f.read_bytes() for f in p.rglob("*") if f.is_file()}


def test_ethics_documents_and_data_plan(tmp_path):
    plan = T(21, "ethics-plan.json")
    r = ok(M.research_ethics_check(plan))
    assert "approv" in json.dumps(r).lower()
    f = tmp_path / "sheet.md"
    ok(M.generate_consent_document(plan, "information_sheet", str(f)))
    assert "[TO COMPLETE" in f.read_text() and ok(M.research_ethics_check(document_path=str(f)))["document"]
    before = f.read_bytes()
    assert code(M.generate_consent_document(plan, "information_sheet", str(f))) == "file_exists" and f.read_bytes() == before
    assert code(M.research_ethics_check()) == "invalid_input"
    assert ok(M.create_data_management_plan(T(22, "dmp.json"), str(tmp_path / "d.docx"))) and (tmp_path / "d.docx").exists()
    (tmp_path / "p").mkdir()
    assert not ok(M.research_ethics_check(project_dir=str(tmp_path / "p")))["approval"]["may_collect_data"]


def test_dataset_record_and_questionnaire(tmp_path):
    rec = {**T(22, "dataset-record.json"), "files": [{"file": "d.csv", "description": "answers"}]}
    pd.DataFrame({"email": ["a@example.org", "b@example.org"], "score": [1, 2]}).to_csv(tmp_path / "d.csv", index=False)
    r = ok(M.validate_dataset_metadata(rec, str(tmp_path)))
    assert set(r) == {"metadata", "fair", "release"} and not r["release"]["may_be_shared"]
    q = T(23, "questionnaire.json")
    assert "form" not in ok(M.generate_questionnaire(q))
    ok(M.generate_questionnaire(q, str(tmp_path / "q.docx")))
    assert (tmp_path / "q.docx").exists() and code(M.generate_questionnaire({"title": "x"})) in ("invalid_input", "schema_error")


def test_review_rehearsal(tmp_path):
    m = tmp_path / "m.md"
    m.write_text("# Shade and heat\n\n## Abstract\n\nWe measured heat in twelve streets.\n\n## Methods\n\nTwelve streets were measured on ten days with one logger each.\n\n## Results\n\nShade lowered the temperature by 2.1 degrees (p = .03).\n\n## Conclusion\n\nShade causes better health.\n")
    d = str(tmp_path / "r")
    assert code(M.review_academic_manuscript(d, "start")) == "invalid_input"
    ok(M.review_academic_manuscript(d, "start", [str(m)], "Shade"))
    ok(M.review_academic_manuscript(d, "status"))
    r = M.review_academic_manuscript(d, "assess")  # no reviewer has written yet: that must not read as ready
    assert not r["ok"] or "ready" not in str(r["result"].get("readiness", "")).split()[:1]


def test_patents_software_and_times(tmp_path):
    inv = T(25, "invention.json")
    r = ok(M.search_patent_prior_art(inv, claims={"US1": "1. A device comprising a sensor and a pump, wherein the pump is driven by the sensor."}))
    assert set(r) == {"search_plan", "comparison"} and "patentab" in json.dumps(r).lower()
    assert code(M.search_patent_prior_art()) == "invalid_input"
    (tmp_path / "a.py").write_text("import numpy as np\nopen('/tmp/never_run_me','w').write('x')\nx = np.random.normal(size=3)\n")
    assert ok(M.analyse_research_software(str(tmp_path / "a.py"))) and not Path("/tmp/never_run_me").exists()
    assert code(M.benchmark_research_algorithm()) == "invalid_input"
    r = ok(M.benchmark_research_algorithm(runs={"commands": ["old", "new"], "runs": [{"command": c, "size": 10, "seconds": (2 - c) * (1 + .01 * k)} for c in (0, 1) for k in range(5)]}))
    assert r["comparisons"][0]["reads"] == "second is faster" and abs(r["comparisons"][0]["ratio_of_medians"] - 2) < 1e-9


def test_simulation_steps_and_no_code_in_equations(tmp_path):
    m = T(27, "model.json")
    ok(M.run_simulation_workflow(m, "check"))
    ok(M.run_simulation_workflow(m, "run", output_path=str(tmp_path / "run.csv")))
    assert (tmp_path / "run.csv").exists() and code(M.run_simulation_workflow(m, "calibrate")) == "invalid_input"
    assert "function" in json.dumps(ok(M.run_simulation_workflow(m, "code", language="matlab")))
    bad = json.loads(json.dumps(m))
    next(iter(bad["states"].values()))["equation"] = "__import__('os').system('touch /tmp/never_run_me')"
    assert not M.run_simulation_workflow(bad, "run")["ok"] and not Path("/tmp/never_run_me").exists()


def test_publications_places_and_models(tmp_path):
    (tmp_path / "r.ris").write_text("".join(f"TY  - JOUR\nAU  - Rao, A.\nPY  - {2015 + i}\nTI  - Soil water study number {i} in dry fields\nT2  - Soil Journal\nKW  - soil water\nKW  - sensor\nER  - \n\n" for i in range(6)))
    assert ok(M.perform_bibliometric_analysis([str(tmp_path / "r.ris")]))["records"] == 6
    ok(M.perform_bibliometric_analysis([str(tmp_path / "r.ris")], "terms"))
    assert code(M.perform_bibliometric_analysis([str(tmp_path / "r.ris")], "evolution")) == "invalid_input"
    rng = np.random.default_rng(0)
    pd.DataFrame({"lon": 77 + rng.random(30) * .1, "lat": 13 + rng.random(30) * .1, "v": rng.normal(size=30)}).to_csv(tmp_path / "p.csv", index=False)
    kw = {"crs": "EPSG:4326", "x": "lon", "y": "lat"}
    ok(M.analyse_geospatial_dataset(str(tmp_path / "p.csv"), **kw))
    assert "moran_i" in ok(M.analyse_geospatial_dataset(str(tmp_path / "p.csv"), "moran", "v", **kw))
    assert code(M.analyse_geospatial_dataset(str(tmp_path / "p.csv"), "moran", **kw)) == "invalid_input"
    ok(M.analyse_geospatial_dataset(str(tmp_path / "p.csv"), "map", "v", output_path=str(tmp_path / "m.png"), **kw))
    x = rng.normal(size=120)
    p = 1 / (1 + np.exp(-x))
    pd.DataFrame({"x": x, "y": (rng.random(120) < p).astype(int), "p": p, "hat": (p > .5).astype(int), "g": ["a", "b"] * 60}).to_csv(tmp_path / "d.csv", index=False)
    f = str(tmp_path / "d.csv")
    ok(M.evaluate_ai_model(f, "y"))
    ok(M.evaluate_ai_model(f, "y", "scores", score="p"))
    ok(M.evaluate_ai_model(f, "y", "groups", prediction="hat", group="g"))
    assert code(M.evaluate_ai_model(f, "y", "groups")) == "invalid_input"


def test_career_impact_conferences(tmp_path):
    r = ok(M.prepare_academic_cv(T(31, "record.json"), statement="I am a researcher with an interest in field work and in teaching students of all years at two places. I have published forty papers."))
    assert "cv" not in r and r["statement"]["sentences_to_check"]
    r = ok(M.assess_research_impact(T(32, "impact.json"), str(tmp_path / "i.md")))
    assert r["matrix"]["effects"] and (tmp_path / "i.md").exists()
    r = ok(M.discover_academic_conferences(T(33, "conferences.json")["conferences"], today="2026-01-15"))
    assert "conferences" in r and "evidence" in r


def test_translation_support(tmp_path):
    s, t = tmp_path / "s.md", tmp_path / "t.md"
    s.write_text("The dose was 1,204.5 mg (Rao, 2021) and $x^2$ was fitted.\n")
    ok(M.translate_academic_document(str(s), "protect", output_path=str(tmp_path / "p.md")))
    t.write_text("Die Dosis betrug 1.204,5 mg (Rao, 2021) und $x^2$ wurde angepasst.\n")
    assert not ok(M.translate_academic_document(str(s), "check", "de", translation_path=str(t)))["errors"]
    assert code(M.translate_academic_document(str(s), "check")) == "invalid_input" and code(M.translate_academic_document(str(s), "restore", output_path=str(tmp_path / "o.md"))) == "invalid_input"


def test_read_only_tools_change_nothing(tmp_path):
    f = tmp_path / "d.csv"
    pd.DataFrame({"x": range(60), "y": [0, 1] * 30}).to_csv(f, index=False)
    (tmp_path / "a.py").write_text("print(1)\n")
    before = tree(tmp_path)
    M.research_ethics_check(T(21, "ethics-plan.json"), project_dir=str(tmp_path))
    M.validate_dataset_metadata({**T(22, "dataset-record.json"), "files": [{"file": "d.csv", "description": "d"}]}, str(tmp_path), str(tmp_path))
    M.analyse_research_software(str(tmp_path))
    M.evaluate_ai_model(str(f), "y")
    M.evaluate_ai_model(str(f), "y", "compare", models=["baseline"])
    for n, a in (("generate_questionnaire", (T(23, "questionnaire.json"),)), ("prepare_academic_cv", (T(31, "record.json"),)), ("assess_research_impact", (T(32, "impact.json"),)), ("analyse_geospatial_dataset", (str(f),))):
        getattr(M, n)(*a)  # without output_path these write nothing either
    assert tree(tmp_path) == before


def test_allowed_folder_holds_for_new_tools(tmp_path, monkeypatch):
    inside, outside = tmp_path / "in", tmp_path / "out"
    inside.mkdir(), outside.mkdir()
    (outside / "s.csv").write_text("a,y\n1,0\n2,1\n")
    monkeypatch.setenv("PHDRI_ALLOWED_ROOTS", str(inside))
    o = str(outside / "x.md")
    calls = [M.generate_consent_document(T(21, "ethics-plan.json"), "consent_form", o), M.create_data_management_plan(T(22, "dmp.json"), o), M.generate_questionnaire(T(23, "questionnaire.json"), o), M.assess_research_impact(T(32, "impact.json"), o),
             M.analyse_research_software(str(outside)), M.perform_bibliometric_analysis([str(outside / "s.csv")]), M.analyse_geospatial_dataset(str(outside / "s.csv")), M.evaluate_ai_model(str(outside / "s.csv"), "y"),
             M.translate_academic_document(str(outside / "s.csv"), "terms", output_path=str(inside / "g.csv")), M.run_simulation_workflow(T(27, "model.json"), output_path=str(outside / "r.csv")), M.review_academic_manuscript(str(outside), "start", [str(outside / "s.csv")]),
             M.research_ethics_check(project_dir=str(outside)), M.validate_dataset_metadata({**T(22, "dataset-record.json"), "files": [{"file": "s.csv", "description": "d"}]}, str(outside)), M.benchmark_research_algorithm(str(outside / "s.csv"))]
    assert [code(c) for c in calls] == ["path_not_allowed"] * len(calls) and [p.name for p in outside.iterdir()] == ["s.csv"]


def test_over_a_real_connection(tmp_path):
    from mcp import ClientSession, StdioServerParameters, stdio_client

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "integrations" / "mcp_server.py")], env={**os.environ, "PHDRI_OFFLINE": "1", "USPTO_API_KEY": "x"})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = {t.name: t for t in (await s.list_tools()).tools}
            calls = [("research_ethics_check", {"plan": T(21, "ethics-plan.json")}), ("run_simulation_workflow", {"model": T(27, "model.json")}), ("assess_research_impact", {"record": T(32, "impact.json")}), ("search_patent_prior_art", {"uspto_query": "soil sensor"})]
            return tools, [json.loads((await s.call_tool(n, a)).content[0].text) for n, a in calls]

    tools, out = asyncio.run(asyncio.wait_for(go(), 120))
    assert NEW <= set(tools) and all(len(tools[n].description) > 150 for n in NEW)
    assert {n for n in NEW if tools[n].annotations.read_only_hint} == READ_ONLY
    assert [o["ok"] for o in out] == [True, True, True, False] and out[3]["error"]["code"] == "offline"


def test_version_31_tools(tmp_path):
    f = tmp_path / "p.md"
    f.write_text("# Results\n\nWe asked 40 nurses in one hospital. Mood rose by 2 points in the garden group. The method was chosen for its low cost and for ease of use.\n", encoding="utf-8")
    e = str(tmp_path / "e")
    ok(M.trace_research_evidence(e, "start", title="Gardens"))
    ok(M.trace_research_evidence(e, "add", entries={"sources": [{"key": "a", "kind": "document", "citation": "Notes 2024", "file": str(f)}], "claims": [{"text": "Mood rose in the garden group", "class": "evidence", "origin": "model", "evidence": [{"source": "a", "relation": "supports", "quote": "Mood rose by 2 points in the garden group."}]}]}))
    ok(M.trace_research_evidence(e, "check"))
    assert not ok(M.trace_research_evidence(e, "status"))["by_standing"].get("directly_supported")
    assert ok(M.trace_research_evidence(e, "trace", claim_id="C1")) and ok(M.trace_research_evidence(e, "coverage", files=[str(f)])) and ok(M.trace_research_evidence(e, "report", output_path=str(tmp_path / "e.md")))
    assert code(M.trace_research_evidence(e, "trace")) == "invalid_input" and code(M.trace_research_evidence(e, "report", output_path=str(f))) == "file_exists"
    s = str(tmp_path / "s")
    ok(M.prepare_supervisor_review(s, "start", [str(f)]))
    reading = {"pages_read": [1], "areas": {"sampling": {"judgement": "needs_work", "reason": "One hospital only."}}, "strengths": [], "questions": [], "findings": [{"title": "One hospital", "area": "sampling", "basis": "quote", "quote": "40 nurses in one hospital", "severity": "moderate", "why": "Other hospitals may differ in many ways.", "revision": "State the limit in the discussion."}]}
    ok(M.prepare_supervisor_review(s, "add", reading=reading))
    assert ok(M.prepare_supervisor_review(s, "status")) and ok(M.prepare_supervisor_review(s, "report", output_path=str(tmp_path / "s.docx")))
    q = str(tmp_path / "q")
    ok(M.evaluate_research_output(q, "start", str(f)))
    assert ok(M.evaluate_research_output(q, "show"))["verified"] is False and ok(M.evaluate_research_output(q, "report", output_path=str(tmp_path / "q.md"))) and code(M.evaluate_research_output(q, "start")) == "invalid_input"
