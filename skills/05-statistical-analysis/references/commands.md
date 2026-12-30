# Commands and parameters

How to choose: `choosing-a-test.md` and `advanced-models.md` in this folder.

## `data clean`

Steps available: `drop_duplicates`, `trim_text`, `recode_missing`, `to_numeric`, `rename`, `drop_columns`, `drop_rows_missing`, `map_values`, `exclude_rows`.

## `stats run`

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

## `stats model`

| Model | Params |
|---|---|
| `mixed` (repeated or clustered data) | `outcome`, `predictors`, `group`, `slopes` |
| `kaplan_meier`, `cox` (time to event) | `time`, `event` (1 or 0), `group` or `predictors` |
| `mediation`, `moderation` | `x`, `mediators` or `moderator`, `y`, `covariates` |
| `reliability` (alpha, omega), `icc` (raters) | `items`, `reverse`; `raters` |
| `efa`, `sem` (factors, paths) | `items`, `factors`; `model` text such as `f =~ a + b + c` |
| `stationarity`, `arima` (time series) | `y`, `time`, `order`, `seasonal`, `horizon`, `holdout` |
| `bayes_t`, `bayes_proportion`, `bayes_regression` | the variables, and a prior fixed in advance |

## Repeat the result

To repeat the test in an installed R, or to write a Jupyter notebook that repeats it:

```
phd.py stats verify-r --data data-clean.csv --test t_independent --params '{"outcome": "score", "group": "arm"}'
phd.py stats notebook --data data-clean.csv --test t_independent --params '{"outcome": "score", "group": "arm"}' --out analysis.ipynb
```
