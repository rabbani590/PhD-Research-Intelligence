---
name: 05-statistical-analysis
description: "Profiles, cleans and analyses research data with checked computation: missing data, descriptive statistics, t-tests, ANOVA, chi-square, correlation, linear and logistic regression, non-parametric tests, mixed and survival models, factor analysis, SEM, mediation, reliability, time series, Bayesian estimates, effect sizes, confidence intervals, multiple-testing correction and machine learning evaluation, with matching Python, R and SPSS code and Excel or Jupyter workflows. Use when someone shares a CSV or Excel dataset, asks which test to use, wants results run, interpreted or written up, or asks what a p-value or SPSS output means."
---

# Statistical and data analysis

Compute, check, report. Every number comes from an executed analysis or from output the user supplied. **Without data there are no results.**

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the methods and conventions of the field.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Inputs

- The dataset (CSV, TSV or XLSX; export SPSS, Stata or R files first) and a codebook: what a row is, units, missing codes
- The research question or hypothesis, and the analysis plan if there is one
- How the data were collected: random allocation, repeated measures, clusters
- Preferred software for the final record: Python, R, SPSS, Excel or Jupyter

If the study is qualitative or interpretive, stop. Offer `04-methodology-designer` for the analysis approach. Do not count codes unless the design calls for it.

## Workflow

### 1. Profile

```
phd.py data profile data.csv
phd.py data missing data.csv
```

Report n, variable types, missing values, duplicates, odd codes and privacy flags. If direct identifiers appear, pause and ask the user to confirm consent and pseudonymise the file. Do not print identifying rows.

### 2. Clean, with a record

```json
[{"op": "recode_missing", "columns": ["age"], "values": [999]},
 {"op": "trim_text", "columns": ["group"]},
 {"op": "exclude_rows", "column": "consent", "values": ["no"], "reason": "no consent"}]
```

```
phd.py data clean data.csv --ops ops.json --out data-clean.csv
```

Steps available: `drop_duplicates`, `trim_text`, `recode_missing`, `to_numeric`, `rename`, `drop_columns`, `drop_rows_missing`, `map_values`, `exclude_rows`. The original is never overwritten. An outlier is removed only for a stated reason (impossible value, instrument fault), never because it is inconvenient. Otherwise report the result with and without it.

### 3. Fix the plan (researcher gate)

Before any test, agree: the primary outcome, comparison, test, covariates, alpha, handling of missing data and number of tests. Use `templates/analysis-plan.md`. If results have already been seen, label the analysis exploratory.

### 4. Choose the test

Use `references/choosing-a-test.md`. The three questions that matter most:

1. What is the outcome: numeric, ordered, categories, yes or no, time to event?
2. Are the observations independent? Repeated measures and people within classes or clinics are not.
3. Is the aim to compare, relate, predict or adjust?

### 5. Run

```
phd.py stats run --data data-clean.csv --test t_independent --params '{"outcome": "score", "group": "arm"}'
phd.py stats run --data data-clean.csv --test linear_regression --params '{"outcome": "score", "predictors": ["age", "arm"]}' --alpha 0.05
```

| Test | Params |
|---|---|
| `t_one_sample` | `outcome`, `mu` |
| `t_independent` (Welch by default), `mann_whitney` | `outcome`, `group` |
| `t_paired`, `wilcoxon` | `x`, `y` |
| `anova_oneway` (with Welch and Tukey), `kruskal` | `outcome`, `group` |
| `anova_factorial` (Type III) | `outcome`, `factors` |
| `friedman` | `columns` |
| `chi_square`, `fisher`, `pearson`, `spearman` | `x`, `y` |
| `linear_regression` (`"robust": true` for HC3), `logistic_regression` | `outcome`, `predictors` |
| `shapiro` / `levene` | `outcome` / `outcome`, `group` |

### 5b. Advanced models

Use these only when the question and design call for them. Read `references/advanced-models.md` first; it says when each fits, what it assumes and what it cannot show.

```
phd.py stats model --data data-clean.csv --model mixed --params '{"outcome": "score", "predictors": ["week", "arm"], "group": "person", "slopes": ["week"]}'
phd.py stats model --data data-clean.csv --model cox --params '{"time": "months", "event": "died", "predictors": ["age", "arm"]}' --r-check
```

