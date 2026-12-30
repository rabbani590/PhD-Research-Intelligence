# How much can the result be trusted?

| Step | Question | Evidence |
|---|---|---|
| Code check | Does the solver solve a case with a known answer? | Exact solution, published benchmark |
| Solution check | Is the numerical error small here? | Tighter tolerance, three meshes |
| Input check | Are the values and ranges supported? | Source for each parameter |
| Calibration | Can the data fix the parameters? | Intervals, correlations, several starts |
| Validation | Does it predict new measurements? | Independent data, tolerance set before |
| Use | Is the question inside the tested range? | Table of tested and used ranges |

## Sentences that match the evidence

| Evidence | Sentence |
|---|---|
| Only solved | "The simulation gives 341 K under the stated assumptions." |
| Fitted | "After fitting r and K, the model follows the training data with an RMSE of 1.1." |
| Tested on independent data | "For loads of 1 to 5 kW it predicted the six independent peaks within 2 K." |
| Outside the range | "At 8 kW, which was not tested, the model gives 402 K. This is an extrapolation." |

## Common traps

- Two parameters appear only as a product: only the product can be estimated.
- The model is tuned after seeing the validation data: these are now fitting data. Say so and find new data.
- A model with more parameters always fits the same data at least as well. Compare with AICc or, better, with data that were kept back.
- Agreement in the mean can hide errors at the peak. Compare the quantity that the claim uses.
- Measured data have errors too. A model cannot be tested more finely than the measurement allows.
