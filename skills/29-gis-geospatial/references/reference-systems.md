# Coordinate reference systems

A pair of numbers has a place only together with its reference system.

| Kind | Example | Use for | Do not use for |
|---|---|---|---|
| Geographic, degrees | EPSG:4326 (WGS 84) | exchange, GPS, GeoJSON | distance, area, buffers |
| UTM zone, metres | EPSG:32643 (zone 43 north) | local distance and area | areas wider than about one zone |
| National grid | EPSG:27700 (Great Britain) | national work | other countries |
| Equal area | EPSG:6933 (world), EPSG:3035 (Europe) | densities, shares of land | directions |
| Web Mercator | EPSG:3857 | tiles on the web | any measurement: areas grow strongly away from the equator |

## Two different actions

- **State** a system: the numbers stay, and a missing label is added (`--crs`).
- **Transform** to a system: the numbers change and the place stays (`--to`).

Using the first instead of the second is the most common error. The layer then appears far away or a few hundred metres off.

## Signs of trouble

| Sign | Likely cause |
|---|---|
| Points in the sea near West Africa | Coordinates are 0,0 |
| Longitude and latitude look exchanged | Column order; GeoJSON has longitude first |
| Shift of 50 to 500 m | Wrong datum, such as an older national one read as WGS 84 |
| Everything shifted by one zone | Wrong UTM zone |
| Tiny shapes near one corner | Metres read as degrees or the reverse |

## Height and time

Height needs its own reference (ellipsoid or sea level). For work at centimetre level, plates move: record the epoch.

Write in the methods: source system, target system with EPSG code, transformation and its stated accuracy.
