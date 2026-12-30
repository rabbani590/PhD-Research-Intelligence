---
name: 29-gis-geospatial
description: "Maps, coordinates, GIS files, satellite images: projections, joins, clusters, NDVI, accuracy. Use when location matters in the data. Data without places: 05."
---

# GIS and geospatial analysis

Help the researcher handle data that have a place, so that positions, distances and areas are right and the origin of every layer stays known.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name usual data, reference systems and sensitive places. `phd.py discipline setting <id> --skill 29` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.
4. Reprojection and geometry checks need the Python packages `pyproj` and `shapely`; multi-band images need `rasterio`. If one is missing, the command says so.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which files, and in which reference system?
2. What is the question, and the unit: point, person, district, pixel?
3. Could the places identify people, protected species or heritage sites?

Also useful, but not worth a fourth question (look it up, or assume it and say so): source, date, licence, study area and scale.

## Workflow

### 1. Check before anything else

```
phd.py geo check sites.shp
phd.py geo check wells.csv --x east --y north --crs EPSG:32643
```

It reports the reference system, bounds, geometry kinds, invalid polygons, points at 0,0, repeated points and coordinates out of range. If the reference system is unknown, stop and find it in the source. `--crs` states what the coordinates are; it does not move them. Never guess it because a layer "looks right".

### 2. Bring layers to one system

```
phd.py geo convert sites.shp --out sites.geojson
phd.py geo convert sites.shp --to EPSG:32643 --out sites_utm.csv
```

The source is never overwritten. Each result has a `.provenance.json` with source, fingerprint, reference systems, transformation and stated accuracy. Use an equal-area system for areas and densities, and a local projected system for distances. See `references/reference-systems.md`.

### 3. Protect places

If points are homes, patients, participants, nests or graves, do not show them as they are. Aggregate, or move them at random:

```
phd.py geo mask homes.csv --out masked.csv --least 200 --most 2000
```

Agree the distances with the ethics plan (`21-research-ethics-compliance`). Work on the exact data in a protected place, and publish only the protected version.

### 4. Combine and measure

`phd.py geo join points.csv --polygons districts.gpkg --value income --out districts.geojson` counts points and averages a value. `phd.py geo measure districts.gpkg` gives areas and lengths on the ellipsoid. Compare the number of points outside all areas with what you expect.

### 5. Test patterns

```
phd.py geo moran districts.gpkg --value rate --contiguity --out clusters.geojson
phd.py geo pattern cases.csv --area study-area.geojson
```

`moran` gives global Moran's I, local clusters with false-discovery control, and Getis-Ord scores. `pattern` tests whether points are clustered within the study area. Repeat with a second neighbour rule. Clusters show where, and not why. For regression, test the residuals: if they are clustered, ordinary intervals are too narrow. See `references/spatial-statistics.md`.

### 6. Images

```
phd.py geo check scene.tif
phd.py geo index scene.tif --a 8 --b 4 --name NDVI --out ndvi.tif
phd.py geo zones ndvi.tif --polygons fields.gpkg --field plot
phd.py geo accuracy reference.csv --areas mapped-areas.json
```

Confirm band numbers for the sensor, use surface reflectance with its scale, and mask clouds first. Report map accuracy from a probability sample, with area-weighted estimates and intervals.

### 7. Interpolate and predict

`phd.py geo surface wells.csv --value arsenic --out arsenic.tif` interpolates by inverse distance and shows leave-one-out errors beside the error of using the mean. For machine learning, `phd.py geo blocks plots.csv --size 5000 --out folds.csv` makes spatial folds, which `30-ai-model-evaluation` can use as groups.

### 8. Map

`phd.py geo map districts.gpkg --value rate --out map.png`. Use colour areas for rates and symbols for counts. State source, date, projection and class method.

## If something is missing

- **Python:** Follow the same order in QGIS with the steps in `references/gis-programs.md`. Write each step in `templates/layer-record.md`.
- **Internet:** Files are handled offline. Background maps and downloads are not available.
- **Files:** Without files, give the steps and the data needed. Never invent coordinates.

## Outputs

**Main result:** One checked layer, map or statistic with its reference system and source. Give this first. The rest supports it.

Checked and converted layers with origin files, layer record, spatial statistics, accuracy table, maps, limits.

## Works with

`05-statistical-analysis` for models, `08-research-visualization` for figures, `22-research-data-management` for storage and sensitive places.

## Quality checks

- [ ] Every layer has a known reference system with a source
- [ ] Distances and areas were not measured in degrees
- [ ] Points outside the study area and at 0,0 were explained
- [ ] The neighbour rule and size of units are stated, and a second one was tried
- [ ] Reference points were not used for training
- [ ] Published maps reveal no sensitive place

## Boundaries

- Never invent coordinates, measurements or ground truth, and never call an interpolated value a measurement.
- Areas and districts do not describe the people in them. Do not draw conclusions on persons from areas.
- Disputed borders and names follow the rules of the publisher or funder, and the map says which source was used.
- Do not help to locate private persons or protected species for others.
- MATLAB, ArcGIS, QGIS and PostGIS are not run by this plugin. Say so when giving steps for them.
