import json

import pytest


@pytest.fixture
def data(tmp_path):
    f = tmp_path / "d.csv"
    f.write_text("y,g\n1,a\n2,a\n4,a\n5,b\n7,b\n9,b\n")
    return f


def test_help_and_usage(cli):
    r = cli("stats", "run")
    assert not r["ok"] and r["error"]["code"] == "usage"
    assert cli("nonsense")["error"]["code"] == "usage"


def test_stats(cli, data, tmp_path):
    r = cli("stats", "run", "--data", data, "--test", "t_independent", "--params", '{"outcome":"y","group":"g"}')["result"]
    assert r["n"] == 6 and r["provenance"]["dataset_sha256"]
    p = tmp_path / "p.json"
    p.write_text('{"outcome":"y","group":"g"}')
    assert cli("stats", "run", "--data", data, "--test", "kruskal", "--params", f"@{p}")["ok"]
    assert cli("stats", "run", "--data", data, "--test", "kruskal", "--params", "{bad")["error"]["code"] == "bad_json"
    assert "t.test" in cli("stats", "code", "--test", "t_independent", "--params", f"@{p}")["result"]["r"]
    assert cli("stats", "power", "--design", "t_independent", "--effect", "0.5")["result"]["n_total"] == 128


def test_doc_and_paper(cli, make_pdf, tmp_path):
    f = make_pdf()
    r = cli("doc", "extract", f, "--max-chars", "50")["result"]
    assert len(r["pages"][0]["text"]) == 50 and any("cut at 50" in w for w in r["warnings"])
    assert cli("paper", "batch", tmp_path, "--matrix", tmp_path / "m.xlsx")["result"]["analysed"] == 1
    assert (tmp_path / "m.xlsx").exists()
    assert cli("doc", "extract", tmp_path / "no.pdf")["error"]["code"] == "file_not_found"


def test_lit(cli, tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps([{"title": "A long enough title", "year": 2020, "doi": "10.1/x"}] * 2))
    r = cli("lit", "dedupe", f, "--out", tmp_path / "u.json")["result"]
    assert r["removed_count"] == 1 and len(json.loads((tmp_path / "u.json").read_text())) == 1
    assert cli("lit", "matrix", f, "--out", tmp_path / "m.md")["result"]["rows"] == 2


def test_project_and_workflow(cli, tmp_path):
    assert cli("project", "init", tmp_path, "--title", "T")["ok"]
    assert cli("project", "add", tmp_path, "--role", "student", "--type", "milestone", "--data", '{"title":"Ch 1"}')["result"]["id"] == "M1"
    assert cli("project", "update", tmp_path, "--role", "student", "--id", "M1", "--data", '{"status":"approved"}')["error"]["code"] == "permission_denied"
    assert len(cli("workflow", "list")["result"]) == 11
    assert cli("workflow", "plan", "empirical-paper", "--approach", "quantitative", "--save", tmp_path)["ok"]
    f = tmp_path / "p.json"
    f.write_text("{}")
    assert cli("workflow", "complete", tmp_path, "--step", "profile", "--artifact", f"data_profile={f}")["result"]["ready"] == ["plan"]
    assert cli("workflow", "status", tmp_path)["result"]["steps"][0]["state"] == "done"


def test_disciplines(cli):
    r = cli("discipline", "list")
    assert len(r["result"]) == 8
    p = cli("workflow", "plan", "lifecycle", "--discipline", "arts-humanities", "--approach", "interpretive", "--no-human")
    assert p["ok"], p
    assert "analyse_quant" not in [s["id"] for s in p["result"]["steps"]]


def test_viz_and_claims(cli, data, tmp_path):
    s = tmp_path / "s.json"
    s.write_text(json.dumps({"kind": "box", "data": "d.csv", "x": "g", "y": "y", "formats": ["png"], "dpi": 72}))
    assert cli("viz", "render", s, "--out", tmp_path / "f")["result"]["n"] == 6
    c = tmp_path / "c.json"
    c.write_text('{"claims":[{"id":"C1","type":"evidence","text":"x"}]}')
    assert cli("claims", "check", c)["result"]["passed"] is False


def test_offline_search_is_an_honest_failure(cli):
    r = cli("search", "papers", "sleep memory")
    text = json.dumps(r).lower()
    assert "offline" in text
