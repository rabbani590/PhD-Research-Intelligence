# Should these studies be combined?

## Questions to answer first

| Question | Pool | Do not pool |
|---|---|---|
| Do they ask the same question? | Same comparison and same direction of interest | Different comparisons that share a keyword |
| Is the outcome the same thing? | Same construct, possibly on different scales (use `SMD`) | Different constructs, such as burnout and job satisfaction |
| Are the designs comparable? | Similar risk of confounding | Trials mixed with uncontrolled studies as if they were equal |
| Is each result independent? | One effect per group of people | The same cohort reported in three papers |
| Is the timing similar? | Follow-up in the same range | One day and one year in the same average |

Two studies can be pooled mathematically, but the variance between them cannot be estimated well. With fewer than five, the result depends heavily on the method.

## Choosing the measure

- `MD` when every study uses the same scale: the result is in real units.
- `SMD` for different scales of the same construct. It depends on the spread of each sample, so a narrow sample makes the same change look larger.
- `RR` and `OR` differ when events are common. Do not read an odds ratio as a risk ratio.
- `COR` for associations. Partial and simple correlations do not belong in one pool.
- `PLO` for prevalence. Expect very high I-squared; it says little here. Use the prediction interval.

## Choosing the model

A fixed-effect model asks what the effect is in these studies, if they share one. A random-effects model asks for the mean of a distribution of effects. Decide from the question, not from a test of heterogeneity. Hartung-Knapp intervals are usually wider and more honest with few studies; with two or three studies they can be extremely wide, which reflects how little is known.

## When pooling is not sound: structured synthesis

Follow the SWiM reporting items (synthesis without meta-analysis):

1. Group the studies by something that matters for the question, and say why.
2. Turn results into one comparable measure where possible, even if you do not average it.
3. Name the synthesis method: a range and median of effects, a direction-of-effect table, or combining p-values. Counting significant results is not a method.
4. Present studies by group in a table or an ordered forest plot without a diamond.
5. Say how certain the evidence is, and what limits it.

Qualitative studies are synthesised by theme, not pooled; see `02-literature-review`.
