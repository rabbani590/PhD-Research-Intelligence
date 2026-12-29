# Choosing and refining a figure

## Table, text or figure

- One or two numbers: put them in the sentence.
- Exact values that readers will look up: table.
- Pattern, shape, trend or comparison: figure.
- Do not show the same data in both a table and a figure.

## Show the data

A bar with an error bar can come from very different samples. With roughly fewer than 20 cases in a group, show every point. With paired data, join each pair with a line or plot the differences, because separate group summaries hide the pairing.

## Error bars

| Bar | Answers | Caution |
|---|---|---|
| SD | How spread out are the cases? | Does not shrink as n grows |
| SE | How precise is the mean? | About half the width of a 95% CI, so easily misread |
| 95% CI | Which values of the mean fit the data? | Overlapping intervals can still differ significantly |

Technical replicates are not independent cases. n is the number of independent units.

## Colour

- Unordered groups: distinct hues, at most about six. Beyond that, use small multiples or direct labels.
- Ordered amounts: one hue from light to dark.
- Values around a meaningful midpoint (correlation, change): two hues with a neutral centre, and equal limits on each side.
- About 1 in 12 men has a colour-vision deficiency. Do not depend on red against green. Add marker shapes, line styles or labels.

## Scales

- Bars encode length, so they start at zero. Points and lines may start elsewhere if the axis is labelled clearly.
- Use a log scale for multiplicative change and name the base. Zeros cannot be shown on it.
- Give panels that will be compared the same scale.
- Avoid two y-axes: the apparent relation depends on arbitrary scaling. Use two panels.

## By research tradition

- **Qualitative:** thematic maps, coding trees and timelines. Do not turn small interview samples into percentages.
- **Humanities:** maps, stemmata, timelines, annotated images. Credit the holding institution and check image rights.
- **Machine learning:** learning curves with variation across seeds, calibration plots, ablations with intervals.
- **Clinical:** CONSORT flow, forest and Kaplan-Meier plots with numbers at risk. The tool does not draw Kaplan-Meier plots; use `lifelines` in Python or `survminer` in R.
- **Physical sciences:** residuals under a fit, measurement uncertainty on both axes where relevant.

## Common journal requirements (check the actual guide)

Single column 80-90 mm, full width 170-190 mm; 300 dpi for photographs and higher for line art; vector files preferred for plots; fonts embedded; panel letters in a consistent place.
