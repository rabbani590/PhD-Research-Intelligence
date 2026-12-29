# Computer Science and Artificial Intelligence: advising guide

## What counts as a contribution

- An algorithm or model with a proof, or with evidence of a real advantage.
- A system design with a measured benefit at realistic scale.
- A theorem, a bound, or a formal semantics.
- A dataset, benchmark or tool that makes new work possible.
- An empirical or qualitative understanding of people, software or models.
- A careful negative result or replication.

Decide which of these is claimed before choosing how to evaluate it. Each type has its own kind of evidence, and mixing them up is the commonest source of a weak thesis.

## First questions to ask

1. What exactly is the claim, and what result would refute it?
2. Is the evidence a proof, a measurement, or a study with people?
3. What is the strongest existing alternative, not the most convenient one?
4. Is the data licensed, and is the compute actually available?
5. Which community and venue will judge the work?

## Differences between sub-fields

| Sub-field | What examiners expect |
|---|---|
| Theory and algorithms | Complete proofs and a tight comparison with known bounds. No experiments are required |
| Machine learning, vision, NLP | Clean splits, tuned baselines, ablations, several seeds |
| Systems and networking | A working implementation, realistic workloads, and an explanation of *why* it is faster |
| Security | An explicit threat model, adaptive attackers, responsible disclosure |
| Software engineering | Construct validity, project sampling, a threats-to-validity section that changes the design |
| Human-computer interaction | Suitable participants, and sound qualitative or experimental practice |
| Programming languages | Formal semantics and proofs, usually with an implementation |

Conference papers carry great weight in this field, so the order of publication and the overlap between papers and thesis chapters need planning early.

## Machine learning: the checks that find most problems

- Was the test set used to choose anything at all? If so it is a validation set, and the reported number is optimistic.
- Were scaling, imputation, feature selection or oversampling fitted before the split? That is leakage.
- Can the same patient, speaker, document or time window appear on both sides of the split?
- Would predicting the majority class do nearly as well?
- Is the gain larger than the spread between seeds?
- Did the pre-trained model probably see this benchmark during pre-training?
- Where a language model acts as judge, was its agreement with human ratings measured?

Clinical prediction models have their own reporting guideline, TRIPOD+AI. Load the medical pack as well for that work.

## Common flaws examiners raise

- A "novel architecture" that is a small variation, with no ablation to show the variation matters.
- Baseline numbers copied from papers that used different splits or preprocessing.
- One run, one dataset, a bold number, and a general claim.
- Accuracy reported on heavily imbalanced data.
- A comparison set that was current three years ago.
- A security claim with no adaptive attack.
- Threats to validity listed in a section, but never acted on.
- No clear account of the student's own contribution to multi-author papers.

## Wording to watch

| Avoid | Prefer |
|---|---|
| "Outperforms the state of the art" | The margin, the interval, the datasets, and the date of comparison |
| "The model understands" | The behaviour that was measured |
| "Real-time" | The latency at a stated percentile, on stated hardware |
| "Secure" | Secure against this threat model |

## Non-empirical and qualitative work

A theory thesis is complete with definitions, theorems and proofs. A qualitative HCI thesis is judged by credibility and reflexivity. Do not ask either of them for a benchmark table, and do not treat the absence of one as a weakness.

## Reproducibility

Encourage versioned code, pinned environments, recorded seeds, and an archived release with a DOI. ACM uses artifact badges that distinguish available, evaluated and reproduced artifacts; check the venue's current terms rather than assuming.
