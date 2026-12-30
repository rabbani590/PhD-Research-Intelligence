# Reading and explaining the output

| Field | Meaning | Common mistake |
|---|---|---|
| `pooled.estimate` | Weighted mean effect, on the scale in `scale` | Reporting a log odds ratio as an odds ratio. Use `back_transformed` |
| `pooled.ci` | Uncertainty about the mean | Reading it as the range of effects across settings |
| `prediction_interval` | Where the true effect of a new, similar study may lie | Leaving it out because it is wide |
| `tau` | Standard deviation of true effects, on the scale of the effect | Ignoring it because I-squared is familiar |
| `i2` | Share of the observed variation that is not chance | Calling 40% "low" without looking at tau. Large studies push it up |
| `q_p` | Test for any heterogeneity | Treating a high p as proof that the studies agree. The test is weak with few studies |
| `leave_one_out`, `decides_alone` | Whether one study carries the result | Removing that study because it is inconvenient |
| `egger`, `trim_and_fill` | Whether small studies show different effects | Equating asymmetry with publication bias |
| `subgroups.test_between_groups` | Whether the groups differ | Comparing one significant and one non-significant group |
| `meta_regression.r2_pct` | Share of tau-squared explained | Reading study averages as if they described people (ecological bias) |

## Small-study effects

Reasons for an uneven funnel: small studies with null results were not published; small studies had weaker methods; small studies treated sicker people; the measure creates a link between effect and precision (odds ratios, standardised differences); chance. Look for registered but unpublished studies before relying on a statistical test.

## Wording

| Do not write | Write |
|---|---|
| The meta-analysis proves that X works | Across k studies (N people) the mean effect was … (95% interval …), with effects in new settings expected between … and … |
| There was no publication bias | The funnel plot and Egger's test gave no clear sign of small-study effects; with k studies the test has little power |
| Heterogeneity was handled by using random effects | True effects differed between studies (tau = …). We examined … as reasons |
| The effect was significant in women but not in men | The effect did not clearly differ between women and men (test between groups p = …) |
