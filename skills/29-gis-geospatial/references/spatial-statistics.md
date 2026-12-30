# Spatial statistics

## Near things are alike

Ordinary tests treat observations as independent. Neighbours usually are not, so there is less information than the number of rows suggests. Test with Moran's I, also on the residuals of a model. If they are clustered, use a spatial lag or error model, a mixed model with a spatial term, or geographically weighted regression to explore (`spatialreg` in R, `spreg` in Python).

## Choices that change the result

| Choice | Effect | What to do |
|---|---|---|
| Neighbours: shared border, k nearest, distance | Changes I and the clusters | Give a reason, try a second rule |
| Size and shape of units | Correlations change when units are merged | Try two levels, and say so (modifiable areal unit problem) |
| Many local tests | Some clusters appear by chance | Use the false-discovery values, as `moran` does |
| Small populations | Extreme rates by chance | Smooth rates or merge areas, show the counts |
| Study area | The convex outline makes points look regular | Give the true area where points could be |

## Clusters

Local Moran separates high among high, low among low, and outliers. Getis-Ord shows concentrations of high or low values. Neither gives a cause. Cases follow population: compare with controls or use rates.

## Interpolation

Inverse distance is simple and needs no model. Kriging needs a variogram that fits and gives an uncertainty. Compare both by leaving points out. Neither is reliable far from the points.

## Testing a spatial model

Random folds put neighbours on both sides, so the model is tested on places it nearly knows. Use blocks larger than the distance over which values resemble each other. If the model will be used only within the sampled region between dense points, say so and explain the choice.

## Accuracy of a classified map

Draw reference points at random within each mapped class. Weight by mapped area. Give user's accuracy (how often the label is right), producer's accuracy (how much of the class was found), and the area of each class with an interval. Area counted from pixels alone is biased by the errors.