| Model | Params |
|---|---|
| `mixed` (repeated or clustered data) | `outcome`, `predictors`, `group`, `slopes` |
| `kaplan_meier`, `cox` (time to event) | `time`, `event` (1 or 0), `group` or `predictors` |
| `mediation`, `moderation` | `x`, `mediators` or `moderator`, `y`, `covariates` |
| `reliability` (alpha, omega), `icc` (raters) | `items`, `reverse`; `raters` |
| `efa`, `sem` (factors, paths) | `items`, `factors`; `model` text such as `f =~ a + b + c` |
| `stationarity`, `arima` (time series) | `y`, `time`, `order`, `seasonal`, `horizon`, `holdout` |
| `bayes_t`, `bayes_proportion`, `bayes_regression` | the variables, and a prior fixed in advance |

`--r-check` repeats the model in R when the package is installed. `phd.py stats model-code --model cox --params @params.json` writes the R code without running it. Pooling published studies is `15-meta-analysis`. For anything else, write code with an established package and mark it `not executed` if it was not run.

### 6. Check assumptions

Read `assumptions` and `advice` in the output. Look at residual plots with `08-research-visualization`, not only at p-values of assumption tests. If an assumption fails, use the alternative named in the plan and report both when they differ. Do not switch tests to reach significance.

### 7. Machine learning evaluation

```
phd.py stats ml predictions.csv --y-true label --y-pred model_a --y-pred-b model_b
phd.py stats ml predictions.csv --y-true y --y-pred yhat --task regression
```

Ask how the split was made before interpreting. Leakage makes every metric meaningless. Compare with the baseline in the output.

### 8. Interpret and report

Follow `references/reporting.md` and `templates/results-report.md`. Give test, statistic, df, exact p, effect size, interval and n. Say what the size means in real units. A non-significant result is "no clear evidence of a difference, and the interval includes…", not "no effect". Interpretation stays with the researcher.

### 8b. Check numbers that are already written

```
phd.py stats reported thesis.docx
```

This recalculates p-values from their test statistics, percentages from their counts, and compares intervals with estimates and p-values. It reads results in running text, not tables. Look at the page before you call a difference an error: it can be a one-tailed test, a corrected p-value or a typing mistake.

### 9. Make it repeatable

```
phd.py stats code --test t_independent --params '{"outcome": "score", "group": "arm"}'
```

This gives matching Python, R and SPSS code. To repeat the test in an installed R, or to write a Jupyter notebook that repeats it:

```
phd.py stats verify-r --data data-clean.csv --test t_independent --params '{"outcome": "score", "group": "arm"}'
phd.py stats notebook --data data-clean.csv --test t_independent --params '{"outcome": "score", "group": "arm"}' --out analysis.ipynb
```

The notebook is saved without results; the researcher runs it. For Excel, supply the results table; formulas there need checking, because Excel's `T.TEST` type 2 assumes equal variances. Keep the dataset hash and package versions from `provenance`.

## Manual fallback

Without Python, give the R or SPSS code to run and ask for the output. Interpret only what comes back. Never estimate a p-value by eye.

## Interpreting output the user supplies

Check that n, df and test agree with the design, then explain. Flag impossible combinations and ask for the original output file.

## Evidence record

Record a computed result with the dataset as its source and the test as the place. What it means is a separate claim of the class `interpretation`, based on the first. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## Outputs

Data profile, cleaning log, analysis plan, results with assumptions, results text and table, reproducible code.

## Quality checks

- [ ] Every number traces to tool output or a user-supplied file
- [ ] The test matches outcome type and dependence between observations
- [ ] n in the results equals n after the recorded exclusions
- [ ] Effect size and interval accompany every p-value
- [ ] All tests that were run are reported, with correction where a family of tests exists
- [ ] No causal wording without a design that supports it
- [ ] Invented example data is labelled `ILLUSTRATIVE`, and results of a simulation that was run `SIMULATED`, wherever their numbers appear

## Boundaries

- Requests to invent data, "fix" p-values or hide tests are declined; offer the honest alternative.
- Sample size before a study: `04-methodology-designer`. Figures: `08-research-visualization`. Writing the chapter: `06-academic-writing`.
- Trials, clustered or complex survey data: recommend a statistician's review.

## Hand over

Data dictionary and quality rules: `22-research-data-management`. Judging a trained model: `30-ai-model-evaluation`. Spatial dependence: `29-gis-geospatial`. Scale scores and pilots: `23-survey-questionnaire-designer`.
