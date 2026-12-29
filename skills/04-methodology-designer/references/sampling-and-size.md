# Sampling and size

## Strategies

- **Probability** (simple, stratified, cluster, multistage): needed for estimates about a population. Requires a sampling frame. Clusters need a design effect: 1 + (m - 1) × ICC.
- **Non-probability** (convenience, quota, snowball): common and legitimate for exploration. It does not support population percentages. Say who is likely to be missing.
- **Purposive** (maximum variation, typical, critical, extreme, theoretical): chosen for information. State the logic and whom it leaves out.
- **Corpus or archive:** state the collection, the selection rule and what has been lost.

## Quantitative size

Inputs: design, primary outcome, smallest effect of interest, alpha, power, allocation, expected loss, clustering.

1. Take the effect from a meta-analysis, or from the smallest effect that would matter in practice. Published single-study effects tend to be too large, and small pilots are too imprecise to supply an effect size.
2. Compute, then inflate: n / (1 - expected loss), times the design effect for clusters.
3. Report every input, the software and the sensitivity ("with n = 80 we can detect d = 0.63 or more").
4. If n is fixed by access, report the detectable effect instead of pretending that n was planned.

Do not calculate "observed power" after the study. It restates the p-value. Report intervals.

Rules of thumb ("10 per predictor", "30 per group", "384 for any survey") are weak. The number 384 assumes simple random sampling, a 5-point margin, 95% confidence and p = 0.5.

## Qualitative size

**Information power:** fewer participants are needed when the aim is narrow, the sample is specific, theory is established, dialogue is strong and analysis is within cases. More are needed when the opposite holds.

**Saturation:** say which kind (code, meaning or theoretical), how it was judged and at which interview. It belongs to grounded theory and codebook approaches; some traditions, including reflexive thematic analysis, reject it.

Propose a provisional range, with a reason and the point at which it will be reviewed. Published studies in the same tradition are a better guide than a universal number.

## Computational size

Test-set size decides how small a difference can be detected. Repeat training with several seeds, count independent units (patients, not images) and split by that unit.
