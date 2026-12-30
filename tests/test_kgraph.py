import json
import re
import xml.etree.ElementTree as ET

import pytest

from phdri import kgraph
from phdri.common import PhdriError

ILL = "Illustrative study of "


def rec(i, year=2020, **k):
    return {"id": i, "title": f"{ILL}{i} in long enough words", "year": year, **k}


def make(tmp_path, recs, relations=None, name="r.json"):
    f = tmp_path / name
    f.write_text(json.dumps({"studies": recs, "relations": relations or []}), encoding="utf-8")
    out = tmp_path / "g.json"
    r = kgraph.build([f], out)
    return r, kgraph.load(out)


def test_edges_carry_source_page_and_origin(tmp_path):
    _, g = make(tmp_path, [rec("A", authors="Smith, Jane; Lee, Kim", method=["survey"], findings=[{"id": "F1", "text": "Support helps", "page": 7}], doi="10.1000/x")])
    assert all(e["source"] and e["origin"] for e in g["edges"])
    assert next(e for e in g["edges"] if e["type"] == "reports")["page"] == 7
    assert {n["label"] for n in g["nodes"] if n["type"] == "author"} == {"Smith, Jane", "Lee, Kim"}


def test_same_paper_from_bib_and_json_merges(tmp_path):
    (tmp_path / "l.bib").write_text("@article{k, title={Illustrative study of A in long enough words}, author={Smith, Jane}, year={2020}, doi={10.1000/ABC}, journal={J Ex}}", encoding="utf-8")
    (tmp_path / "r.json").write_text(json.dumps([rec("A", topics=["x"])]), encoding="utf-8")
    r = kgraph.build([tmp_path / "l.bib", tmp_path / "r.json"], tmp_path / "g.json")
    assert r["by_type"]["paper"] == 1 and r["by_type"]["journal"] == 1 and r["by_type"]["topic"] == 1


def test_orcid_merges_and_similar_names_are_only_reported(tmp_path):
    o = "0000-0002-1825-0097"
    r, _ = make(tmp_path, [rec("A", authors=[{"family": "Khan", "given": "S"}]), rec("B", authors=[{"family": "Khan", "given": "Sara"}]), rec("C", authors=[{"family": "Khan", "given": "Tariq"}]),
                           rec("D", authors=[{"family": "Ito", "given": "M", "orcid": o}]), rec("E", authors=[{"family": "Ito", "given": "Mei", "orcid": "https://orcid.org/" + o}])])
    assert r["by_type"]["author"] == 4
    assert [sorted(x["names"]) for x in r["ambiguous_authors"]] == [["Khan, S", "Khan, Sara"]]


def test_coupling_and_cocitation_by_hand(tmp_path):
    # A cites X,Y,Z; B cites X,Y; C cites Z. Coupling A-B = 2 of sqrt(3*2). X and Y are cited together twice.
    _, g = make(tmp_path, [rec("X"), rec("Y"), rec("Z"), rec("A", cites=["X", "Y", "Z"]), rec("B", cites=["X", "Y"]), rec("C", cites=["Z"])])
    p = kgraph.related(g, "coupling")["pairs"]
    assert len(p) == 1 and p[0]["shared"] == 2 and p[0]["strength"] == pytest.approx(2 / 6 ** .5, abs=1e-3)
    q = kgraph.related(g, "cocitation")["pairs"]
    assert len(q) == 1 and {q[0]["a"]["label"][len(ILL)], q[0]["b"]["label"][len(ILL)]} == {"X", "Y"}
    top = kgraph.central(g)
    assert top["ranking"][0]["cited_in_graph"] == 2 and "not quality" in top["note"]


def test_outside_references_count_for_coupling(tmp_path):
    _, g = make(tmp_path, [rec("A", cites=["10.9000/one", "10.9000/two"]), rec("B", cites=["10.9000/one", "10.9000/two"])])
    assert kgraph.related(g)["pairs"][0]["shared"] == 2


def test_themes_need_enough_papers(tmp_path):
    recs = [rec(f"P{i}", 2010 + i % 5, topics=["old"]) for i in range(10)] + [rec(f"Q{i}", 2020 + i % 3, topics=["new"] if i < 6 else ["old"]) for i in range(12)]
    _, g = make(tmp_path, recs)
    t = {x["theme"]: x for x in kgraph.themes(g)["themes"]}
    assert t["new"]["state"] == "emerging in this set" and t["new"]["recent_share"] == .5
    assert t["old"]["state"] == "declining in this set"
    _, small = make(tmp_path, recs[-12:])
    assert {x["state"] for x in kgraph.themes(small)["themes"]} == {"too few papers to say"}


