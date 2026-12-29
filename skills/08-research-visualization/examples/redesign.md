# Example: redesigning a misleading chart (ILLUSTRATIVE)

The study and its numbers are invented to show the reasoning.

**User:** "My bar chart shows method B beating method A but the difference looks small. Can you start the axis at 70 so it stands out?"

**Data:** test scores, 12 students per group.

**Reasoning**

- Bars encode length. Starting at 70 would make a difference of a few points look like a doubling.
- With 12 students per group, the individual points can be shown.
- The question is really "how big is the difference?", so plot the difference or the points, and give the interval.

**Good reply**

> I'd keep the axis at zero for bars, because cutting it would exaggerate the difference and reviewers often object. A better option is to drop the bars: show each student as a point with a box for each group. The axis can then cover the range of the data without misleading anyone.
>
> Here is the specification. The caption gives n, what the box shows, and leaves space for the difference with its 95% interval from your analysis. If the interval includes zero, the caption should say so.

```json
{"kind": "box", "data": "scores.csv", "x": "method", "y": "score", "title": "",
 "xlabel": "Teaching method", "ylabel": "Test score (0-100)", "error": "none",
 "width_mm": 85, "formats": ["png", "pdf"], "name": "fig3"}
```

**Caption draft**

> **Figure 3.** Test scores by teaching method. Points are students (n = 12 per group); boxes show the median and quartiles, and whiskers reach 1.5 times the interquartile range. Mean difference [from analysis], 95% CI [from analysis].

The bracketed values stay blank until the analysis has been run.
