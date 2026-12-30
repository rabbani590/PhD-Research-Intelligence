# 30 AI model evaluation

Judge machine-learning models fairly.

| | |
|---|---|
| You give | A data table with the target, or saved predictions of any model. |
| You get | Findings on leakage, group or time splits, nested cross-validation, one logged final test, AUC with DeLong intervals, calibration, threshold measures, differences between groups, comparison over seeds, explanations of single cases, and a report. |
| Built-in checks | Test rows are set apart before anything is fitted, and each use of the test set is logged. Comparisons correct for overlapping training sets. |
| Limits | Built-in training covers scikit-learn models on tables. For deep learning, bring the predictions. Explanations show the model and not causes. SHAP needs its own package. |

## Commands

| Command | Does |
|---|---|
| `phd.py ai check` | Look for leakage and weak points in the data |
| `phd.py ai split` | Set training and test rows apart |
| `phd.py ai cv` | Compare models by nested cross-validation |
| `phd.py ai test` | Score one chosen model on the test rows |
| `phd.py ai scores` | AUC, calibration and threshold measures |
| `phd.py ai groups` | Compare errors between groups |
| `phd.py ai runs` | Compare models over folds, seeds or datasets |
| `phd.py ai explain` | Explain one prediction |
| `phd.py ai report` | Draft the evaluation report from saved results |

Options: `python scripts/phd.py ai COMMAND --help`. Server tool: `evaluate_ai_model`.

## Files

- [Instructions](../../skills/30-ai-model-evaluation/SKILL.md)
- [Explaining and fairness](../../skills/30-ai-model-evaluation/references/explaining-and-fairness.md)
- [Leakage](../../skills/30-ai-model-evaluation/references/leakage.md)
- [Metrics](../../skills/30-ai-model-evaluation/references/metrics.md)
- Template: [evaluation-plan.md](../../skills/30-ai-model-evaluation/templates/evaluation-plan.md)
- [Worked example](../../skills/30-ai-model-evaluation/examples/worked-example.md)

## Tests

[aimodels.yaml](../../tests/benchmarks/aimodels.yaml), [test_biblio_geo_ai.py](../../tests/test_biblio_geo_ai.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
