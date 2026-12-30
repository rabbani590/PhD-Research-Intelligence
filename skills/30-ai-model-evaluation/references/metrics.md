# Choosing measures

| Situation | Main measure | Add |
|---|---|---|
| Two classes, similar size | AUC or balanced accuracy | Confusion matrix at the threshold in use |
| Rare class | Average precision, with the share of positives as the level of chance | Recall and precision at the threshold |
| Probabilities are used for decisions | Brier score, calibration slope and plot | AUC |
| Several classes | Macro F1 or balanced accuracy | Results by class |
| Number as target | MAE in the unit of the target | RMSE when large errors matter more; R² with care |
| Ranking or search | Precision among the first k, nDCG | |
| Image regions | Dice or IoU for each case, not pooled | Distance between borders |

- **Accuracy** misleads when classes are unequal: 95 percent is what "always no" reaches at 5 percent positives.
- **AUC** does not depend on a threshold and says nothing about calibration.
- **Precision** depends on how common the class is. It falls when the model moves to a population with fewer cases.
- **R²** depends on the spread of the target, so it cannot be compared between datasets.

## Thresholds

Choose the threshold on training or validation data from the costs of the two errors. 0.5 is only a habit.

## Uncertainty

| Source | How to show it |
|---|---|
| Which cases are in the test set | Interval from DeLong, Wilson or the bootstrap; resample patients when they have several rows |
| Which cases were used for training | Repeated or nested cross-validation |
| Random start of training | Several seeds, mean and spread |

Folds share training data, so a plain t test over folds finds differences too easily. `ai runs --train-share` uses the correction of Nadeau and Bengio. To compare over many datasets use the Friedman test with corrected pairs. Two models on the same test cases: DeLong for AUC, McNemar for right and wrong.

## Reporting guides

TRIPOD+AI for clinical prediction, CLAIM for medical imaging, STARD-AI for diagnostic accuracy, REFORMS for science with machine learning. Check the current version at the EQUATOR Network.
