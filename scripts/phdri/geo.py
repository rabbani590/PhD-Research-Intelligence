"""Spatial data: read, check, reproject, join, measure, test and map, keeping the reference system and origin of every file.

GeoJSON, KML, CSV with coordinates, Shapefile, GeoPackage and GeoTIFF are read without GIS software. pyproj and shapely are needed for reprojection and geometry checks.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import struct
from pathlib import Path

from .common import PhdriError, check_path, clean, need, now, sha256, write_atomic, write_table

VECTOR = (".geojson", ".json", ".kml", ".csv", ".tsv", ".xlsx", ".shp", ".gpkg")
LON, LAT = ("longitude", "long", "lon", "lng", "x", "easting", "decimallongitude"), ("latitude", "lat", "y", "northing", "decimallatitude")
KIND = {1: "Point", 2: "LineString", 3: "Polygon", 4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon", 7: "GeometryCollection"}


def _crs(c):
    pp = need("pyproj")
    try:
        return pp.CRS.from_user_input(c)
    except pp.exceptions.CRSError as exc:
        raise PhdriError("unknown_crs", f"The reference system '{str(c)[:80]}' is not known.", "Use an EPSG code, such as EPSG:4326 or EPSG:32643.") from exc


def _name(c) -> dict | None:
    if c is None:
        return None
    c = _crs(c)
    code = c.to_epsg()
    return {"code": f"EPSG:{code}" if code else None, "name": c.name, "kind": "geographic (degrees)" if c.is_geographic else "projected" if c.is_projected else "other", "unit": c.axis_info[0].unit_name if c.axis_info else None}


# ---- readers. Each returns (features [{geometry, properties}], crs or None, notes)

def _geojson(p):
    from .common import read_json

    d = read_json(p)
    if not isinstance(d, dict) or d.get("type") not in ("FeatureCollection", "Feature", *KIND.values()):
        raise PhdriError("invalid_input", f"'{p.name}' is not GeoJSON.")
    fs = d["features"] if d["type"] == "FeatureCollection" else [d] if d["type"] == "Feature" else [{"geometry": d, "properties": {}}]
    named, notes = (((d.get("crs") or {}).get("properties") or {}).get("name")), []
    crs = "EPSG:4326"
    if named and not re.search(r"CRS84|4326", str(named)):
        crs = str(named)
        notes.append("The file names its own reference system. Current GeoJSON (RFC 7946) allows only WGS 84 longitude and latitude, so other programs may place it wrongly.")
    return [{"geometry": f.get("geometry"), "properties": f.get("properties") or {}} for f in fs if isinstance(f, dict)], crs, notes


def _kml(p):
    from defusedxml import ElementTree as ET

    try:
        root = ET.fromstring(p.read_bytes())
    except Exception as exc:
        raise PhdriError("unreadable_file", f"'{p.name}' could not be read as KML.", str(exc)[:150]) from exc
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    pts = lambda e: [[float(v) for v in c.split(",")[:2]] for c in (e.text or "").split()]
    find = lambda e, n: [x for x in e.iter() if tag(x) == n]

    def geom(e):
        t = tag(e)
        if t in ("Point", "LineString"):
            c = [q for x in find(e, "coordinates") for q in pts(x)]
            return {"type": t, "coordinates": c[0] if t == "Point" else c} if c else None
        if t == "Polygon":
            rings = [pts(c) for b in ("outerBoundaryIs", "innerBoundaryIs") for r in find(e, b) for c in find(r, "coordinates")]
            return {"type": "Polygon", "coordinates": rings}
        if t == "MultiGeometry":
            return {"type": "GeometryCollection", "geometries": [g for x in e if (g := geom(x))]}
        return None

    out = []
    for pm in find(root, "Placemark"):
        props = {tag(x): (x.text or "").strip() for x in pm if tag(x) in ("name", "description")}
        props |= {x.get("name"): next((v.text for v in x if tag(v) == "value"), None) for x in find(pm, "Data")} | {x.get("name"): x.text for x in find(pm, "SimpleData")}
        out.append({"geometry": next((g for x in pm if (g := geom(x))), None), "properties": props})
    return out, "EPSG:4326", []


def _table(p, x=None, y=None):
    from .datasets import load_data

    df = load_data(p)
    low = {str(c).strip().lower(): c for c in df.columns}
    x, y = x or next((low[k] for k in LON if k in low), None), y or next((low[k] for k in LAT if k in low), None)
    if x not in df.columns or y not in df.columns:
        raise PhdriError("no_coordinates", f"'{p.name}' has no recognised coordinate columns.", f"Name them with --x and --y. Columns: {', '.join(map(str, df.columns))[:200]}")
    pd = need("pandas")
    a, b = pd.to_numeric(df[x], errors="coerce"), pd.to_numeric(df[y], errors="coerce")
    fs = [{"geometry": {"type": "Point", "coordinates": [float(i), float(j)]} if i == i and j == j else None, "properties": {str(k): v for k, v in r.items() if k not in (x, y)}} for i, j, r in zip(a, b, df.astype(object).where(df.notna(), None).to_dict("records"))]
    deg = str(x).lower() in LON[:4] + LON[-1:]
    return fs, "EPSG:4326" if deg else None, [f"Coordinates come from '{x}' and '{y}'. " + ("WGS 84 is assumed because the columns are longitude and latitude. Confirm the datum." if deg else "The file does not say which reference system they use.")]


def _ring_area(r):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:])) / 2


def _shp(p):
    raw = p.read_bytes()
    if len(raw) < 100 or struct.unpack(">i", raw[:4])[0] != 9994:
        raise PhdriError("unreadable_file", f"'{p.name}' is not a shapefile.")
    dbf, prj, notes = (next((q for q in p.parent.iterdir() if q.stem == p.stem and q.suffix.lower() == s), None) for s in (".dbf", ".prj", ".cpg"))
    enc = (notes.read_text(errors="ignore").strip() if notes else "") or "utf-8"
    notes, geo, i = [], [], 100
    try:
        while i + 8 <= len(raw):
            n = struct.unpack(">i", raw[i + 4:i + 8])[0] * 2
            b, i = raw[i + 8:i + 8 + n], i + 8 + n
            t = struct.unpack("<i", b[:4])[0] % 10
            if t == 0:
                geo.append(None)
            elif t == 1:
                geo.append({"type": "Point", "coordinates": list(struct.unpack("<2d", b[4:20]))})
            elif t == 8:
                k = struct.unpack("<i", b[36:40])[0]
                v = struct.unpack(f"<{2 * k}d", b[40:40 + 16 * k])
                geo.append({"type": "MultiPoint", "coordinates": [list(q) for q in zip(v[::2], v[1::2])]})
            else:
                k, m = struct.unpack("<2i", b[36:44])
                at = [*struct.unpack(f"<{k}i", b[44:44 + 4 * k]), m]
                v = struct.unpack(f"<{2 * m}d", b[44 + 4 * k:44 + 4 * k + 16 * m])
                q = [list(z) for z in zip(v[::2], v[1::2])]
                parts = [q[a:c] for a, c in zip(at, at[1:])]
                if t == 3:
                    geo.append({"type": "LineString", "coordinates": parts[0]} if k == 1 else {"type": "MultiLineString", "coordinates": parts})
                else:  # clockwise rings are shells, the others are holes
                    polys = [[r] for r in parts if _ring_area(r) <= 0] or [[parts[0]]]
                    for h in (r for r in parts if _ring_area(r) > 0 and all(r is not s[0] for s in polys)):
                        inside = lambda s: _inside(h[0], [s[0]]) or _inside(h[len(h) // 2], [s[0]])
                        next((s for s in polys if inside(s)), polys[-1]).append(h)
                    geo.append({"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys})
        rows = []
        if dbf:
            d = dbf.read_bytes()
            n, head, size = struct.unpack("<IHH", d[4:12])
            cols = [(d[k:k + 11].split(b"\0")[0].decode(enc, "replace"), chr(d[k + 11]), d[k + 16]) for k in range(32, head - 1, 32) if d[k] != 13]
            for r in range(n):
                s, row = head + r * size + 1, {}
                for name, typ, w in cols:
                    v = d[s:s + w].decode(enc, "replace").strip(" \0")
                    s += w
                    row[name] = None if v == "" or set(v) == {"*"} else (float(v) if "." in v or "e" in v.lower() else int(v)) if typ in "NF" else v
                rows.append(row)
    except (struct.error, LookupError, ValueError, IndexError) as exc:
        raise PhdriError("unreadable_file", f"'{p.name}' or its .dbf file is damaged.", str(exc)[:150]) from exc
    if not dbf:
        notes.append("The .dbf file is missing, so there are no attributes.")
    if not prj:
        notes.append("The .prj file is missing, so the reference system is unknown.")
    if dbf and len(rows) != len(geo):
        raise PhdriError("inconsistent_file", f"The shapefile has {len(geo)} shapes and {len(rows)} rows.")
    return [{"geometry": g, "properties": rows[k] if dbf else {}} for k, g in enumerate(geo)], prj.read_text(errors="replace").strip() if prj else None, notes


def _wkb(b, i=0):
    e = "<" if b[i] else ">"
    t = struct.unpack(e + "I", b[i + 1:i + 5])[0]
    i += 5
    if t & 0x20000000:
        i += 4
    dims = 2 + bool(t & 0x80000000) + bool(t & 0x40000000)
    t &= 0xFFFFFFF
    dims += {0: 0, 1: 1, 2: 1, 3: 2}[t // 1000]
    t %= 1000

    def num(i):
        return struct.unpack(e + "I", b[i:i + 4])[0], i + 4

    def seq(i):
        n, i = num(i)
        v = struct.unpack(f"{e}{n * dims}d", b[i:i + 8 * n * dims])
        return [[v[k], v[k + 1]] for k in range(0, len(v), dims)], i + 8 * n * dims

    if t == 1:
        v = struct.unpack(e + "2d", b[i:i + 16])
        return (None if v[0] != v[0] else {"type": "Point", "coordinates": list(v)}), i + 8 * dims
    if t == 2:
        c, i = seq(i)
        return {"type": "LineString", "coordinates": c}, i
    n, i = num(i)
    if t == 3:
        rings = []
        for _ in range(n):
            r, i = seq(i)
            rings.append(r)
        return {"type": "Polygon", "coordinates": rings}, i
    if t not in KIND:
        raise ValueError(f"geometry type {t} is not supported")
    parts = []
    for _ in range(n):
        g, i = _wkb(b, i)
        parts.append(g)
    return ({"type": KIND[t], "geometries": parts} if t == 7 else {"type": KIND[t], "coordinates": [g["coordinates"] for g in parts]}), i


def _gpkg(p, layer=None):
    con = sqlite3.connect(f"{p.absolute().as_uri()}?mode=ro", uri=True)
    try:
        lay = con.execute("select c.table_name, g.column_name, g.srs_id from gpkg_contents c join gpkg_geometry_columns g on g.table_name = c.table_name order by 1").fetchall()
        if not lay:
            raise PhdriError("empty_file", f"'{p.name}' has no vector layer.")
        if layer is None and len(lay) > 1:
            raise PhdriError("choose_layer", f"'{p.name}' has {len(lay)} layers.", "Name one with --layer: " + ", ".join(x[0] for x in lay))
        got = next((x for x in lay if layer in (None, x[0])), None)
        if not got:
            raise PhdriError("choose_layer", f"There is no layer '{layer}'.", ", ".join(x[0] for x in lay))
        srs = con.execute("select organization, organization_coordsys_id, definition from gpkg_spatial_ref_sys where srs_id = ?", (got[2],)).fetchone()
        cur = con.execute('select * from "' + got[0].replace('"', '""') + '"')
        cols, out = [c[0] for c in cur.description], []
        for r in cur:
            d = dict(zip(cols, r))
            b, g = d.pop(got[1]), None
            if b:
                if b[:2] != b"GP":
                    raise ValueError("not a GeoPackage geometry")
                g = None if b[3] & 16 else _wkb(b, 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[b[3] >> 1 & 7])[0]
            out.append({"geometry": g, "properties": {k: v for k, v in d.items() if not isinstance(v, bytes)}})
    except (sqlite3.Error, struct.error, ValueError, KeyError, IndexError) as exc:
        raise PhdriError("unreadable_file", f"'{p.name}' could not be read as a GeoPackage.", str(exc)[:150]) from exc
    finally:
        con.close()
    return out, None if not srs or got[2] <= 0 else f"{srs[0]}:{srs[1]}" if str(srs[0]).upper() == "EPSG" else srs[2], [f"Layer '{got[0]}'."] if layer or len(lay) > 1 else []


def load(path, x=None, y=None, layer=None, crs=None) -> dict:
    """Read a vector file. crs states what the coordinates are, when the file does not; it does not move them."""
    p = check_path(path)
    e = p.suffix.lower()
    if e in (".geojson", ".json"):
        f, c, n = _geojson(p)
    elif e == ".kml":
        f, c, n = _kml(p)
    elif e in (".csv", ".tsv", ".xlsx"):
        f, c, n = _table(p, x, y)
    elif e == ".shp":
        f, c, n = _shp(p)
    elif e == ".gpkg":
        f, c, n = _gpkg(p, layer)
    else:
        raise PhdriError("unsupported_type", f"'{p.name}' is not a supported vector file.", "Use " + ", ".join(VECTOR))
    if not f:
        raise PhdriError("empty_file", f"'{p.name}' has no features.")
    said = c
    if crs:
        _crs(crs)
        if c and _crs(c) != _crs(crs):
            n = [*n, f"The file states {_name(c)['name']}, and {_name(crs)['name']} was used instead because it was given."]
        c = crs
    return {"path": p, "features": f, "crs": c, "stated": said, "notes": n}


def _coords(g):
    if not g:
        return
    if g["type"] == "GeometryCollection":
        for h in g["geometries"]:
            yield from _coords(h)
        return

    def walk(c):
        if c and isinstance(c[0], (int, float)):
            yield c
        else:
            for x in c:
                yield from walk(x)
    yield from walk(g["coordinates"])


def _shape(g):
    return need("shapely.geometry", "shapely").shape(g)


def _inside(pt, poly):
    x, y, hit = pt[0], pt[1], False
    for r in poly:
        for (a, b), (c, d) in zip((q[:2] for q in r), (q[:2] for q in r[1:])):
            if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
                hit = not hit
    return hit


def info(path, x=None, y=None, layer=None, crs=None, bounds=None) -> dict:
    """What a file holds and what is wrong with it."""
    p = check_path(path)
    if p.suffix.lower() in (".tif", ".tiff"):
        return raster_info(p)
    d = load(path, x, y, layer, crs)
    fs, kinds, prob = d["features"], {}, []
    add = lambda level, what, rows=None: prob.append({"level": level, "problem": what, **({"count": len(rows), "rows": rows[:20]} if rows is not None else {})})
    pts, empty, bad, zero, seen, dup = [], [], [], [], {}, []
    for i, f in enumerate(fs, 1):
        g = f["geometry"]
        c = list(_coords(g)) if g else []
        kinds[g["type"] if g else "none"] = kinds.get(g["type"] if g else "none", 0) + 1
        if not c:
            empty.append(i)
            continue
        if any(not all(math.isfinite(v) for v in q[:2]) for q in c):
            bad.append(i)
            continue
        pts += c
        if any(q[0] == 0 and q[1] == 0 for q in c):
            zero.append(i)
        k = json.dumps(g, sort_keys=True)
        dup += [i] if k in seen else []
        seen.setdefault(k, i)
    if not pts:
        raise PhdriError("no_coordinates", "No feature has usable coordinates.")
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    box = [min(xs), min(ys), max(xs), max(ys)]
    C = _crs(d["crs"]) if d["crs"] else None
    if C is None:
        add("error", "The reference system is unknown. Distances, areas and overlays cannot be trusted until the source of the data confirms it.")
        if box[0] >= -180 and box[2] <= 180 and box[1] >= -90 and box[3] <= 90:
            add("note", "The numbers would fit degrees of longitude and latitude. This is a guess, not evidence.")
    elif C.is_geographic:
        out = [i for i, f in enumerate(fs, 1) if any(abs(q[0]) > 180 or abs(q[1]) > 90 for q in _coords(f["geometry"]))]
        if out:
            add("error", "Coordinates lie outside longitude -180 to 180 or latitude -90 to 90. Longitude and latitude may be swapped, or the data may be projected.", out)
        add("note", "Coordinates are in degrees. Reproject before measuring distance or area.")
    else:
        a = C.area_of_use
        if a:
            pp = need("pyproj")
            w = pp.Transformer.from_crs(C, "EPSG:4326", always_xy=True).transform((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            if not all(map(math.isfinite, w)) or not (a.south - 5 <= w[1] <= a.north + 5) or (a.west <= a.east and not a.west - 5 <= w[0] <= a.east + 5):
                add("error", f"The centre of the data falls outside the area for which {C.name} is meant. The stated reference system may be wrong.")
    if bounds:
        b = [float(v) for v in str(bounds).split(",")]
        off = [i for i, f in enumerate(fs, 1) if any(not (b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3]) for q in _coords(f["geometry"]))]
        if off:
            add("error", "Features lie outside the study area that was given.", off)
    if empty:
        add("error", "Features have no geometry.", empty)
    if bad:
        add("error", "Coordinates are not numbers.", bad)
    if zero:
        add("warning", "Coordinates are exactly 0, 0, which usually marks a failed lookup.", zero)
    if dup:
        add("warning", "Features repeat the geometry of an earlier one.", dup)
    if len([k for k in kinds if k != "none" and k.replace("Multi", "")]) and len({k.replace("Multi", "") for k in kinds if k != "none"}) > 1:
        add("warning", "The file mixes points, lines or polygons. Most programs need one kind per layer.")
    if any("Polygon" in k for k in kinds):
        try:
            sv = need("shapely.validation", "shapely")
            wrong = [(i, sv.explain_validity(s)) for i, f in enumerate(fs, 1) if f["geometry"] and "Polygon" in f["geometry"]["type"] and not (s := _shape(f["geometry"])).is_valid]
            if wrong:
                add("error", "Polygons are not valid: " + "; ".join(f"{i}: {w}" for i, w in wrong[:5]), [i for i, _ in wrong])
        except PhdriError:
            add("note", "Polygon validity was not checked, because shapely is not installed.")
    prec = [len(str(v).split(".")[1]) for q in pts[:2000] for v in q[:2] if "." in str(v) and "e" not in str(v)]
    if C is not None and C.is_geographic and prec and max(prec) >= 4 and set(kinds) <= {"Point", "MultiPoint", "none"}:
        add("note", "Points are given to about 10 metres or better. If they are homes, patients, participants, protected species or heritage sites, do not publish them as they are. See geo mask.")
    fields = {}
    for f in fs:
        for k, v in f["properties"].items():
            z = fields.setdefault(k, {"missing": 0, "types": set()})
            z["missing"] += v is None or v == ""
            if v not in (None, ""):
                z["types"].add(type(v).__name__)
    return clean({"file": p.name, "sha256": sha256(p), "features": len(fs), "geometry": kinds, "crs": _name(d["crs"]), "crs_source": "given by you" if crs else "stated in the file or format" if d["stated"] else None, "bounds": box,
                  "fields": {k: {"missing": v["missing"], "types": sorted(v["types"])} for k, v in fields.items()}, "problems": prob, "ready": not any(q["level"] == "error" for q in prob), "notes": d["notes"]})


def _move(g, tr):
    if g is None:
        return None
    if g["type"] == "GeometryCollection":
        return {**g, "geometries": [_move(h, tr) for h in g["geometries"]]}

    def walk(c):
        return list(tr.transform(c[0], c[1])) if c and isinstance(c[0], (int, float)) else [walk(x) for x in c]
    return {"type": g["type"], "coordinates": walk(g["coordinates"])}


def _known(d):
    if not d["crs"]:
        raise PhdriError("crs_missing", f"The reference system of '{d['path'].name}' is unknown.", "Find it in the source's documentation and give it with --crs. Do not guess.")
    return _crs(d["crs"])


def project(d, to) -> dict:
    a, b = _known(d), _crs(to)
    if a == b:
        return d
    tr = need("pyproj").Transformer.from_crs(a, b, always_xy=True)
    out = {**d, "features": [{**f, "geometry": _move(f["geometry"], tr)} for f in d["features"]], "crs": to, "operation": tr.description, "accuracy_m": tr.accuracy if tr.accuracy and tr.accuracy >= 0 else None}
    if any(not all(map(math.isfinite, q[:2])) for f in out["features"] for q in _coords(f["geometry"])):
        raise PhdriError("outside_crs", f"Some coordinates cannot be expressed in {b.name}.", "Check the reference systems and look for outlying points.")
    return out


def _metric(d):
    """Coordinates in metres: the file's own projection, or the UTM zone of its centre."""
    C = _known(d)
    if C.is_projected and C.axis_info[0].unit_conversion_factor == 1 and C.to_epsg() != 3857:
        return d, C.name
    w = project(d, "EPSG:4326")
    q = [c for f in w["features"] for c in _coords(f["geometry"])]
    lon, lat = sum(c[0] for c in q) / len(q), sum(c[1] for c in q) / len(q)
    if max(c[0] for c in q) - min(c[0] for c in q) > 9 or abs(lat) > 80:
        raise PhdriError("choose_projection", "The data cover too wide an area for one UTM zone.", "Reproject first, to a national grid or an equal-distance projection for the region.")
    code = f"EPSG:{(32600 if lat >= 0 else 32700) + int((lon + 180) // 6) % 60 + 1}"
    return project(w, code), _crs(code).name + " (chosen from the centre of the data)"


