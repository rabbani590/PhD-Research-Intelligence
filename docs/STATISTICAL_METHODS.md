# Statistical methods

What each method computes, how it was checked, and where it stops. Commands: `phd.py stats` and `phd.py meta`.

## How results were checked

`tests/data/reference.R` computes reference values with established R packages on `tests/data/synthetic.csv` (made by this project from a fixed seed) and `tests/data/bcg.csv` (13 published trials). `tests/test_models.py` and `tests/test_meta.py` compare the Python results with those values, to within 0.1% unless another limit is stated. When R and the packages are present, the tests also run the published examples that come with them.

| Method | Compared with | On |
|---|---|---|
| Mixed model | lme4 (variances within 1%, standard errors within 0.5%) | Synthetic data; `sleepstudy` |
| Kaplan-Meier, log-rank, Cox | survival | Synthetic data; `lung` |
| Exploratory factor analysis, KMO | factanal, psych | Synthetic data |
| Alpha, ICC | psych; Shrout and Fleiss (1979) | Synthetic data; published table |
| SEM and fit indices | lavaan | Synthetic data; `HolzingerSwineford1939`, `PoliticalDemocracy` |
| ARIMA | R's `arima` (standard errors within 2%) | Synthetic series |
| Bayesian t-test | BayesFactor; direct integration | Synthetic data; `sleep` |
| Moderation | R's `lm` | Synthetic data |
| Mediation | Product of coefficients, and data simulated with a known effect | Simulation |
| Bayesian proportion and regression | Exact arithmetic; least squares as the prior widens | Small tables |
| Omega | psych, by hand during development (0.6407 against 0.6400); not in the automatic tests | `HolzingerSwineford1939` |
| Pooled effects, tau-squared and its interval, Hartung-Knapp, Egger, trim and fill, leave-one-out, meta-regression, subgroups | metafor | BCG trials |
| Planned sample sizes | Published tables, R's `power.prop.test`, formulas by hand | Benchmarks AS07 to AS11 |
| The 17 basic tests | R and published values | `tests/test_stats.py` |

## Random datasets

`scripts/r_comparison.py` makes datasets with ties, gaps, skew, few cases and very different units, and compares the 17 basic tests and 12 models with R. On 180 datasets (seeds 31, 7 and 99) no value differed beyond the limits written in the script: 0.005% for the basic tests, up to 2% for the iterative models. When this project gave no result, the reason was a rule such as too few cases or separation. `tests/test_r_comparison.py` repeats a small run where R is installed.

This comparison and the one with lme4 found faults in version 3.0. All are repaired and kept as tests:

| Fault in 3.0 | Effect |
|---|---|
| Mixed models stopped at a variance of zero | 36 of 60 ordinary datasets refused, 6 with wrong values |
| Predictors in very large or small units | Logistic and Cox models refused as separated, others as repeated columns |
| Bayesian t-test with a very large effect | Credible interval cut off; no end for extreme values |
| Spearman below 10 cases | p from the t distribution, for example .100 where the exact value is .133 |
| Wilcoxon with decimals | Equal differences ranked as unequal; small change of p |
| Endless values, constant outcomes, perfect fits | Empty or meaningless results in place of an error |
| Planned size for a correlation | 1 case too many, up to 1% for very small effects |

## Real published meta-analyses

`scripts/meta_check.py` analyses the data of 13 published meta-analyses from the R package metadat in 96 ways: seven effect measures, REML and DerSimonian-Laird, with and without Hartung-Knapp. Estimates, intervals, tau², I² and Q agree with metafor to at least six digits. R needs a strict convergence setting for this; with its default, its REML results differ slightly in small samples of studies.

| Review | Published | This project |
|---|---|---|
| Colditz 1994, BCG vaccine, 13 trials, relative risk | 0.49 (0.34 to 0.70) | 0.49 (0.34 to 0.70) |
| Hackshaw 1997, passive smoking and lung cancer, 37 studies, relative risk | 1.24 (1.13 to 1.36) | 1.24 (1.13 to 1.36) |

