# The same steps in other programs

These are steps for the researcher. The plugin does not run these programs. Menu names can differ by version.

| Step | QGIS | ArcGIS Pro | PostGIS or GDAL |
|---|---|---|---|
| See the reference system | Layer properties, Information | Layer properties, Source | `SELECT ST_SRID(geom) FROM t LIMIT 1;` / `ogrinfo -so file.shp layer` |
| State it | Layer CRS, Set | Define Projection | `ST_SetSRID(geom, 32643)` / `ogr2ogr -a_srs` |
| Transform | Reproject layer | Project | `ST_Transform(geom, 32643)` / `ogr2ogr -t_srs` |
| Find invalid polygons | Check validity | Check Geometry | `ST_IsValidReason(geom)` |
| Points in polygons | Count points in polygon | Summarize Within | `ST_Contains` with `GROUP BY` |
| Raster in zones | Zonal statistics | Zonal Statistics as Table | `ST_SummaryStats(ST_Clip(rast, geom))` |
| Band ratio | Raster calculator | Raster Calculator | `gdal_calc.py` |

Python: GeoPandas for vectors, Rasterio for images, PySAL for statistics. R: `sf`, `terra`, `spdep`.

## Care

- Repairing a polygon can change its shape. Compare areas before and after.
- The projection of the project window in QGIS does not change the data.
- Shapefiles cut field names to 10 characters, hold no true missing value for numbers, and consist of several files that have to stay together. Prefer GeoPackage.
- Save the model, script or history as part of the record.
