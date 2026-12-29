# Choosing a test

## Independent observations

| Outcome | Compare | First choice | Rank-based or exact alternative |
|---|---|---|---|
| Numeric | One group with a value | One-sample t | Wilcoxon signed-rank |
| Numeric | Two groups | Welch t | Mann-Whitney |
| Numeric | Three or more groups | Welch or classic ANOVA, then Tukey | Kruskal-Wallis, then Holm-adjusted pairs |
| Numeric | Two or three factors | Factorial ANOVA | Model with robust errors |
| Numeric | Several predictors | Linear regression | Robust or quantile regression |
| Categories | Two categorical variables | Chi-square | Fisher (2x2, small expected counts) |
| Yes or no | Several predictors | Logistic regression | Firth penalised regression |
| Ordered | Two groups | Mann-Whitney | Ordinal regression |
| Count | Predictors | Poisson or negative binomial (R) | |
| Time to event | Groups or predictors | Log-rank, Cox (R `survival`) | |

## Dependent observations

| Situation | Method |
|---|---|
| Two measurements per person | Paired t or Wilcoxon |
| Three or more measurements | Friedman, or a mixed model |
| Before and after in two groups | Compare follow-up adjusted for baseline (ANCOVA), not two separate paired tests |
| Pupils in classes, patients in clinics | Mixed model or cluster-robust errors. With very few clusters, get advice |
| Paired yes or no | McNemar |

Treating dependent observations as independent is the most damaging common error: it makes intervals too narrow and p-values too small.

## Relationship between two variables

Plot first. Pearson for a straight-line relation between numeric variables; Spearman for a monotonic relation or ordered data. A curved relation can have r near zero. Agreement between two methods needs Bland-Altman or an intraclass correlation, not correlation.

## Normality

For t-tests and ANOVA the residuals matter, not the raw outcome. With moderate, similar group sizes these tests tolerate non-normality. Tests of normality miss problems in small samples and reject trivial departures in large ones, so look at a Q-Q plot. Choose the test from the design and outcome in advance; choosing it after a normality test distorts error rates.

## Likert items

A single item is ordered: use rank-based or ordinal methods. A validated multi-item scale score is usually treated as numeric. Say which you did.

## Multiple tests

| Situation | Approach |
|---|---|
| One planned primary outcome | No correction for it; label the rest secondary |
| All pairwise comparisons | Tukey, or Holm |
| Several primary outcomes | Holm |
| Large-scale screening | Benjamini-Hochberg, stating the false discovery rate |

## Missing data

- Report the amount and the pattern first.
- Complete-case analysis is unbiased mainly when data are missing completely at random. In regression it can also be acceptable when missingness depends only on the predictors.
- Multiple imputation assumes missing at random given the variables used. Include the outcome and variables related to missingness.
- Replacing gaps with the mean shrinks variation and distorts relations. Do not use it.
- If values may be missing because of their own size, add a sensitivity analysis.
