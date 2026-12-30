"""Skills 28 to 30: bibliometrics, spatial data and model evaluation."""
import json
import sqlite3
import struct

import numpy as np
import pandas as pd
import pytest

from phdri import aieval, biblio, geo
from phdri.common import PhdriError


def code(e):
    return e.value.code


# ---- bibliometrics

def test_h_and_g_index():
    assert biblio.h_index([10, 8, 5, 4, 3]) == 4 and biblio.h_index([]) == 0 and biblio.h_index([0, 0]) == 0
    assert biblio.g_index([10, 8, 5, 4, 3]) == 5


def test_reference_keys_match_across_formats():
    k = biblio._refkey
    assert k("Smith J, 1999, NATURE, V1, P1, DOI 10.1000/ABC") == k("Smith, J. (1999) Title. Nature. https://doi.org/10.1000/abc")
    assert k("no year here") is None


def test_lotka_finds_the_exponent_that_made_the_data():
    n = {k: round(600 / k ** 2) for k in range(1, 35)}
    recs, a = [], 0
    for k, c in n.items():
        for _ in range(c):
            a += 1
            name = "Q" + "".join(chr(97 + int(d)) for d in str(a))
            recs += [{"title": f"{name} {i}", "year": 2000, "authors": [f"{name}, X"], "journal": f"J{i % 5}"} for i in range(k)]
    r = biblio.laws({"records": recs})["lotka"]
    assert r["authors"] == a and 1.9 < r["exponent"] < 2.3 and r["fits"]


def test_vosviewer_and_gexf_files(tmp_path):
    d = {"records": [{"title": str(i), "year": 2000, "terms": ["a \"b\"", "c", "d"][: 2 + i % 2]} for i in range(6)]}
    r = biblio.network(d, "terms", out=tmp_path / "m.txt")
    rows = (tmp_path / "m.txt").read_text().splitlines()
    assert rows[0].split("\t")[:3] == ["id", "label", "cluster"] and '"' not in rows[1] and len(r["files"]) == 2
    import networkx as nx

    biblio.network(d, "terms", out=tmp_path / "m.gexf")
    assert len(nx.read_gexf(tmp_path / "m.gexf")) == 3


def test_openalex_collection_keeps_references(monkeypatch, tmp_path):
    from integrations import http

    page = {"meta": {"count": 9, "next_cursor": None}, "results": [{"id": "https://openalex.org/W1", "title": "A", "publication_year": 2020, "referenced_works": ["https://openalex.org/W7", "https://openalex.org/W8"], "authorships": [{"author": {"display_name": "Ana Rao"}, "countries": ["IN", "PE"], "institutions": []}], "cited_by_count": 3, "keywords": [{"display_name": "Soil"}]}]}
    monkeypatch.setattr(http, "get_json", lambda *a, **k: page)
    r = biblio.fetch("soil", tmp_path / "o.json", limit=50)
    assert "Only part" in r["note"]
    d = biblio.load([tmp_path / "o.json"])["records"][0]
    assert d["countries"] == ["IN", "PE"] and len(d["refs"]) == 2 and d["terms"] == ["soil"]


# ---- spatial data

pyproj = pytest.importorskip("pyproj")
pytest.importorskip("shapely")
SQ = [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]
HOLE = [[2, 2], [4, 2], [4, 4], [2, 4], [2, 2]]


