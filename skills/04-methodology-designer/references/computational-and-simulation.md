# Computational and simulation studies

## Machine learning evaluation plan

1. State the claim as a comparison: M beats B on task T, by at least δ, in conditions C.
2. **Data:** source, licence, consent, label quality, known biases, and duplicates across splits.
3. **Splits:** by person, site or time, matching how the system would be used. Lock the test set and use it once.
4. **Baselines:** a trivial one, a strong classical one and the current best, all tuned with the same budget.
5. **Metrics:** suited to imbalance and cost of errors; include calibration when probabilities are used.
6. **Variation:** at least 3 to 5 seeds, intervals, paired tests on the same cases.
7. **Ablation:** remove each claimed component.
8. **Robustness:** another dataset, shift, subgroups, failure cases.
9. **Reproducibility:** code, versions, configuration, hardware, compute.

Common leaks: scaling or feature selection before splitting, oversampling before splitting, several images of one patient on both sides, using future data, and benchmark text in pre-training data.

## Simulation

| Step | Question | Evidence |
|---|---|---|
| Conceptual model | Are the right processes included? | Assumption table with reasons |
| Verification | Is the model solved correctly? | Known solutions, unit tests, mesh or time-step convergence |
| Calibration | How were parameters set? | Data and ranges, separate from validation data |
| Validation | Does it match reality for this use? | Independent data and an error measure fixed beforehand |
| Uncertainty | How do inputs affect outputs? | Sensitivity analysis over plausible ranges |
| Experiments | What scenarios, how many runs? | Design table; replications for stochastic models; warm-up removed |

A calibrated model that reproduces its own calibration data has not been validated. Limit claims to the validated range.

## Digital twins and sensor studies

Record sensor type, accuracy, calibration, placement, sampling rate, clock synchronisation, gaps and drift. A model with no live data exchange is a simulation, not a digital twin. State the direction and frequency of the exchange.
