---
name: 15-meta-analysis
description: "Meta-analysis: effect sizes, random effects, heterogeneity, forest and funnel plots. Use when results of several studies may be pooled. Finding and screening them: 14. Own raw data: 05."
---

# Meta-analysis and evidence synthesis

Decide first whether the studies can be combined. Then compute, and show how much the answer depends on each choice.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md`, `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` and `${CLAUDE_PLUGIN_ROOT}/core/evidence-validation.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the field's effect measures and appraisal tools.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which studies, and which numbers does each one report, with the page?
2. What are the main outcome, the time point and the effect measure?
3. Is there an analysis plan, written before the results were seen?

Also useful, but not worth a fourth question (look it up, or assume it and say so): ratings of risk of bias and planned subgroups. If there is no plan, write one with `templates/analysis-plan.md` before extracting results.

## Workflow

### 1. Can they be pooled? (researcher gate)

Pool only when the studies ask the same question of similar people, with comparable treatment or exposure, comparison and outcome. Go through `references/pooling-decisions.md`. If the answer is no, do the structured synthesis described there. Do not use a random-effects model to excuse combining unlike studies.

### 2. Collect the numbers

One row per study in a CSV, from `templates/study-data.md`. Copy numbers from the paper with their location. Never fill in a missing standard deviation by guessing. Allowed routes, each recorded: ask the authors, compute it from a reported interval, standard error, t or exact p, or leave the study out of the pool and list it.

| Measure | Columns besides `study` |
|---|---|
| `SMD`, `MD` | `m1`, `sd1`, `n1`, `m2`, `sd2`, `n2` |
| `OR`, `RR`, `RD` | `events1`, `n1`, `events2`, `n2` |
| `COR` | `r`, `n` |
| `PLO` (single proportion) | `events`, `n` |
| `GEN` (already computed) | `yi` with `vi`, `sei`, or `low` and `high` (95% interval, log scale for ratios) |

Check that a standard error was not copied as a standard deviation, that a higher score means the same thing in every study, and that a control group is not counted twice.

### 3. Pool

```
phd.py meta run studies.csv --measure SMD --out result.json
```

The default is a random-effects model with REML and Hartung-Knapp intervals. Change it with `--model fixed`, `--method DL` or `--no-hartung-knapp` when the plan says so. More than one effect from a study is refused, because they are not independent: apply the rule from the plan, or use a multilevel model in R.

### 4. Read heterogeneity before the average

Look at the spread in the forest plot, tau, the prediction interval and then I-squared. If the prediction interval includes effects in the other direction, the average does not describe what a new study would find. See `references/reading-results.md`.

### 5. Explain differences

```
phd.py meta run studies.csv --measure SMD --subgroup design --moderator mean_age --out by-design.json
```

Only for factors named in the plan. Use the test between subgroups. Plan for ten or more studies per moderator. These comparisons are observational even when every study is a trial.

### 6. Test how firm the answer is

The output already holds leave-one-out results, the other model, Egger's test, and trim and fill. Add one run without studies at high risk of bias. Trim and fill is a what-if calculation, not a corrected result. With fewer than ten studies do not interpret funnel asymmetry.

### 7. Draw

```
phd.py meta figures result.json --out figures/
```

### 8. Confirm in R

```
phd.py meta verify-r studies.csv --measure SMD
phd.py meta code --measure SMD --data studies.csv
```

The first needs R with `metafor`. The second only writes the code.

### 9. Report

Use `templates/results-report.md`: studies and people, measure, model, estimate with interval, prediction interval, tau, I-squared, sensitivity results, certainty of the evidence and what was left out. Rate certainty with the field's system (for example GRADE in health); this tool does not rate it.

## If something is missing

- **Python:** Use `metafor` in R, or RevMan or JASP, with the same data table. For two or three studies, show them side by side without a pooled number. Never estimate a pooled value by eye.
- **Internet:** Everything works offline.
- **Files:** Ask for the table or the papers. Never fill in a study's result from memory.

## Outputs

**Main result:** One pooled estimate with its interval, prediction interval and forest plot, or the reason why the studies should not be pooled. Give this first. The rest supports it.

Data table with locations, analysis plan, pooled result with heterogeneity, forest and funnel plots, sensitivity table, R code, results text, list of studies that could not be pooled with reasons.

## Quality checks

- [ ] Every number in the table has a page or table reference, and a second person checked it
- [ ] One effect per study, chosen by a rule set in advance
- [ ] Direction of effect is the same in every row
- [ ] The prediction interval is reported whenever three or more studies are pooled with random effects
- [ ] Subgroups and moderators were planned, or are labelled exploratory
- [ ] Studies without usable numbers are listed, not silently dropped
- [ ] Risk of bias appears in the conclusion, not only in a table
- [ ] No claim that the absence of asymmetry proves the absence of publication bias

## Boundaries

- **Which skill?** Use `14-systematic-review` until the set of studies is fixed, and `02-literature-review` when the findings can only be compared in words.
- Finding and screening studies: `14-systematic-review`. Planning the search: `02-literature-review`.
- Analysing your own raw data: `05-statistical-analysis`.
- Network, multilevel, diagnostic-accuracy, dose-response and individual-participant meta-analysis are not built in. Use `netmeta`, `metafor` or `mada` in R, with a statistician.
- Treatment decisions and guidelines need clinical experts.

## Hand over

Pooled accuracy of prediction models needs `30-ai-model-evaluation` to judge each model first.
