# Example workflow: Computer Science and Artificial Intelligence

> ILLUSTRATIVE ONLY. The topic and all details are invented to show the shape of the process. Nothing here is a finding.

**Topic:** Detecting machine faults from sound recordings when few labelled examples exist.

1. **Set the claim.** "Pre-training on unlabelled machine sound improves fault detection when fewer than 50 labelled clips are available." Write down what result would refute it.
2. **Review.** Search IEEE Xplore, the ACM Digital Library, DBLP and arXiv. Mark preprints as not peer reviewed. Record the best published methods and, crucially, the splits they used.
3. **Confirm the question.** *Gate: researcher.*
4. **Fix the split.** Split by machine, not by clip, because clips from one machine are not independent. Lock the test set and record its hash.
5. **Choose baselines.** Majority class, a spectral-feature classifier, and one recent deep method. Give each the same tuning budget, and record it.
6. **Choose the metric.** Faults are rare, so use average precision and recall at a fixed false-alarm rate, not accuracy.
7. **Pilot for leakage.** Run the pipeline on shuffled labels. A model that still scores well has leakage somewhere; find it before going further.
8. **Run.** Five seeds per method and per label budget, decided in advance. Log every run, including the ones that crash.
9. **Ablate.** Without pre-training; with pre-training on unrelated sound; with a smaller network.
10. **Analyse.** Bootstrap by machine. Report the spread across seeds separately from test-set uncertainty. Sample and code the errors.
11. **Report.** State the limits: machine types covered, microphone placement, compute cost. Release code and split files.

**If things go wrong**

| Event | Response |
|---|---|
| The simple baseline wins | Report it. The finding may be that this task does not need a deep model |
| Gains vanish once split by machine | Treat the earlier gain as leakage and say so plainly |
| A stronger paper appears mid-project | Add it to the comparison and narrow the claim rather than ignoring it |

**Variant for a theory thesis:** replace steps 4 to 10 with definitions, conjecture, proof attempts, a search for counter-examples, an independent check of the proofs, and comparison with known bounds.