## Numbers written in a manuscript

`stats reported` recalculates p-values for t, F, chi-square, r and z, percentages that come with their counts, and confidence intervals that come with an estimate. It allows for rounding, and names results that fit only a one-tailed test. On 59 published papers it could check 49 results in 8 papers and questioned 3, all small differences. Tables and unusual notation are mostly missed.

## SPSS syntax

`stats code` writes SPSS syntax for the 17 basic tests. It was run in GNU PSPP 2.0, a free program that reads the same syntax, on the synthetic data:

| Result | Tests |
|---|---|
| Runs unchanged and agrees | The three t-tests, chi-square, Mann-Whitney, Wilcoxon, Kruskal-Wallis, Friedman, Pearson, logistic regression, Shapiro-Wilk |
| Agrees without one keyword that PSPP lacks (`WELCH`, `COLLIN`) | One-way ANOVA, linear regression |
| Agrees with PSPP's own command, `GLM` | Factorial ANOVA |
| PSPP gives another p-value; R agrees with this project | Fisher's exact test |
| Not available in PSPP | Spearman; Levene's test inside `EXAMINE` |

Agreement on these data does not prove correctness on every dataset. For a thesis, repeat the main analysis in R: `--r-check`, `stats verify-r` and `meta verify-r` do this when R is installed.

## Methods in detail

| Method | Choice made here | Not covered |
|---|---|---|
| Missing values | Rows with a gap in a column that the test uses are left out, and their number is reported. `data missing` shows the pattern | Multiple imputation |
| `mann_whitney`, `wilcoxon` | Exact p below 50 cases without ties, otherwise normal with continuity and tie correction, as in R. The result names the method | |
| `spearman` | Exact p below 10 cases, then the t distribution | |
| `mixed` | REML; random intercept and slopes for one grouping factor; normal-based p-values | Crossed or nested groups, non-normal outcomes, Satterthwaite degrees of freedom |
| `kaplan_meier` | Log-log intervals | Left truncation, competing risks |
| `cox` | Efron ties; proportionality judged by the rank correlation of Schoenfeld residuals with time, which only approximates `cox.zph` | Time-varying predictors, strata, frailty |
| `mediation` | Ordinary regressions, percentile bootstrap, parallel mediators | Categorical outcomes, serial mediation, sensitivity to unmeasured causes |
| `moderation` | Centred variables, simple slopes, Johnson-Neyman limits inside the observed range | Moderators with three or more categories |
| `reliability` | Alpha with Feldt and bootstrap intervals; omega total from a one-factor model | Omega hierarchical, ordinal alpha |
| `efa` | Maximum likelihood; oblimin or varimax; parallel analysis with 500 random samples | Polychoric correlations, principal axis |
| `sem` | Normal-theory maximum likelihood, lavaan's default covariances, complete rows | Constraints, groups, means, ordinal items, robust corrections, missing-data likelihood, modification indices |
| `arima` | Exact likelihood; naive forecast as comparison | Automatic order choice, external predictors, changing variance |
| `bayes_t` | Cauchy prior, width 0.707 by default; other widths shown | One-sided tests, designs with covariates |
| `bayes_regression` | Conjugate normal prior on standardised coefficients | Hierarchical models |
| `meta` | REML, DerSimonian-Laird or Paule-Mandel; Hartung-Knapp; prediction interval with k - 2 degrees of freedom | Multilevel, network, dose-response, individual-participant data |

R's `metafor` uses the normal distribution for its default prediction interval, so its interval is narrower than the one given here. Subgroup differences are always tested with a normal-based test.

## What the tools refuse to do

- Give any result without data, or fill in a missing standard deviation or effect size.
- Report an estimate when the model did not converge, is not identified, or a predictor separates the outcome.
- Treat several effects from one study as independent, unless told to with `--allow-dependent`, which adds a warning.
- Plan a sample size without an effect size from the researcher.
- Skip over gaps in a time series.
