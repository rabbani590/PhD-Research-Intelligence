# Explanations, groups, robustness

## Explanations

| Method | Answers | Weak point |
|---|---|---|
| Permutation importance | How much worse is the model without this information? | Related features hide each other |
| SHAP | How is this prediction divided among features, against a reference? | Depends on the reference rows; related features |
| Local linear model (LIME) | Which features matter near this case? | Can change with the seed; check fit and stability |
| Partial dependence | How does the prediction change with one feature? | Shows impossible combinations |

An explanation can be right about the model while the model is wrong about the world. "Income has the largest SHAP value" does not mean that income causes the outcome. For causes, a design is needed (`04-methodology-designer`).

Use explanations to find errors: a model that relies on the hospital's name or a ruler in the image has learned a shortcut.

## Groups

Report for each group: cases, share of positives, true and false positive rate, precision, calibration. Then discuss which matters:

| Measure to make equal | Fits when |
|---|---|
| True positive rate | Missing a case is the main harm |
| False positive rate | A false alarm is the main harm |
| Precision or calibration | People act on the score itself |
| Selection rate | The recorded target itself is biased |

If the share of positives differs, these cannot all be equal at once, unless the model is perfect. The choice is ethical and belongs to the researcher with those affected. Record it.

Small groups give wide intervals. "Too few cases to tell" is the right result for them. Data on ethnicity, health or religion need a legal basis and ethics approval.

## Robustness

`ai test --robustness` adds noise and missing values. These are simple stress tests. Add the changes that will really happen: another device, another season, other spelling, a new site. A test at another site is worth more than all of them.

## Ablation

Remove one part at a time and train again with the same tuning and the same folds or seeds. Compare with `ai runs --reference full`. Parts can overlap, so the losses do not add up.
