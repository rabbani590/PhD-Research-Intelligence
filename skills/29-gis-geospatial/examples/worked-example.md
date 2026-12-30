# Worked example (ILLUSTRATIVE)

The region, wells and values are invented to show the method.

**Request:** "Here are 180 wells with arsenic values and a district shapefile. Show where the problem is and publish the map."

**Check:** the wells had columns `east` and `north` with no reference system. The numbers would have fitted two UTM zones. The researcher asked the survey office, which named EPSG:32645. Three wells were at 0,0 and were returned to the field team. The district layer used an older national datum.

**One system:** the districts were transformed. Without this, 11 wells near a border would have fallen in the wrong district.

**Privacy:** the wells belong to households. The ethics plan allowed district results and no points. The exact file stayed in the encrypted folder.

**Join:** 177 wells in 24 districts. Three districts had no well, and the map shows them as "no data" and not as safe.

**Pattern:** Moran's I on the wells was 0.36 with six neighbours and 0.33 with ten. Six wells formed a high cluster near the river after false-discovery control.

**Surface:** leave-one-out error was 14 µg/L, against 22 when the mean is used for every place. The surface was used to plan sampling and not to tell families that their water is safe.

**Text:**

> High values were concentrated near the river (Moran's I 0.36, p = 0.001, six nearest neighbours; similar with ten). The study did not test why. Three districts were not sampled. Interpolated values are estimates and do not replace a test of each well.
