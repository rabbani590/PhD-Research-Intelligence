# 29 GIS and geospatial analysis

Check, analyse, protect and map spatial data.

| | |
|---|---|
| You give | GeoJSON, KML, Shapefile, GeoPackage, GeoTIFF or a table with coordinates. |
| You get | A check of the file and its reference system, reprojection, areas and lengths on the ellipsoid, joins, Moran's I with hot spots, clustering, spatial folds, interpolation with errors, NDVI, zonal statistics, map accuracy with area estimates, and maps. |
| Built-in checks | Distances are never measured in degrees, and measuring needs a known reference system. `geo mask` moves points at random, and each new file has a provenance record. |
| Limits | Up to 5,000 features for spatial weights. Networks, 3D and heavy raster work belong in QGIS, GRASS or PySAL. Masking lowers a risk and does not remove it. |

## Commands

| Command | Does |
|---|---|
| `phd.py geo check` | Contents, reference system and problems of a spatial file |
| `phd.py geo convert` | Reproject or convert to .geojson or .csv |
| `phd.py geo mask` | Move points at random to protect places |
| `phd.py geo measure` | Area and length on the ellipsoid |
| `phd.py geo join` | Count points in polygons |
| `phd.py geo moran` | Spatial autocorrelation and hot spots |
| `phd.py geo pattern` | Are points clustered? |
| `phd.py geo blocks` | Spatial folds for testing a model |
| `phd.py geo surface` | Interpolate between points, with errors |
| `phd.py geo index` | Normalised difference of two bands, such as NDVI |
| `phd.py geo zones` | Raster statistics within polygons |
| `phd.py geo accuracy` | Accuracy of a classified map |
| `phd.py geo map` | Draw a map |

Options: `python scripts/phd.py geo COMMAND --help`. Server tool: `analyse_geospatial_dataset`.

## Files

- [Instructions](../../skills/29-gis-geospatial/SKILL.md)
- [Gis programs](../../skills/29-gis-geospatial/references/gis-programs.md)
- [Reference systems](../../skills/29-gis-geospatial/references/reference-systems.md)
- [Spatial statistics](../../skills/29-gis-geospatial/references/spatial-statistics.md)
- Template: [layer-record.md](../../skills/29-gis-geospatial/templates/layer-record.md)
- [Worked example](../../skills/29-gis-geospatial/examples/worked-example.md)

## Tests

[geospatial.yaml](../../tests/benchmarks/geospatial.yaml), [test_biblio_geo_ai.py](../../tests/test_biblio_geo_ai.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
