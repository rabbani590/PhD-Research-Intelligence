# Advanced models: when they fit and what they cannot show

Fix the model in the analysis plan before looking at results. A model that was chosen after trying several is exploratory; say so.

## Choosing

| Situation | Model | Least data to plan for |
|---|---|---|
| Rows belong to people, classes, clinics or sites | `mixed` | 20 or more groups for trustworthy p-values; fewer than 5 is refused |
| Outcome is time until an event, and some people never had it | `kaplan_meier`, then `cox` | About 10 events per predictor |
| Theory says x works through m | `mediation` | Several hundred for small paths; x, m and y measured in that order |
| Theory says the effect of x depends on w | `moderation` | Much more than for the main effect |
| Several items are added into one score | `reliability` | 100 or more people |
| Two or more raters score the same subjects | `icc` (numbers) or `lit kappa` (categories) | 30 or more subjects |
| Unknown structure behind many items | `efa` | Several hundred; five or more items per factor |
| Known structure or a path theory to test | `sem` | 200 or more, and more for complex models |
| One series measured many times | `stationarity`, then `arima` | 50 or more points; several full seasons |
| You want evidence for "no difference", or have real prior knowledge | `bayes_t`, `bayes_proportion`, `bayes_regression` | Depends on the prior |

The numbers in the last column are planning conventions, not laws. Use `stats power` or simulation for the actual study.

## Mixed models

Random intercepts say that groups start at different levels. Random slopes say that an effect differs between groups; include them for a predictor that varies inside groups, if the data allow. A singular fit means that the random part is too rich. Report the variance components and the ICC, not only the fixed effects. The tool's p-values use the normal distribution; for few groups use `lmerTest` in R. Crossed groups, more than one level and non-normal outcomes need `lme4` or `glmmTMB`.

## Survival

Code the event as 1 and censoring as 0, and check why people were censored. Report medians with intervals, curves and numbers at risk. If the proportionality check fails, one hazard ratio hides a changing effect. Competing risks, time-varying predictors and recurrent events need R's `survival` or `cmprsk`.

## Mediation and moderation

A significant indirect effect in data from one moment cannot tell mediation from confounding or from the reverse order. Write "consistent with". Name the unmeasured causes that could link the mediator and the outcome. For moderation, the interaction term is the test; simple slopes describe it.

## Reliability

Alpha assumes that every item reflects the construct equally; omega does not. Neither shows that there is one dimension. Choose the ICC form from the design (`2,1` for raters who stand for others, `3,1` for these raters only) and name it.

## Factor analysis and SEM

Explore with one sample and confirm with another. Decide the number of factors from theory and parallel analysis, not from the eigenvalue-above-one rule. In `sem`:

```
f =~ a + b + c      f is measured by a, b, c (the first loading is fixed to 1)
y ~ f + x           y depends on f and x
a ~~ b              a and b share something beyond the model
f =~ 0.8*a + b      a number and * fix a value
```

Defaults follow lavaan's `sem`: factors that nothing explains covary, and so do the residuals of final outcomes. `added_by_default` in the output lists them. Constraints, labels, groups, means, ordinal items and missing-data likelihood are not supported; use `lavaan`. Do not add correlated errors only because they improve fit.

## Time series

Plot first. Choose the order from theory, autocorrelations and residual checks, not by trying orders until one is significant. Use `holdout`: a model that cannot beat repeating the last value is not useful for forecasting. The tool refuses series with gaps.

## Bayesian estimates

State the prior and where it comes from, before seeing the data, and show the result under other priors. A Bayes factor compares two models; it is not the probability that a hypothesis is true. These models have exact solutions, so there are no sampling diagnostics. Hierarchical models need Stan or PyMC.

## More than one model

Report every model that was fitted. Compare models on the same rows. If the conclusion depends on one modelling choice, that dependence is a finding.
