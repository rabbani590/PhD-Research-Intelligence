# Example workflow: Engineering and Technology

> ILLUSTRATIVE ONLY. The topic and every number below are invented to show the shape of the process. Nothing here is a finding.

**Topic:** Heat transfer in a finned heat sink with a modified fin profile.

1. **State the gap.** Record the thermal resistance of the reference design from a cited source, and the target set by the application. Output: a problem statement with units.
2. **Review the literature.** Search Compendex, Scopus and IEEE Xplore. Record strings, limits and dates. Code the papers by fin shape, flow regime and type of evidence. Output: literature matrix.
3. **Confirm the question.** *Gate: researcher.* "How does fin profile X change thermal resistance and pressure drop in the laminar range?"
4. **Analytical estimate.** Use dimensionless groups to predict the order of magnitude. This becomes a sanity check on everything that follows.
5. **Simulation.** Verify the solver on a standard duct-flow case with a known answer. Refine three grids systematically and report the grid convergence index for thermal resistance, which is the quantity reported.
6. **Plan the experiment.** Two fin profiles and four flow rates, three separately manufactured specimens per profile, randomised run order. Calibrate thermocouples and the flow meter. Build the uncertainty budget before any testing.
7. **Validate.** Compare the simulation against the reference profile first. Do not tune the model on the modified profile.
8. **Analyse.** Factorial ANOVA with the specimen as the replicate. Report the difference, its interval, and the combined measurement uncertainty.
9. **Interpret.** Is the improvement larger than the uncertainty? Does it survive the pressure-drop penalty? State the validated range.
10. **Report.** Figures with units and uncertainty bars; scripts and input decks archived; limits stated in the conclusion, not only in the appendix.

**If things go wrong**

| Event | Response |
|---|---|
| Simulation and test disagree | Report it. Check boundary conditions and heat losses before changing the model, and log every change made |
| No improvement is found | Report the null result with its uncertainty; the mechanism may still be the contribution |
| Specimens vary more than expected | Report manufacturing variability as a result, and revise the replicate count openly |