def shapefile(p, prj=True):
    def rec(n, rings):
        pts = [q for r in rings for q in r]
        at = [sum(len(r) for r in rings[:i]) for i in range(len(rings))]
        b = struct.pack("<i4d2i", 5, 0, 0, 10, 10, len(rings), len(pts)) + struct.pack(f"<{len(at)}i", *at) + b"".join(struct.pack("<2d", *q) for q in pts)
        return struct.pack(">2i", n, len(b) // 2) + b

    body = rec(1, [SQ, HOLE]) + struct.pack(">2i", 2, 2) + struct.pack("<i", 0)
    p.write_bytes(struct.pack(">7i", 9994, 0, 0, 0, 0, 0, (100 + len(body)) // 2) + struct.pack("<2i8d", 1000, 5, *[0] * 8) + body)
    head = struct.pack("<4BIHH20x", 3, 26, 1, 1, 2, 32 + 64 + 1, 1 + 5 + 6)
    f = lambda n, t, w: n.encode().ljust(11, b"\0") + t + b"\0" * 4 + bytes([w]) + b"\0" * 15
    p.with_suffix(".dbf").write_bytes(head + f("name", b"C", 5) + f("v", b"N", 6) + b"\r" + b" north   1.5" + b"        ****"[:12])
    if prj:
        p.with_suffix(".prj").write_text(pyproj.CRS("EPSG:32643").to_wkt("WKT1_ESRI"))


def test_shapefile_with_hole_empty_shape_and_missing_value(tmp_path):
    shapefile(tmp_path / "a.shp")
    d = geo.load(tmp_path / "a.shp")
    g = d["features"][0]
    assert len(g["geometry"]["coordinates"]) == 2 and g["properties"] == {"name": "north", "v": 1.5} and d["features"][1]["geometry"] is None
    r = geo.info(tmp_path / "a.shp")
    assert r["crs"]["name"].startswith("WGS") and any("no geometry" in p["problem"] for p in r["problems"])


def test_shapefile_without_prj_is_not_ready(tmp_path):
    shapefile(tmp_path / "a.shp", prj=False)
    r = geo.info(tmp_path / "a.shp")
    assert r["crs"] is None and not r["ready"]


def test_geopackage_is_read_only_and_multi_layer_asks(tmp_path):
    p = tmp_path / "a.gpkg"
    con = sqlite3.connect(p)
    con.executescript("create table gpkg_contents(table_name, data_type); create table gpkg_geometry_columns(table_name, column_name, srs_id); create table gpkg_spatial_ref_sys(srs_id, organization, organization_coordsys_id, definition); insert into gpkg_spatial_ref_sys values(32643,'EPSG',32643,'');")
    for t in ("one", "two"):
        con.execute(f"create table {t}(fid integer, geom blob, name text)")
        con.execute("insert into gpkg_contents values(?, 'features')", (t,))
        con.execute("insert into gpkg_geometry_columns values(?, 'geom', 32643)", (t,))
        con.execute(f"insert into {t} values(1, ?, 'x')", (b"GP\0\1" + struct.pack("<i", 32643) + struct.pack("<BI2d", 1, 1, 500000., 2e6),))
    con.commit()
    con.close()
    before = p.read_bytes()
    with pytest.raises(PhdriError) as e:
        geo.load(p)
    assert code(e) == "choose_layer"
    d = geo.load(p, layer="two")
    assert d["crs"] == "EPSG:32643" and d["features"][0]["geometry"]["coordinates"] == [500000., 2e6] and p.read_bytes() == before


def test_kml_and_entity_attack(tmp_path):
    k = '<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark><name>P</name><Point><coordinates>75.0,18.0,0</coordinates></Point><ExtendedData><Data name="v"><value>3</value></Data></ExtendedData></Placemark></kml>'
    (tmp_path / "a.kml").write_text(k)
    f = geo.load(tmp_path / "a.kml")["features"][0]
    assert f["geometry"]["coordinates"] == [75.0, 18.0] and f["properties"]["v"] == "3"
    (tmp_path / "b.kml").write_text('<!DOCTYPE k [<!ENTITY a SYSTEM "file:///etc/passwd">]><kml><Placemark><name>&a;</name></Placemark></kml>')
    with pytest.raises(PhdriError):
        geo.load(tmp_path / "b.kml")


def test_round_trip_and_provenance(tmp_path):
    (tmp_path / "p.csv").write_text("lon,lat,id\n75.5,18.5,a\n75.6,18.6,b\n")
    geo.convert(tmp_path / "p.csv", tmp_path / "u.csv", "EPSG:32643")
    r = geo.convert(tmp_path / "u.csv", tmp_path / "b.geojson", crs="EPSG:32643")
    c = json.loads((tmp_path / "b.geojson").read_text())["features"][0]["geometry"]["coordinates"]
    assert np.allclose(c, [75.5, 18.5], atol=1e-7)
    rec = json.loads((tmp_path / "b.geojson.provenance.json").read_text())
    assert rec["source"] == "u.csv" and rec["result_crs"]["code"] == "EPSG:4326" and r["features"] == 2


def test_mask_moves_every_point_within_the_limits(tmp_path):
    rng = np.random.default_rng(0)
    P = np.c_[500000 + rng.uniform(0, 5000, 60), 2e6 + rng.uniform(0, 5000, 60)]
    pd.DataFrame(P, columns=["x", "y"]).to_csv(tmp_path / "p.csv", index=False)
    geo.mask(tmp_path / "p.csv", tmp_path / "m.csv", 200, 800, crs="EPSG:32643")
    d = np.sqrt(((pd.read_csv(tmp_path / "m.csv", encoding="utf-8-sig")[["x", "y"]].to_numpy() - P) ** 2).sum(1))
    assert d.min() >= 199.9 and d.max() <= 800.1


def test_raster_index_zones_and_grid(tmp_path):
    r = {"transform": (500000., 100., 0., 2000300., 0., -100.), "crs": "EPSG:32643"}
    a = np.array([[.6, .6, .2], [.6, .6, .2], [.4, .4, np.nan]])
    geo._write_tif(tmp_path / "nir.tif", a, r, "nir")
    geo._write_tif(tmp_path / "red.tif", np.full((3, 3), .2), r, "red")
    x = geo.index(tmp_path / "nir.tif", 1, 1, second=tmp_path / "red.tif", out=tmp_path / "n.tif")
    assert x["pixels"] == 8 and abs(x["quantiles"][-1] - .5) < 1e-6
    i = geo.info(tmp_path / "n.tif")
    assert i["crs"]["code"] == "EPSG:32643" and i["bounds"] == [500000., 2000000., 500300., 2000300.] and abs(i["bands"][0]["missing_share"] - 1 / 9) < 1e-9
    z = {"type": "Polygon", "coordinates": [[[500000, 2000100], [500200, 2000100], [500200, 2000300], [500000, 2000300], [500000, 2000100]]]}
    (tmp_path / "z.geojson").write_text(json.dumps({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "EPSG:32643"}}, "features": [{"type": "Feature", "geometry": z, "properties": {}}]}))
    q = geo.zones(tmp_path / "n.tif", tmp_path / "z.geojson")["zones"][0]
    assert q["pixels"] == 4 and abs(q["mean"] - .5) < 1e-6


def test_map_is_drawn(tmp_path):
    (tmp_path / "p.csv").write_text("lon,lat,v\n" + "".join(f"{75 + i / 100},{18 + i % 3 / 100},{i}\n" for i in range(9)))
    assert geo.draw(tmp_path / "p.csv", tmp_path / "m.png", "v")["classes"] and (tmp_path / "m.png").stat().st_size > 5000


# ---- model evaluation

def table(n=240, seed=0):
    r = np.random.default_rng(seed)
    a, b = r.normal(size=(2, n))
    y = (r.random(n) < 1 / (1 + np.exp(-2 * a))).astype(int)
    return pd.DataFrame({"unit": np.arange(n) // 2, "a": a, "b": b, "t": np.arange(n), "y": np.where(y, "yes", "no")})


def test_delong_equals_the_pair_count_and_the_bootstrap():
    r = np.random.default_rng(3)
    y = r.integers(0, 2, 300)
    s, q = y + r.normal(0, 1.2, 300), y + r.normal(0, 1.5, 300)
    A, C = aieval._delong(np, y, s, q)
    p, n = s[y == 1], s[y == 0]
    assert abs(A[0] - ((p[:, None] > n).mean() + .5 * (p[:, None] == n).mean())) < 1e-12
    b = [np.subtract(*aieval._delong(np, y[i], s[i], q[i])[0]) for i in (r.integers(0, 300, 300) for _ in range(1500))]
    assert abs(np.std(b) - np.sqrt(C[0, 0] + C[1, 1] - 2 * C[0, 1])) < .003


def test_wilson_matches_the_known_interval():
    assert np.allclose(aieval._wilson(5, 10), [.2366, .7634], atol=1e-4)


def test_split_by_time_puts_the_future_in_the_test_set(tmp_path):
    d = table()
    d.sample(frac=1, random_state=1).to_csv(tmp_path / "d.csv", index=False)
    aieval.split(tmp_path / "d.csv", "y", tmp_path / "s.csv", time="t")
    s = pd.read_csv(tmp_path / "s.csv", encoding="utf-8-sig")
    assert s.t[s.split == "test"].min() > s.t[s.split == "train"].max() and (s.split == "test").sum() == 48


def test_nested_cv_test_log_and_predictions(tmp_path):
    table().to_csv(tmp_path / "d.csv", index=False)
    aieval.split(tmp_path / "d.csv", "y", tmp_path / "s.csv", group="unit")
    r = aieval.cross_validate(tmp_path / "s.csv", "y", ["linear"], "split", "unit", drop=["t"], positive="yes", out=tmp_path / "f.csv")
    assert r["models"][0]["model"] == "linear" and r["models"][0]["mean"] > .7 and r["models"][-1]["mean"] == .5 and r["test_rows_kept_aside"] == 48
    compile((tmp_path / "f-repeat.py").read_text(), "f", "exec")
    a = aieval.final_test(tmp_path / "s.csv", "y", "linear", group="unit", drop=["t"], positive="yes", out=tmp_path / "p.csv", explain=True, noise=True)
    b = aieval.final_test(tmp_path / "s.csv", "y", "linear", group="unit", drop=["t"], positive="yes")
    assert a["times_this_test_set_was_used"] == 1 and b["times_this_test_set_was_used"] == 2 and "scored 2 times" in b["note"]
    assert a["importance"]["features"][0]["feature"] == "a" and a["robustness"][3]["loss"] > .02
    s = aieval.scores(tmp_path / "p.csv", "y_true", "prob", positive="yes")["models"][0]
    assert abs(s["auc"] - a["test_score"]) < 1e-9


def test_shap_is_reported_as_missing_or_computed(tmp_path):
    table().to_csv(tmp_path / "d.csv", index=False)
    aieval.split(tmp_path / "d.csv", "y", tmp_path / "s.csv")
    r = aieval.final_test(tmp_path / "s.csv", "y", "linear", drop=["t", "unit"], positive="yes", explain=True)["shap"]
    assert r["computed"] or "not installed" in r["why"]


def test_regression_and_local_explanation(tmp_path):
    r = np.random.default_rng(0)
    X = r.normal(size=(200, 2))
    pd.DataFrame({"a": X[:, 0], "b": X[:, 1], "y": 3 * X[:, 0] + r.normal(0, .1, 200)}).to_csv(tmp_path / "d.csv", index=False)
    aieval.split(tmp_path / "d.csv", "y", tmp_path / "s.csv")
    t = aieval.final_test(tmp_path / "s.csv", "y", "linear")
    assert t["metric"] == "neg_mean_absolute_error" and -.12 < t["test_score"] < -.05
    e = aieval.explain_case(tmp_path / "s.csv", "y", "linear", 1)
    assert e["contributions"][0]["feature"] == "a" and e["fit_r2"] > 0


def test_report_never_calls_cross_validation_a_test(tmp_path):
    table().to_csv(tmp_path / "d.csv", index=False)
    (tmp_path / "cv.json").write_text(json.dumps(aieval.cross_validate(tmp_path / "d.csv", "y", ["linear"], drop=["t"], positive="yes")))
    r = aieval.report(tmp_path / "r.md", "Model", cv=tmp_path / "cv.json")
    text = (tmp_path / "r.md").read_text()
    assert "Cross-validated scores are not test performance" in text and len(r["to_complete"]) >= 5


def test_text_copies_across_the_split_are_found(tmp_path):
    long = "The committee agreed that the river had flooded the lower town twice"
    pd.DataFrame({"text": [long, long.upper() + "!"] + [f"{long} number {i} in the year {i}" for i in range(30)], "part": ["train", "test"] + ["train", "test"] * 15, "y": ["a", "a"] + ["a", "b"] * 15}).to_csv(tmp_path / "d.csv", index=False)
    r = aieval.check(tmp_path / "d.csv", "y", "part")
    assert any("same text" in p["problem"] for p in r["problems"])