def test_contradictions_separate_recorded_from_candidates(tmp_path):
    f = lambda i, d: [{"id": i, "text": f"finding {i}", "page": 3, "outcome": "Burnout", "direction": d}]
    _, g = make(tmp_path, [rec("A", findings=f("F1", "negative")), rec("B", findings=f("F2", "positive")), rec("C", findings=f("F3", "none"))],
                [{"from": "F1", "to": "F2", "type": "contradicts", "page": 9, "basis": "same scale"}])
    c = kgraph.contradictions(g)
    assert len(c["recorded"]) == 1 and c["recorded"][0]["a"]["page"] == 3 and c["recorded"][0]["basis"] == "same scale"
    assert [x["kind"] for x in c["candidates"]] == ["opposite directions"] + ["effect against no clear effect"] * 2


def test_relation_to_unknown_record_is_reported(tmp_path):
    r, g = make(tmp_path, [rec("A")], [{"from": "A", "to": "Nope", "type": "supports"}])
    assert any("Nope" in n for n in r["notes"]) and not g["edges"]


def test_filter_and_path(tmp_path):
    _, g = make(tmp_path, [rec("A", 2010, topics=["t"], authors="Old, Ann"), rec("B", 2020, topics=["t"]), rec("C", 2021, topics=["z"])])
    new = kgraph.select(g, from_year=2015)
    assert "Old, Ann" not in {n["label"] for n in new["nodes"]} and len([n for n in new["nodes"] if n["type"] == "paper"]) == 2
    assert kgraph.path(g, "A", "B")["length"] == 2 and not kgraph.path(g, "A", "C")["connected"]
    with pytest.raises(PhdriError) as e:
        kgraph.resolve(g, "illustrative study")
    assert e.value.code == "ambiguous_node"


def test_paper_batch_output_is_marked_draft(tmp_path):
    r = {"file": "a.pdf", "title": f"{ILL}drafts and more", "doi": None, "designs": [{"design": "survey", "mentions": 2}], "results": [{"text": "We found X", "page": 2}], "datasets": [{"text": "a sentence", "page": 1}], "status": "draft_unverified"}
    (tmp_path / "b.json").write_text(json.dumps({"ok": True, "result": {"records": [r]}}), encoding="utf-8")
    b = kgraph.build([tmp_path / "b.json"], tmp_path / "g.json")
    assert set(b["by_origin"]) == {"draft"} and "dataset" not in b["by_type"]


def test_openalex_links(tmp_path, monkeypatch):
    from integrations import http

    _, g = make(tmp_path, [rec("A", doi="10.1000/a"), rec("B", doi="10.1000/b"), rec("C")])
    with pytest.raises(PhdriError) as e:
        kgraph.add_citations(g)
    assert e.value.code == "offline"
    sent = []

    def fake(url, params=None, *a, **k):
        sent.append(params)
        return {"results": [{"id": "W1", "doi": "https://doi.org/10.1000/a", "referenced_works": ["W2", "W9"]}, {"id": "W2", "doi": "https://doi.org/10.1000/b", "referenced_works": []}]}
    monkeypatch.setattr(http, "get_json", fake)
    r = kgraph.add_citations(g)
    assert r["links_added"] == 1 and len(r["not_found"]) == 1 and len(r["no_reference_list"]) == 1
    assert "Illustrative" not in json.dumps(sent)  # identifiers only
    assert next(n for n in g["nodes"] if n.get("doi") == "10.1000/a")["references"] == ["W9"]
    assert kgraph.add_citations(g)["links_added"] == 0


def test_exports(tmp_path):
    evil = "</script><script>alert(1)</script> \x0b & title that is long"
    _, g = make(tmp_path, [{"id": "A", "title": evil, "year": 2020, "topics": ["=cmd()"], "authors": "Smith, J"}, rec("B", topics=["=cmd()"])])
    kgraph.export(g, tmp_path / "g.graphml")
    root = ET.parse(tmp_path / "g.graphml").getroot()
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    assert len(root.findall(f".//{ns}node")) == len(g["nodes"]) and len(root.findall(f".//{ns}edge")) == len(g["edges"])
    kgraph.export(g, tmp_path / "n.csv")
    assert "'=cmd()" in (tmp_path / "n.csv").read_text(encoding="utf-8-sig") and (tmp_path / "n-links.csv").exists()
    kgraph.export(g, tmp_path / "m.html")
    page = (tmp_path / "m.html").read_text(encoding="utf-8")
    assert page.count("<script>") == 1 and page.count("</script>") == 1 and "default-src 'none'" in page and not re.search(r"(src|href)\s*=", page) and "innerHTML" not in page


def test_communities_find_two_blocks(tmp_path):
    _, g = make(tmp_path, [rec(f"A{i}", topics=["a", "b"]) for i in range(6)] + [rec(f"B{i}", topics=["c", "d"]) for i in range(6)])
    c = kgraph.communities(g)
    assert len(c["groups"]) == 2 and c["modularity"] >= .5 - 1e-9
