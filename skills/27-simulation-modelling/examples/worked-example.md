# Worked example (ILLUSTRATIVE)

The culture, data and numbers are invented to show the method.

**Request:** "Model the growth of my algae culture and tell me the maximum density."

**Question made exact:** "Which density does the culture approach under lamp A, within 5 g/L?" Logistic growth with two parameters was chosen. Light limitation was written down as left out.

**Specification:** growth rate r and capacity K were marked "assumed", with ranges from two papers. The researcher corrected the start value, which had been read from the wrong bottle.

**Numbers:** a run with a tighter tolerance changed the density by less than 0.001 percent, so solver error does not matter.

**Sensitivity of the final density:** K explained 97 percent of the variance and r almost none. To know the final density, more early samples would not help. More late samples would.

**Calibration on bottles 1 to 3:** r 0.50 per day (0.47 to 0.53), K 99 g/L (96 to 103). All starting points reached the same solution.

**Validation on bottle 4, not used before:** 11 of 12 points lay within the tolerance of 5 g/L that had been set. The model was too high on the last day by 8 g/L.

**Text for the thesis:**

> The simulated density approached 99 g/L (95% interval of the fitted capacity 96 to 103). In an independent bottle, 11 of 12 measurements lay within 5 g/L of the simulation. The model overestimated the last measurement, which fits with a loss of nutrients that it does not contain. It was tested at one light level only.

**What was not written:** "The model proves that the maximum is 99 g/L" or "validated model" without range and data.
