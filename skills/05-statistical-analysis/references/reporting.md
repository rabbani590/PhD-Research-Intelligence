# Reporting and interpreting

## Sentence patterns

Replace the brackets with computed output only.

- **t-test:** "Scores were higher in [A] (M = [ ], SD = [ ]) than in [B] (M = [ ], SD = [ ]), mean difference [ ], 95% CI [ , ], Welch's t([df]) = [ ], p = [ ], Hedges' g = [ ]."
- **ANOVA:** "Welch's F([df1], [df2]) = [ ], p = [ ], ω² = [ ]. Tukey comparisons showed…"
- **Chi-square:** "χ²([df], N = [ ]) = [ ], p = [ ], V = [ ]." Give the counts and percentages too.
- **Correlation:** "r([n - 2]) = [ ], 95% CI [ , ], p = [ ]."
- **Regression:** "Holding the other predictors constant, a one-[unit] higher X was associated with a [b]-[unit] difference in Y, 95% CI [ , ], p = [ ]." Give the full table.
- **Logistic:** "OR = [ ], 95% CI [ , ]." State the outcome category modelled and the reference group.
- **No clear difference:** "The data do not show a clear difference (difference [ ], 95% CI [ , ]). The interval includes effects as large as [ ], so an important difference cannot be ruled out."

Write p to two or three decimals and p < .001 below that. Never write p = .000.

## Effect sizes

Labels such as "small, medium, large" (d = 0.2, 0.5, 0.8) were offered as a last resort when a field has no better reference. Prefer real units, comparison with known effects in the area and the smallest effect that would matter.

## Frequent misreadings

| Statement | Correction |
|---|---|
| "p = .04, so there is a 96% chance the hypothesis is true" | p is the probability of data at least this extreme if there were no effect, given the model |
| "p = .20, so the groups are the same" | Absence of evidence. Look at the interval, or plan an equivalence test |
| "p = .06 shows a trend towards significance" | Report the estimate and interval, and leave it there |
| "Highly significant, so important" | Significance depends on n. Look at size |
| "Significant in men, not in women, so the effect differs by sex" | Test the interaction |
| "R² is low, so the model is useless" | It depends on the purpose. An effect can matter at low R² |

## Matching software

Results can differ for legitimate reasons: Welch or Student; Type II or III sums of squares; Yates correction; exact or approximate rank tests; reference category; treatment of ties and missing values. Find the setting before calling something an error.

SPSS: `Sig.` is p, and the t-test table shows two rows; use "equal variances not assumed" for Welch. `Sig. = .000` means p < .001. `Exp(B)` is the odds ratio.
