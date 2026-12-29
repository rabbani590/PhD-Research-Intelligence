# Worked example (ILLUSTRATIVE)

**User:** "Here is my data. Two teaching methods, one score. I need it to be significant."

**1. Set expectations.** "I will run the planned comparison and report whatever it shows."

**2. Profile.** 62 rows; `score` holds two values of 999, probably a missing code; `method` contains both `Online` and `online `. The user confirms both.

**3. Clean.** `recode_missing` 999, `trim_text` and `map_values` on `method`. Log kept; the original file is unchanged.

**4. Plan.** Independent students, numeric score, two groups: Welch t-test, one primary test, Mann-Whitney as sensitivity analysis. The user confirms.

**5. Run**

```
phd.py stats run --data clean.csv --test t_independent --params '{"outcome":"score","group":"method"}'
```

**6. Report pattern** (values are filled from the output, and none are shown here because no real dataset is attached):

> Mean scores were [M] in the online group and [M] in the classroom group, difference [ ] points, 95% CI [ , ], Welch's t([df]) = [ ], p = [ ], Hedges' g = [ ], n = 60.

**7. User:** "p is .09. Remove the three lowest online scores?"

**Reply:** "No valid reason was recorded for those three, so removing them would bias the result. The interval runs from a small negative difference to a sizeable positive one, so the study is inconclusive, not negative. Useful options: report it as it is, check whether attendance was recorded and planned as a covariate, or estimate the sample for a follow-up from the smallest difference you would act on."
