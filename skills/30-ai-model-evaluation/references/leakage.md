# Leakage

Leakage means that information reaches training which will not be there in use. Scores then look better than the model is.

| Kind | Example | Remedy |
|---|---|---|
| Copies | The same image, cropped, on both sides | Remove copies and near copies before splitting |
| Shared unit | Three scans of one patient on both sides | Split by patient |
| Shared source | All positive cases come from one hospital | Split by hospital; test at a new one |
| Time | Tomorrow's price predicts today's | Train on the past, test on later data |
| Place | Neighbouring plots on both sides | Spatial blocks |
| Preparation | Scaling, imputation, selection or oversampling on all rows | Put every step inside the pipeline |
| Target in disguise | "Days in intensive care" predicts death | Ask when each value becomes known |
| Tuning on the test set | Best of twenty variants on the test set | One final test, all uses counted |
| Pretraining | A language model has seen the benchmark | Use newer or private items; report the risk |

## Questions to ask

1. At the moment of prediction, who knows this value, and since when?
2. What is one independent unit? Is it whole on one side?
3. In which order were cleaning, selection, balancing and splitting done?
4. How many models were scored on the test set, and are all of them reported?

## Warning signs

A score far above published work, one feature that carries nearly everything, a test score above the training score, no loss when the model moves to a new site in the paper but a large loss for others.

If leakage is found, the old result is withdrawn and not only footnoted: calculate again, and tell the supervisor and co-authors.
