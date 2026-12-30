# Worked example (ILLUSTRATIVE)

The study, data and scores are invented to show the method.

**Request:** "My random forest predicts readmission with 97 percent accuracy. Can you write the results section?"

**Look first:** 600 visits of 200 patients, 38 percent readmitted. `ai check` reported:

- `patient_id` repeats, and the split had been random by visit
- the feature `followup_calls` alone nearly gave the answer: calls are made after readmission

**What was said:** "I cannot write up 97 percent. The model saw the same patients in training and a value from the future. Let us calculate again."

**Again:** the feature was removed and the data split by patient, with 120 visits set aside.

| Model | Test folds, AUC | Training data |
|---|---|---|
| Logistic regression | 0.75 | 0.76 |
| Random forest | 0.74 | 0.85 |
| Baseline | 0.50 | 0.50 |

The corrected comparison gave no difference between the two models (p = 0.81). The simpler one was chosen.

**One test:** AUC 0.74 (0.64 to 0.82), baseline 0.50. Calibration slope 1.09. At the threshold chosen on training data, sensitivity was 0.46.

**Groups:** the true positive rate was 0.60 for men and 0.29 for women, a gap of 0.31 (0.04 to 0.57). This went into the main text and not the appendix.

**Text:**

> On 120 visits of patients who were not used for training, the model reached an AUC of 0.74 (95% interval 0.64 to 0.82). It found 46 percent of readmissions, and fewer among women than men. The data come from one hospital, and the model has not been tested elsewhere. An earlier analysis with 97 percent accuracy was withdrawn because of leakage.