def save(d, out, steps) -> dict:
    """GeoJSON in WGS 84, or CSV with x and y, plus a record of where it came from."""
    p = check_path(out, must_exist=False)
    if p.exists() and p.samefile(d["path"]):
        raise PhdriError("would_overwrite", "The source file is never overwritten.", "Give another name.")
    if p.suffix.lower() == ".geojson":
        w = project(d, "EPSG:4326") if _known(d) != _crs("EPSG:4326") else d
        write_atomic(p, json.dumps(clean({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": f["geometry"], "properties": f["properties"]} for f in w["features"]]}), ensure_ascii=False, default=str))
        crs = "EPSG:4326"
    elif p.suffix.lower() == ".csv":
        if any(f["geometry"] and f["geometry"]["type"] != "Point" for f in d["features"]):
            raise PhdriError("invalid_input", "Only points can be saved as CSV.", "Use .geojson.")
        crs = d["crs"]
        write_table([{"x": f["geometry"]["coordinates"][0] if f["geometry"] else None, "y": f["geometry"]["coordinates"][1] if f["geometry"] else None, **f["properties"]} for f in d["features"]], p)
    else:
        raise PhdriError("bad_format", f"Cannot write '{p.suffix}'.", "Use .geojson or .csv.")
    rec = p.with_name(p.name + ".provenance.json")
    write_atomic(rec, json.dumps(clean({"source": d["path"].name, "source_sha256": sha256(d["path"]), "source_crs": _name(d["stated"]), "result_crs": _name(crs), "steps": steps, "transformation": d.get("operation"), "stated_accuracy_m": d.get("accuracy_m"), "date": now()}), indent=1, ensure_ascii=False))
    return {"file": str(p), "provenance": str(rec), "features": len(d["features"]), "crs": _name(crs)}


def convert(path, out, to=None, **kw) -> dict:
    d = load(path, **kw)
    r = project(d, to) if to else d
    if to and Path(out).suffix.lower() == ".geojson" and _crs(to) != _crs("EPSG:4326"):
        raise PhdriError("invalid_input", "GeoJSON holds WGS 84 only.", "Leave out --to, or save points as .csv.")
    return {**save(r, out, [f"reference system taken as {kw.get('crs')}"] * bool(kw.get("crs")) + ([f"reprojected to {to}"] if to else [])), "accuracy_m": r.get("accuracy_m"), "notes": d["notes"]}


def mask(path, out, least=100.0, most=1000.0, seed=None, **kw) -> dict:
    """Move each point by a random distance and direction (donut mask), so that a home cannot be read off a map."""
    np = need("numpy")
    if not 0 < least < most:
        raise PhdriError("invalid_input", "The smallest move must be above zero and below the largest.")
    d, used = _metric(load(path, **kw))
    if any(f["geometry"] and f["geometry"]["type"] != "Point" for f in d["features"]):
        raise PhdriError("invalid_input", "Only points can be masked.")
    rng = np.random.default_rng(seed)
    fs = []
    for f in d["features"]:
        g = f["geometry"]
        if g:
            r, a = math.sqrt(rng.uniform(least ** 2, most ** 2)), rng.uniform(0, 2 * math.pi)
            g = {"type": "Point", "coordinates": [g["coordinates"][0] + r * math.cos(a), g["coordinates"][1] + r * math.sin(a)]}
        fs.append({"geometry": g, "properties": f["properties"]})
    return {**save({**d, "features": fs}, out, [f"each point moved {least:g} to {most:g} m at random"]), "measured_in": used, "note": "Masking lowers the risk and does not remove it: choose the distances from the population density, and remove names and rare attributes too. Do not publish the seed. Analyses at distances near the size of the move are no longer valid."}


# ---- measuring and testing

def _points(d):
    out = []
    for f in d["features"]:
        g = f["geometry"]
        if not g:
            out.append(None)
        elif g["type"] == "Point":
            out.append(g["coordinates"][:2])
        else:
            c = _shape(g).centroid
            out.append([c.x, c.y])
    return out


def _weights(P, d, k, within, contig, np):
    """Row-standardised spatial weights as a dense matrix."""
    n = len(P)
    if n > 5000:
        raise PhdriError("too_large", "This check is limited to 5,000 features.", "Use PySAL or GeoDa for larger layers.")
    if contig:
        sh = need("shapely")
        g = [_shape(f["geometry"]) for f in d["features"] if f["geometry"]]
        W, tree = np.zeros((n, n)), sh.STRtree(g)
        a, b = tree.query(g, predicate="touches")
        W[a, b] = 1
        how = "polygons that share a border or corner (queen contiguity)"
    else:
        D = np.sqrt(((P[:, None] - P[None]) ** 2).sum(-1))
        np.fill_diagonal(D, np.inf)
        if within:
            W, how = (D <= within).astype(float), f"features within {within:g} m"
        else:
            if not 1 <= k < n:
                raise PhdriError("invalid_input", "k must be at least 1 and below the number of features.")
            W = np.zeros((n, n))
            W[np.repeat(np.arange(n), k), np.argsort(D, axis=1, kind="stable")[:, :k].ravel()] = 1
            how = f"the {k} nearest features"
    return W, how


def autocorrelation(path, value, k=8, within=None, contiguity=False, perms=999, seed=0, out=None, **kw) -> dict:
    """Moran's I for the layer, local Moran and Getis-Ord Gi* for each feature, with permutation tests and false-discovery control."""
    np = need("numpy")
    d = load(path, **kw)
    d["features"] = [f for f in d["features"] if f["geometry"]]
    if not any(value in f["properties"] for f in d["features"]):
        raise PhdriError("missing_column", f"There is no field '{value}'.", "Fields: " + ", ".join(d["features"][0]["properties"]))
    n0 = len(d["features"])
    ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    for f in d["features"]:
        if isinstance(v := f["properties"].get(value), str):
            try:
                f["properties"][value] = float(v)
            except ValueError:
                pass
    d["features"] = [f for f in d["features"] if ok(f["properties"].get(value))]
    n = len(d["features"])
    if n < 20:
        raise PhdriError("too_few_cases", f"Only {n} features have a number in '{value}'. At least 20 are needed.")
    m, used = (d, "not needed for shared borders") if contiguity else _metric(d)
    P = None if contiguity else np.array(_points(m), float)
    y = np.array([f["properties"][value] for f in d["features"]], float)
    if y.std() == 0:
        raise PhdriError("no_variation", f"'{value}' has one value everywhere.")
    W, how = _weights(P if P is not None else np.zeros((n, 2)), d, k, within, contiguity, np)
    links = W.sum(1)
    alone = int((links == 0).sum())
    if alone == n:
        raise PhdriError("no_neighbours", "No feature has a neighbour under this rule.", "Give a larger distance.")
    R = np.divide(W, links[:, None], out=np.zeros_like(W), where=links[:, None] > 0)
    z = (y - y.mean()) / y.std()
    S0 = R.sum()
    I = float(n / S0 * (z @ R @ z) / (z @ z))
    rng = np.random.default_rng(seed)
    sim, lz = np.empty(perms), R @ z
    loc = z * lz
    Ws = W + np.eye(n)
    G = Ws @ y / (Ws.sum(1))
    more = np.zeros(n)
    rest = [np.delete(np.arange(n), i) for i in range(n)]
    for t in range(perms):
        s = rng.permutation(z)
        sim[t] = n / S0 * (s @ R @ s) / (z @ z)
    for i in range(n):  # conditional permutation: the value at i stays
        nb = int(links[i])
        if not nb:
            continue
        pick = rng.random((perms, n - 1)).argpartition(nb - 1, axis=1)[:, :nb] if nb < n - 1 else np.tile(np.arange(n - 1), (perms, 1))
        v = z[rest[i]][pick].mean(1)
        a = (v >= lz[i]).sum()
        more[i] = min(a, perms - a)
    p1 = float(((sim >= I).sum() + 1) / (perms + 1))
    ploc = np.minimum(1, (more + 1) / (perms + 1) * 2)
    ploc[links == 0] = np.nan
    order = np.argsort(np.where(np.isnan(ploc), 2, ploc))
    q = np.full(n, np.nan)
    best, live = 1.0, int((~np.isnan(ploc)).sum())
    for r in range(live, 0, -1):
        i = order[r - 1]
        best = min(best, ploc[i] * live / r)
        q[i] = best
    wi, S = Ws.sum(1), y.std()
    gz = (Ws @ y - y.mean() * wi) / (S * np.sqrt((n * (Ws ** 2).sum(1) - wi ** 2) / (n - 1)))
    kind = np.where(z > 0, np.where(lz > 0, "high among high", "high among low"), np.where(lz > 0, "low among high", "low among low"))
    kind = np.where(q <= .05, kind, "not significant")
    count = {c: int((kind == c).sum()) for c in sorted(set(kind))}
    files = None
    if out:
        for i, f in enumerate(d["features"]):
            f["properties"] = {**f["properties"], "local_i": float(loc[i]), "local_p": None if np.isnan(ploc[i]) else float(ploc[i]), "local_q": None if np.isnan(q[i]) else float(q[i]), "cluster": str(kind[i]), "gi_star_z": float(gz[i])}
        files = save(d, out, [f"local Moran and Gi* of {value}; neighbours: {how}; {perms} permutations, seed {seed}"])
    return clean({"field": value, "features": n, "left_out": n0 - n, "neighbours": how, "measured_in": used, "without_neighbours": alone, "moran_i": I, "expected_if_random": -1 / (n - 1), "z": (I - sim.mean()) / sim.std(), "p_one_sided": p1, "permutations": perms, "seed": seed,
                  "reading": "Similar values lie near each other." if p1 <= .05 else "Neighbours differ more than chance would give." if (1 - p1) <= .05 else "No spatial pattern was shown.", "local_clusters": count, "gi_star_range": [float(gz.min()), float(gz.max())], "files": files,
                  "note": "The result depends on the neighbour rule: repeat it with another. Local results use a false-discovery limit of 5 percent. For counts or rates from small populations, use rates and consider smoothing. Ordinary tests and regression treat neighbours as independent, so test the residuals of a model for this pattern too."})


def pattern(path, area=None, perms=199, seed=0, **kw) -> dict:
    """Are points clustered, random or regular? Clark-Evans ratio and Ripley's L against random points in the study area."""
    np, sh = need("numpy"), need("shapely")
    from scipy.spatial import cKDTree

    d0 = load(path, **kw)
    d, used = _metric(d0)
    P = np.array([q for f, q in zip(d["features"], _points(d)) if q and f["geometry"]["type"] == "Point"], float)
    if not 20 <= len(P) <= 5000:
        raise PhdriError("too_few_cases" if len(P) < 20 else "too_large", f"Between 20 and 5,000 points are needed; there are {len(P)}.")
    if area:
        a = project(load(area), d["crs"])
        poly = sh.unary_union([_shape(f["geometry"]) for f in a["features"] if f["geometry"] and "Polygon" in f["geometry"]["type"]])
        if poly.is_empty:
            raise PhdriError("invalid_input", "The study area has no polygon.")
        away = ~sh.contains_xy(poly.buffer(1e-6), P[:, 0], P[:, 1])
        P = P[~away]
        if len(P) < 20:
            raise PhdriError("too_few_cases", "Fewer than 20 points lie inside the study area.")
        frame = f"the area in {Path(area).name}; {int(away.sum())} points outside it were left out"
    else:
        poly, frame = sh.MultiPoint(P).convex_hull, "the smallest convex outline of the points, which makes them look more regular; give the real study area"
    A, n = poly.area, len(P)
    if A <= 0:
        raise PhdriError("invalid_input", "The points lie on one line, so they have no area.")
    x0, y0, x1, y1 = poly.bounds
    rng = np.random.default_rng(seed)
    dist = np.linspace(0, min(x1 - x0, y1 - y0) / 4, 11)[1:]
    sh.prepare(poly)

    def measure(Q):
        t = cKDTree(Q)
        return t.query(Q, 2)[0][:, 1].mean(), np.sqrt(A * (t.count_neighbors(t, dist) - n) / (n * (n - 1)) / math.pi) - dist

    def rand():
        got = np.empty((0, 2))
        while len(got) < n:
            c = rng.uniform((x0, y0), (x1, y1), (4 * n, 2))
            got = np.vstack([got, c[sh.contains_xy(poly, c[:, 0], c[:, 1])]])
        return got[:n]

    nn, L = measure(P)
    S = [measure(rand()) for _ in range(perms)]
    sn, sl = np.array([s[0] for s in S]), np.array([s[1] for s in S])
    p = min(1.0, 2 * min(((sn <= nn).sum() + 1) / (perms + 1), ((sn >= nn).sum() + 1) / (perms + 1)))
    lo, hi = np.percentile(sl, [2.5, 97.5], axis=0)
    return clean({"points": n, "study_area": frame, "area_km2": A / 1e6, "measured_in": used, "mean_nearest_m": nn, "expected_if_random_m": sn.mean(), "ratio": nn / sn.mean(), "p": p, "simulations": perms, "seed": seed,
                  "reading": ("Clustered: neighbours are closer than chance would give." if nn < sn.mean() else "Regular: neighbours are farther apart than chance would give.") if p <= .05 else "Not shown to differ from random.",
                  "ripley_l": [{"distance_m": a, "l_minus_r": b, "random_low": c, "random_high": e, "reading": "clustered" if b > e else "regular" if b < c else "random"} for a, b, c, e in zip(dist, L, lo, hi)],
                  "note": "Random points were drawn in the same area, so edge effects are the same on both sides. Clustering can simply follow population, roads or where people looked: compare with controls before giving a cause. Each distance in Ripley's L is a separate comparison."})


def join(points, polygons, out=None, value=None, field=None, **kw) -> dict:
    """Count points in polygons, and average a value of the points."""
    a = load(points, **kw)
    b = load(polygons)
    if _known(a) != _known(b):
        a = project(a, b["crs"])
    sh = need("shapely")
    P = [(sh.Point(f["geometry"]["coordinates"][:2]), f["properties"]) for f in a["features"] if f["geometry"] and f["geometry"]["type"] == "Point"]
    ix = [f for f in b["features"] if f["geometry"] and "Polygon" in f["geometry"]["type"]]
    if not P or not ix:
        raise PhdriError("invalid_input", "The first file needs points and the second polygons.")
    if value and not any(value in q for _, q in P):
        raise PhdriError("missing_column", f"The points have no field '{value}'.")
    tree, seen = sh.STRtree([p for p, _ in P]), {}
    rows = []
    for i, f in enumerate(ix, 1):
        hit = [int(j) for j in tree.query(_shape(f["geometry"]), predicate="intersects")]
        for j in hit:
            seen[j] = seen.get(j, 0) + 1
        v = []
        for j in hit if value else []:
            try:
                v.append(float(P[j][1].get(value)))
            except (TypeError, ValueError):
                pass
        f["properties"] = {**f["properties"], "points": len(hit), **({f"mean_{value}": sum(v) / len(v) if v else None, f"n_{value}": len(v)} if value else {})}
        rows.append({"polygon": f["properties"].get(field) if field else i, "points": len(hit), **({"mean": sum(v) / len(v) if v else None, "n": len(v)} if value else {})})
    return clean({"points": len(P), "polygons": len(ix), "in_no_polygon": len(P) - len(seen), "in_several": sum(c > 1 for c in seen.values()), "polygons_without_points": sum(r["points"] == 0 for r in rows), "rows": rows[:200], "files": save(b, out, [f"points of {a['path'].name} counted"]) if out else None,
                  "note": "A polygon with no points is not evidence that nothing is there. Counts need a denominator, such as people or area. Results change with the size and borders of the units (the modifiable areal unit problem)."})


def measure(path, out=None, **kw) -> dict:
    """Length and area on the ellipsoid, which do not depend on a projection."""
    pp = need("pyproj")
    d = load(path, **kw)
    w, geod = project(d, "EPSG:4326"), pp.Geod(ellps="WGS84")
    rows = []
    for i, f in enumerate(w["features"], 1):
        g = _shape(f["geometry"]) if f["geometry"] else None
        area = abs(geod.geometry_area_perimeter(need("shapely.ops", "shapely").orient(g))[0]) if g is not None and g.geom_type == "Polygon" else sum(abs(geod.geometry_area_perimeter(need("shapely.ops", "shapely").orient(h))[0]) for h in g.geoms) if g is not None and g.geom_type == "MultiPolygon" else None
        rows.append({"feature": i, "area_km2": area / 1e6 if area is not None else None, "length_km": geod.geometry_length(g) / 1e3 if g is not None and "Point" not in g.geom_type else None})
        d["features"][i - 1]["properties"] = {**d["features"][i - 1]["properties"], **{k: v for k, v in rows[-1].items() if k != "feature" and v is not None}}
    return clean({"features": len(rows), "total_area_km2": sum(r["area_km2"] or 0 for r in rows), "total_length_km": sum(r["length_km"] or 0 for r in rows), "rows": rows[:200], "files": save(d, out, ["geodesic area and length added"]) if out else None, "note": "For polygons, length is the perimeter. Values are geodesic, on WGS 84."})


def blocks(path, size, folds=5, seed=0, out=None, **kw) -> dict:
    """Assign square blocks to folds, so that a model is tested away from where it was trained."""
    np = need("numpy")
    d0 = load(path, **kw)
    d, used = _metric(d0)
    if size <= 0 or folds < 2:
        raise PhdriError("invalid_input", "size must be above 0 and folds at least 2.")
    P = _points(d)
    key = [None if q is None else (math.floor(q[0] / size), math.floor(q[1] / size)) for q in P]
    u = sorted({c for c in key if c})
    if len(u) < folds:
        raise PhdriError("too_few_cases", f"Blocks of {size:g} m give only {len(u)} blocks for {folds} folds.", "Use smaller blocks or fewer folds.")
    rng, load_, got = np.random.default_rng(seed), [0] * folds, {}
    from collections import Counter

    c = Counter(k for k in key if k)
    for b in sorted(rng.permutation(len(u)).tolist(), key=lambda i: -c[u[i]]):
        f = load_.index(min(load_))
        got[u[b]] = f
        load_[f] += c[u[b]]
    for f, k in zip(d0["features"], key):
        f["properties"] = {**f["properties"], "fold": got[k] + 1 if k else None}
    return clean({"blocks": len(u), "folds": folds, "features_per_fold": load_, "measured_in": used, "files": save(d0, out, [f"spatial folds from {size:g} m blocks, seed {seed}"]) if out else None, "note": "Choose the block size above the range over which values resemble each other. Random folds put neighbours on both sides and make a spatial model look better than it is."})


# ---- rasters

GEOKEYS = {1024: "model", 2048: "geographic", 3072: "projected"}


def _tif(path):
    """Bands, transform, reference system and no-data value of a GeoTIFF."""
    np, p = need("numpy"), check_path(path)
    try:
        import rasterio
    except ImportError:
        rasterio = None
    if rasterio:
        try:
            with rasterio.open(p) as r:
                t = r.transform
                return {"path": p, "data": r.read(), "transform": (t.c, t.a, t.b, t.f, t.d, t.e), "crs": r.crs.to_wkt() if r.crs else None, "nodata": r.nodata, "reader": "rasterio"}
        except rasterio.errors.RasterioError as exc:
            raise PhdriError("unreadable_file", f"'{p.name}' could not be read.", str(exc)[:150]) from exc
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = 400_000_000
    try:
        im = Image.open(p)
        tag = im.tag_v2
        layers = []
        for i in range(getattr(im, "n_frames", 1)):
            im.seek(i)
            if i and im.size != Image.open(p).size:
                break  # overviews
            a = np.asarray(im)
            layers += [a] if a.ndim == 2 else [a[..., k] for k in range(a.shape[2])]
    except Exception as exc:
        raise PhdriError("unreadable_file", f"'{p.name}' could not be read as an image.", "Install rasterio for tiled, compressed or many-band files. " + str(exc)[:100]) from exc
    scale, tie, keys, crs, t = tag.get(33550), tag.get(33922), tag.get(34735), None, None
    if scale and tie:
        t = (tie[3] - tie[0] * scale[0], scale[0], 0.0, tie[4] + tie[1] * scale[1], 0.0, -scale[1])
    elif m := tag.get(34264):
        t = (m[3], m[0], m[1], m[7], m[4], m[5])
    if keys:
        k = {keys[i]: keys[i + 3] for i in range(4, len(keys) - 3, 4) if keys[i + 1] == 0}
        code = k.get(3072) or k.get(2048)
        crs = f"EPSG:{code}" if code and code != 32767 else None
        if k.get(1025) == 2 and t:
            t = (t[0] - t[1] / 2, t[1], t[2], t[3] - t[5] / 2, t[4], t[5])
    nd = tag.get(42113)
    try:
        nd = float(str(nd).strip("\0 ")) if nd is not None else None
    except ValueError:
        nd = None
    return {"path": p, "data": np.stack(layers), "transform": t, "crs": crs, "nodata": nd, "reader": "Pillow"}


def _valid(r, b):
    np = need("numpy")
    a = r["data"][b].astype(float)
    a[~np.isfinite(a)] = np.nan
    if r["nodata"] is not None:
        a[r["data"][b] == r["nodata"]] = np.nan
    return a


def raster_info(path) -> dict:
    np = need("numpy")
    r = _tif(path)
    t, prob, bands = r["transform"], [], []
    h, w = r["data"].shape[1:]
    for b in range(min(len(r["data"]), 30)):
        a = _valid(r, b)
        v = a[~np.isnan(a)]
        bands.append({"band": b + 1, "type": str(r["data"].dtype), "missing_share": 1 - v.size / a.size, **({"min": v.min(), "max": v.max(), "mean": v.mean(), "sd": v.std()} if v.size else {})})
        if r["nodata"] is None and v.size and any((v == s).mean() > .01 for s in (-9999, -32768, -3.4028234663852886e38)):
            prob.append({"level": "error", "problem": f"Band {b + 1} holds many -9999 or similar values, and the file states no missing-data value. Statistics are wrong until it is set."})
    if not r["crs"]:
        prob.append({"level": "error", "problem": "The reference system is unknown."})
    if not t:
        prob.append({"level": "error", "problem": "The image has no position on the ground."})
    return clean({"file": r["path"].name, "sha256": sha256(r["path"]), "size": [w, h], "bands": bands, "band_count": len(r["data"]), "crs": _name(r["crs"]), "pixel_size": [abs(t[1]), abs(t[5])] if t else None, "bounds": [t[0], t[3] + t[5] * h, t[0] + t[1] * w, t[3]] if t and not t[2] and not t[4] else None, "nodata": r["nodata"], "problems": prob, "ready": not prob, "read_with": r["reader"]})


def _write_tif(p, a, r, note):
    from PIL import Image, TiffImagePlugin

    info, t = TiffImagePlugin.ImageFileDirectory_v2(), r["transform"]
    for k, typ, v in ((33550, 12, (t[1], -t[5], 0.0)), (33922, 12, (0.0, 0.0, 0.0, t[0], t[3], 0.0))):
        info.tagtype[k], info[k] = typ, v
    C = _crs(r["crs"])
    code = C.to_epsg()
    if code:
        keys = (1, 1, 0, 3, 1024, 0, 1, 2 if C.is_geographic else 1, 1025, 0, 1, 1, 2048 if C.is_geographic else 3072, 0, 1, code)
        info.tagtype[34735], info[34735] = 3, keys
    info.tagtype[42113], info[42113] = 2, "nan"
    info[270] = note
    Image.fromarray(a.astype("float32")).save(p, tiffinfo=info)


def index(path, a: int, b: int, name="NDVI", out=None, second=None) -> dict:
    """Normalised difference of two bands: (a - b) / (a + b). NDVI is near infrared and red."""
    np = need("numpy")
    r = _tif(path)
    r2 = _tif(second) if second else r
    if r2["data"].shape[1:] != r["data"].shape[1:] or r2["transform"] != r["transform"] or (r2["crs"] and r["crs"] and _crs(r2["crs"]) != _crs(r["crs"])):
        raise PhdriError("grids_differ", "The two files do not share one grid.", "Resample them to the same pixels first.")
    for i, s in ((a, r), (b, r2)):
        if not 1 <= i <= len(s["data"]):
            raise PhdriError("invalid_input", f"There is no band {i}.")
    x, y = _valid(r, a - 1), _valid(r2, b - 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (x - y) / (x + y)
    odd = int(((v < -1) | (v > 1)).sum())
    v[~np.isfinite(v) | (np.abs(v) > 1)] = np.nan
    ok = v[~np.isnan(v)]
    if not ok.size:
        raise PhdriError("no_data", "No pixel gives a valid value.")
    files = None
    if out:
        p = check_path(out, must_exist=False)
        if p.suffix.lower() not in (".tif", ".tiff") or not r["transform"] or not r["crs"] or r["transform"][2]:
            raise PhdriError("invalid_input", "The result needs a .tif name and a source with a position and reference system.")
        if p.exists() and p.samefile(r["path"]):
            raise PhdriError("would_overwrite", "The source file is never overwritten.")
        _write_tif(p, v, r, f"{name} = (band {a} - band {b}) / (band {a} + band {b})")
        rec = write_atomic(p.with_name(p.name + ".provenance.json"), json.dumps(clean({"source": r["path"].name, "source_sha256": sha256(r["path"]), "second": r2["path"].name if second else None, "crs": _name(r["crs"]), "formula": f"({a} - {b}) / ({a} + {b})", "date": now()}), indent=1))
        files = [str(p), str(rec)]
    return clean({"index": name, "bands": [a, b], "pixels": int(ok.size), "missing_share": 1 - ok.size / v.size, "mean": ok.mean(), "sd": ok.std(), "quantiles": np.percentile(ok, [5, 25, 50, 75, 95]), "outside_minus1_to_1": odd, "files": files,
                  "note": "Check which band numbers are near infrared and red for this sensor. Use surface reflectance with its scale factor and offset applied, and mask clouds first. An index is a proxy: it needs field data before it stands for biomass, health or yield."})


def zones(path, polygons, band=1, field=None) -> dict:
    """Statistics of a raster within polygons. A pixel counts when its centre lies inside."""
    np, sh = need("numpy"), need("shapely")
    r = _tif(path)
    if not r["crs"] or not r["transform"]:
        raise PhdriError("crs_missing", "The raster has no reference system or position.")
    g = project(load(polygons), r["crs"])
    a, t = _valid(r, band - 1), r["transform"]
    if t[2] or t[4]:
        raise PhdriError("unsupported", "Rotated rasters are not supported.")
    h, w = a.shape
    rows = []
    for i, f in enumerate(g["features"], 1):
        if not f["geometry"]:
            continue
        s = _shape(f["geometry"])
        x0, y0, x1, y1 = s.bounds
        c0, c1 = max(0, math.floor((x0 - t[0]) / t[1])), min(w, math.ceil((x1 - t[0]) / t[1]))
        r0, r1 = max(0, math.floor((y1 - t[3]) / t[5])), min(h, math.ceil((y0 - t[3]) / t[5]))
        v = np.array([])
        inside = 0
        if c0 < c1 and r0 < r1:
            X, Y = np.meshgrid(t[0] + (np.arange(c0, c1) + .5) * t[1], t[3] + (np.arange(r0, r1) + .5) * t[5])
            k = sh.contains_xy(s, X, Y)
            v, inside = a[r0:r1, c0:c1][k], int(k.sum())
            v = v[~np.isnan(v)]
        rows.append({"zone": f["properties"].get(field) if field else i, "pixels": inside, "valid": int(v.size), **({"mean": v.mean(), "sd": v.std(), "min": v.min(), "max": v.max(), "median": np.median(v)} if v.size else {})})
    few = [r_["zone"] for r_ in rows if r_["valid"] < 10]
    return clean({"raster": r["path"].name, "band": band, "zones": rows, "zones_with_under_10_pixels": few, "note": "Pixels on the border count when their centre is inside. Zones with few pixels are unreliable."})


def accuracy(path, mapped="mapped", reference="reference", areas=None) -> dict:
    """Accuracy of a classified map from a probability sample of reference points, weighted by mapped area (Olofsson et al., 2014)."""
    np = need("numpy")
    from .datasets import load_data

    df = load_data(path)
    for c in (mapped, reference):
        if c not in df.columns:
            raise PhdriError("missing_column", f"There is no column '{c}'.")
    d = df[[mapped, reference]].dropna().astype(str)
    cl = sorted(set(d[mapped]) | set(d[reference]))
    M = np.array([[((d[mapped] == i) & (d[reference] == j)).sum() for j in cl] for i in cl], float)
    n = M.sum(1)
    if len(cl) < 2 or M.sum() < 30:
        raise PhdriError("too_few_cases", "At least 30 reference points and two classes are needed.")
    res = {"points": int(M.sum()), "classes": cl, "matrix_rows_mapped": M, "accuracy_in_sample": np.trace(M) / M.sum()}
    if areas:
        from .common import read_json

        A = read_json(areas) if isinstance(areas, (str, Path)) else areas
        if set(map(str, A)) != set(cl) or any(float(v) <= 0 for v in A.values()):
            raise PhdriError("invalid_input", "Give one mapped area above zero for each class: " + ", ".join(cl))
        if (n < 2).any():
            raise PhdriError("too_few_cases", "Every mapped class needs at least two reference points.")
        a = np.array([float(A[c]) for c in cl])
        W = a / a.sum()
        P = W[:, None] * M / n[:, None]
        U, pj, tot = np.diag(M) / n, P.sum(0), a.sum()
        se_o = math.sqrt((W ** 2 * U * (1 - U) / (n - 1)).sum())
        se_a = np.sqrt((W[:, None] ** 2 * (M / n[:, None]) * (1 - M / n[:, None]) / (n[:, None] - 1)).sum(0))
        prod = np.divide(np.diag(P), pj, out=np.full(len(cl), np.nan), where=pj > 0)
        O = float(np.trace(P))
        res |= {"overall_accuracy": O, "overall_ci95": [O - 1.96 * se_o, O + 1.96 * se_o], "by_class": [{"class": c, "users_accuracy": U[i], "users_ci95": 1.96 * math.sqrt(U[i] * (1 - U[i]) / (n[i] - 1)), "producers_accuracy": prod[i], "mapped_area": a[i], "estimated_area": pj[i] * tot, "area_ci95": 1.96 * se_a[i] * tot, "points": int(n[i])} for i, c in enumerate(cl)]}
    else:
        res |= {"by_class": [{"class": c, "users_accuracy": M[i, i] / n[i] if n[i] else None, "producers_accuracy": M[i, i] / M[:, i].sum() if M[:, i].sum() else None, "points": int(n[i])} for i, c in enumerate(cl)], "warning": "Without the mapped area of each class, these figures are right only if the points were drawn as a simple random sample. Give the areas for a stratified sample."}
    return clean({**res, "note": "Reference points must be a probability sample and must not have been used for training. Report the matrix, user's and producer's accuracy and intervals. Kappa is not given, because current guidance advises against it."})


def surface(path, value, power=2.0, k=12, cell=None, out=None, **kw) -> dict:
    """Interpolate by inverse distance, with leave-one-out errors against simply using the mean."""
    np = need("numpy")
    from scipy.spatial import cKDTree

    d, used = _metric(load(path, **kw))
    rows = []
    for f, q in zip(d["features"], _points(d)):
        try:
            v = float(f["properties"].get(value))
        except (TypeError, ValueError):
            continue
        if q and math.isfinite(v):
            rows.append([*q, v])
    if len(rows) < 20:
        raise PhdriError("too_few_cases", f"Only {len(rows)} points have a number in '{value}'. At least 20 are needed.")
    a = np.array(rows)
    P, z = a[:, :2], a[:, 2]
    k = min(k, len(z) - 1)
    t = cKDTree(P)

    def est(Q, skip=False):
        D, J = t.query(Q, k + skip)
        D, J = D.reshape(len(Q), -1), J.reshape(len(Q), -1)
        if skip:
            own = J == np.arange(len(Q))[:, None]
            own[~own.any(1), -1] = True
            D, J = D[~own].reshape(len(Q), -1), J[~own].reshape(len(Q), -1)
        w = 1 / np.maximum(D, 1e-9) ** power
        return (w * z[J]).sum(1) / w.sum(1)

    e = est(P, True) - z
    n = len(z)
    base = (z.sum() - z) / (n - 1) - z
    rm = lambda v: float(math.sqrt((v ** 2).mean()))
    files = None
    if out:
        p = check_path(out, must_exist=False)
        if p.suffix.lower() not in (".tif", ".tiff"):
            raise PhdriError("bad_format", "The surface is saved as .tif.")
        x0, y0, x1, y1 = P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()
        cell = cell or max(x1 - x0, y1 - y0) / 200
        nx_, ny = math.ceil((x1 - x0) / cell) or 1, math.ceil((y1 - y0) / cell) or 1
        if nx_ * ny > 4_000_000:
            raise PhdriError("too_large", "The surface would have more than 4 million cells.", "Use a larger --cell.")
        X, Y = np.meshgrid(x0 + (np.arange(nx_) + .5) * cell, y1 - (np.arange(ny) + .5) * cell)
        _write_tif(p, est(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape), {"transform": (x0, cell, 0.0, y1, 0.0, -cell), "crs": d["crs"]}, f"Inverse distance surface of {value}")
        files = [str(p)]
    return clean({"field": value, "points": n, "measured_in": used, "power": power, "neighbours": k, "loo_rmse": rm(e), "loo_mae": float(np.abs(e).mean()), "loo_bias": float(e.mean()), "rmse_of_the_mean": rm(base), "better_than_mean": rm(e) < rm(base), "files": files,
                  "note": "These are estimates between points, not measurements. Errors are for places like the sampled ones; they are larger far from any point. Kriging also gives an uncertainty map, when a variogram model fits."})


def draw(path, out, value=None, title=None, classes=5, area=None, **kw) -> dict:
    """A map with a scale bar, a legend and a note of the reference system."""
    np = need("numpy")
    need("matplotlib").use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PatchCollection
    from matplotlib.patches import Patch, PathPatch
    from matplotlib.path import Path as MP

    d = load(path, **kw)
    p = check_path(out, must_exist=False)
    if p.suffix.lower() not in (".png", ".pdf", ".svg"):
        raise PhdriError("bad_format", "Save the map as .png, .pdf or .svg.")
    try:
        d, used = _metric(d)
        m = True
    except PhdriError as exc:
        if exc.code != "choose_projection":
            raise
        used, m = _name(d["crs"])["name"] + ", not projected", False
    fig, ax = plt.subplots(figsize=(6.3, 5.6), layout="constrained")
    ramp = ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
    vals, cut = [], None
    for f in d["features"]:
        try:
            vals.append(float(f["properties"].get(value)) if value else float("nan"))
        except (TypeError, ValueError):
            vals.append(float("nan"))
    v = np.array(vals)
    if value:
        ok = v[np.isfinite(v)]
        if not ok.size:
            raise PhdriError("missing_column", f"No feature has a number in '{value}'.")
        cut = np.unique(np.quantile(ok, np.linspace(0, 1, min(classes, 5) + 1)))
    ncl = max(1, len(cut) - 1) if value else 1
    pick = [ramp[round(i * 4 / max(1, ncl - 1))] if ncl > 1 else ramp[2] for i in range(ncl)]
    col = lambda x: "#3987e5" if not value else "#d6d5cf" if x != x else pick[min(ncl - 1, max(0, int(np.searchsorted(cut, x, side="right")) - 1))]

    def polys(g):
        return [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else [q for h in g["geometries"] for q in polys(h)] if g["type"] == "GeometryCollection" else []

    def patch(q):
        vs, cs = [], []
        for r in q:
            vs += [c[:2] for c in r]
            cs += [MP.MOVETO] + [MP.LINETO] * (len(r) - 2) + [MP.CLOSEPOLY]
        return PathPatch(MP(vs, cs))

    if area:
        for f in project(load(area), d["crs"])["features"]:
            ax.add_collection(PatchCollection([patch(q) for q in polys(f["geometry"])], facecolor="#f0efec", edgecolor="#898781", linewidth=.6))
    for f, x in zip(d["features"], v):
        g = f["geometry"]
        if not g:
            continue
        ps = polys(g)
        if ps:
            ax.add_collection(PatchCollection([patch(q) for q in ps], facecolor=col(x), edgecolor="white", linewidth=.5))
        elif "Line" in g["type"]:
            for ln in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
                ax.plot([c[0] for c in ln], [c[1] for c in ln], color=col(x), lw=1.4)
        else:
            c = list(_coords(g))
            ax.scatter([q[0] for q in c], [q[1] for q in c], s=26, color=col(x), edgecolor="white", linewidth=.6, zorder=3)
    ax.autoscale_view()
    ax.margins(.05)
    ax.set_aspect("equal" if m else 1 / max(.2, math.cos(math.radians(sum(ax.get_ylim()) / 2))))
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if m:
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        want = (x1 - x0) / 4
        e = 10 ** math.floor(math.log10(want))
        L = max(k * e for k in (1, 2, 5) if k * e <= want)
        yb = y0 - (y1 - y0) * .04
        ax.plot([x0, x0 + L], [yb, yb], color="#0b0b0b", lw=2, clip_on=False)
        ax.annotate(f"{L / 1000:g} km" if L >= 1000 else f"{L:g} m", (x0 + L / 2, yb), xytext=(0, -11), textcoords="offset points", ha="center", fontsize=8)
        ax.annotate("N\n↑", (.99, .99), xycoords="axes fraction", ha="right", va="top", fontsize=9)
    if value:
        fm = lambda x: f"{x:,.3g}" if abs(x) < 1000 else f"{x:,.0f}"
        keys = [Patch(color=pick[i], label=f"{fm(cut[i])} to {fm(cut[i + 1])}" if len(cut) > 1 else fm(cut[0])) for i in range(ncl)] + ([Patch(color="#d6d5cf", label="no data")] if np.isnan(v).any() else [])
        ax.legend(handles=keys, title=value, loc="center left", bbox_to_anchor=(1, .5), frameon=False, fontsize=8, title_fontsize=9)
    ax.set_title(title or d["path"].stem, loc="left", fontsize=11)
    fig.supxlabel(f"Source: {d['path'].name}. Projection: {used}." + (f" Classes: {ncl} groups of equal count." if value and ncl > 1 else ""), fontsize=7, color="#52514e", x=.01, ha="left")
    fig.savefig(p, dpi=300)
    plt.close(fig)
    return {"file": str(p), "projection": used, "classes": clean(cut) if value else None, "note": "Map rates or densities as coloured areas; show plain counts as symbols, because large areas attract the eye. Add the date and source of the boundaries. Disputed borders need a note."}
