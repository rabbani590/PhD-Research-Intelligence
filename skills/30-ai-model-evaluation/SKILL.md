---
name: 30-ai-model-evaluation
description: "Judges machine-learning models: leakage, splits, metrics, calibration, fairness, explanations. Use when a predictive model is trained or evaluated. Testing effects in data: 05. Fixing code: 26."
---

# AI model evaluation

Help the researcher find out how well a model will do on new cases, and for whom. Training, validation and independent test results are always named and kept apart.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name usual groups, metrics and reporting guides. `phd.py discipline setting <id> --skill 30` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is the model for, and what does a wrong answer cost?
2. Where are the data or the saved predictions, and what is one row?
3. How were the split and the settings chosen?

Also useful, but not worth a fourth question (look it up, or assume it and say so): columns for person, site and time, and groups that could be treated unequally.

## Workflow

### 1. Fix the plan before training

Copy `templates/evaluation-plan.md`. Decide the unit (patient, image, sentence), the main metric, the baseline, the groups, and what counts as good enough. For the choice of metric see `references/metrics.md`.

### 2. Look for leaks

```
phd.py ai check data.csv --target outcome --group patient_id
```

It finds copies, features that give the answer away, missing values that depend on the target, repeated units, rare classes and empty features. It cannot see what was done before the file was made. Ask: "Was anything fitted on all rows, such as scaling, selection of features, oversampling or a pretrained model that saw these data?" See `references/leakage.md`.

### 3. Put the test set aside

```
phd.py ai split data.csv --target outcome --group patient_id --out split.csv
phd.py ai check split.csv --target outcome --split split --group patient_id
```

Split by person or site when units repeat, by time when the claim is about the future, and by spatial block for places (`29-gis-geospatial`). The test rows are not looked at again until step 5.

### 4. Choose a model on the training rows

```
phd.py ai cv split.csv --target outcome --split split --group patient_id --positive yes --models linear,forest --out folds.csv
phd.py ai runs folds.csv --train-share 0.8
```

Settings are chosen inside each fold, and a baseline that ignores the features is always included. The gap between training and fold scores shows overfitting. `ai runs` compares models with a test that allows for shared training data. For an ablation, give the scores of each variant and `--reference full`.

### 5. Test once

```
phd.py ai test split.csv --target outcome --model linear --group patient_id --positive yes --explain --robustness --out predictions.csv
```

Every use of the test set is written to a log and must be reported. If the result disappoints, do not return to step 4 with the same test set.

For a model trained elsewhere, start here with its saved predictions:

```
phd.py ai scores predictions.csv --target y_true --score prob --positive yes
phd.py stats ml predictions.csv --y-true y_true --y-pred y_pred
```

### 6. Groups, explanations, robustness

```
phd.py ai groups predictions.csv --target y_true --prediction prob --group sex --positive yes
phd.py ai explain split.csv --target outcome --model forest --row 12 --positive yes
```

Group columns that were left out of the model can be joined to the predictions by row number. Permutation importance needs no further package. SHAP values are added when `shap` is installed. `ai explain` makes a local linear explanation in the manner of LIME, with its fit and stability. Explanations describe the model and not the world. See `references/explaining-and-fairness.md`.

### 7. Report

```
phd.py ai report --title "Model for outcome" --cv cv.json --test test.json --groups groups.json --out report.docx
```

Save each command's output to a file first. The draft marks what only the researcher knows: purpose, origin of the data, harm, limits.

## If something is missing

- **Python:** Make the plan from the template, check for repeated persons across the split in a spreadsheet, and compute sensitivity, specificity and precision from the confusion matrix by hand. AUC and intervals need software.
- **Internet:** Everything works offline.
- **Files:** With scores only, comment on the design and say that no score was recomputed.

## Outputs

**Main result:** One test result with its interval beside the baseline, and a statement on leakage. Give this first. The rest supports it.

Evaluation plan, leakage check, split file, cross-validation and comparison table, test result with interval, calibration and group tables, explanation, evaluation report, script that repeats the work.

## Works with

`05-statistical-analysis` for tests, `26-research-software-engineering` for code, `17-reproducibility` for reruns, `21-research-ethics-compliance` for data on people, `22-research-data-management` for versions.

## Quality checks

- [ ] No person, site, image series or period is on both sides of the split
- [ ] All preparation was fitted on training rows only
- [ ] A simple baseline had the same tuning effort
- [ ] Test and cross-validated scores are named as such, with intervals
- [ ] The number of uses of the test set is stated
- [ ] Rare classes have more than accuracy
- [ ] Results are shown for the groups that matter, with numbers of cases

## Boundaries

- **Which skill?** To judge predictions on new cases: here. To test or estimate an effect, also with regression: `05-statistical-analysis`.
- Never invent a score, a curve or a run, and never call a cross-validated score a test result.
- Language models need more: possible training on the test items, prompt choice on test data, and changes of the service version. Record model, version, date and prompt.
- A model for diagnosis, hiring, credit or policing needs external validation and expert, ethical and often legal review. A good score here is not permission to use it.
- No gap found between groups does not show that a model is fair.
