"""phd.py geo: spatial data."""


def register(group, cmd, A):
    def m():
        from phdri import geo

        return geo

    kw = lambda a: {"x": a.x, "y": a.y, "layer": a.layer, "crs": a.crs}
    f = [A("file"), A("--crs", metavar="EPSG", help="what the coordinates are, when the file does not say"), A("--x"), A("--y"), A("--layer")]
    out, seed = A("--out"), A("--seed", type=int, default=0)
    g = group("geo", "Maps and spatial analysis")
    cmd(g, "check", "Contents, reference system and problems of a spatial file", lambda a: m().info(a.file, bounds=a.bounds, **kw(a)), *f, A("--bounds", metavar="XMIN,YMIN,XMAX,YMAX"))
    cmd(g, "convert", "Reproject or convert to .geojson or .csv", lambda a: m().convert(a.file, a.out, a.to, **kw(a)), *f, A("--to", metavar="EPSG"), A("--out", required=True))
    cmd(g, "mask", "Move points at random to protect places", lambda a: m().mask(a.file, a.out, a.least, a.most, a.seed, **kw(a)), *f, A("--out", required=True), A("--least", type=float, default=100), A("--most", type=float, default=1000), A("--seed", type=int))
    cmd(g, "measure", "Area and length on the ellipsoid", lambda a: m().measure(a.file, a.out, **kw(a)), *f, out)
    cmd(g, "join", "Count points in polygons", lambda a: m().join(a.file, a.polygons, a.out, a.value, a.field, **kw(a)), *f, A("--polygons", required=True), A("--value"), A("--field", help="name field of the polygons"), out)
    cmd(g, "moran", "Spatial autocorrelation and hot spots", lambda a: m().autocorrelation(a.file, a.value, a.k, a.within, a.contiguity, a.perms, a.seed, a.out, **kw(a)), *f, A("--value", required=True), A("--k", type=int, default=8), A("--within", type=float, metavar="METRES"), A("--contiguity", action="store_true"), A("--perms", type=int, default=999), seed, out)
    cmd(g, "pattern", "Are points clustered?", lambda a: m().pattern(a.file, a.area, a.perms, a.seed, **kw(a)), *f, A("--area", help="polygon file of the study area"), A("--perms", type=int, default=199), seed)
    cmd(g, "blocks", "Spatial folds for testing a model", lambda a: m().blocks(a.file, a.size, a.folds, a.seed, a.out, **kw(a)), *f, A("--size", type=float, required=True, metavar="METRES"), A("--folds", type=int, default=5), seed, out)
    cmd(g, "surface", "Interpolate between points, with errors", lambda a: m().surface(a.file, a.value, a.power, a.k, a.cell, a.out, **kw(a)), *f, A("--value", required=True), A("--power", type=float, default=2.0), A("--k", type=int, default=12), A("--cell", type=float), out)
    cmd(g, "index", "Normalised difference of two bands, such as NDVI", lambda a: m().index(a.raster, a.a, a.b, a.name, a.out, a.second), A("raster"), A("--a", type=int, required=True, help="first band (near infrared for NDVI)"), A("--b", type=int, required=True, help="second band (red for NDVI)"), A("--second", help="file of the second band"), A("--name", default="NDVI"), out)
    cmd(g, "zones", "Raster statistics within polygons", lambda a: m().zones(a.raster, a.polygons, a.band, a.field), A("raster"), A("--polygons", required=True), A("--band", type=int, default=1), A("--field"))
    cmd(g, "accuracy", "Accuracy of a classified map", lambda a: m().accuracy(a.file, a.mapped, a.reference, a.areas), A("file"), A("--mapped", default="mapped"), A("--reference", default="reference"), A("--areas", metavar="FILE", help="JSON: mapped area of each class"))
    cmd(g, "map", "Draw a map", lambda a: m().draw(a.file, a.out, a.value, a.title, a.classes, a.area, **kw(a)), *f, A("--value"), A("--title"), A("--classes", type=int, default=5), A("--area"), A("--out", required=True))
