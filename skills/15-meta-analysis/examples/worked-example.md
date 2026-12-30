# Worked example: BCG vaccine trials

Real data: 13 trials of the BCG vaccine against tuberculosis, collected by Colditz and others (1994) and used as a teaching example in R's metafor package. The file is `tests/data/bcg.csv` in the repository. The conversation around it is ILLUSTRATIVE.

**Asked:** "Pool these trials and tell me if the vaccine works."

**Step 1.** Same vaccine, same disease, treated against untreated. The trials differ in latitude, in how people were allocated and in follow-up. Pooling is reasonable, but one average may hide a lot. Latitude was named in advance as a possible reason.

**Step 3.**

```
phd.py meta run bcg.csv --measure RR --subgroup allocation --moderator latitude --out bcg.json
```

| Result | Value |
|---|---|
| Pooled risk ratio (random effects, REML, Hartung-Knapp) | 0.49, 95% interval 0.33 to 0.73 |
| Prediction interval | 0.13 to 1.79 |
| tau (log scale) | 0.56 |
| I-squared | 92% |
| Slope for latitude | -0.029 per degree (log risk ratio), 95% interval -0.047 to -0.011 |
| Test between allocation methods | p = .41 |

The same analysis in metafor gives the same pooled estimate, interval, tau-squared and slope.

**What was written:** "Across 13 trials, vaccinated people had about half the risk of tuberculosis (risk ratio 0.49, 95% interval 0.33 to 0.73). The trials differed greatly. A new trial could find anything from a large benefit to no benefit (prediction interval 0.13 to 1.79). Protection was greater in trials further from the equator. This is a comparison between trials, so other differences between them could explain it."

**What was not written:** "The vaccine halves the risk everywhere", or "latitude causes the difference".
