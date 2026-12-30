# Feature matrix

What version 1.0 had, what version 2 adds, and what is still missing. Written before the version 2 work started, by reading the code and running it, and updated as each part is finished.

## Where version 1.0 stood

| Area | Implemented | Partial | Missing |
|---|---|---|---|
| Skills | 12, each with references, templates and an example | | Knowledge graph, review automation, meta-analysis, qualitative, reproducibility, grants, laboratory, presentations |
| Research gaps | Cross-table of coded studies with a grade for the search | One kind of gap only; no paper or page behind it | Contradictions, page-level evidence, confidence per gap |
| Systematic reviews | Search strings, duplicates, PRISMA arithmetic, agreement | Screening kept in the user's own spreadsheet; RIS not read | Decision history, conflicts between reviewers, counts taken from the record |
| Statistics | 17 tests, power for 5 designs, R check | | Mixed models, survival, factor analysis, SEM, Bayesian, time series, mediation, moderation, reliability, meta-analysis |
| Qualitative | Guidance inside skill 04 | | Transcripts, codebook, quotations with locations |
| Reproducibility | Dataset hash and versions on each result; notebooks | No record across runs | Dataset versions, run log, environment record, re-run check |
| Project record | Milestones, actions, meetings, feedback, roles | Chapters, datasets and publications not tracked | Dashboard, history of changed questions and methods |
| Security | Path limit, injection flags, private notes | Records are plain files | Encryption |

## Weaknesses found in the code

- `lit gaps` treats an empty cell as a candidate and has no place for the paper or page behind it.
- `lit prisma` checks numbers typed by a person. It cannot show that they match the screening decisions.
- Text similarity and DOI clean-up are written once in `litreview` and once in `citations`. New code uses the versions in `common` and `citations`.
- A project's audit trail names the fields that changed, not the old values.
- Roles are declared, not authenticated.
- Claude's behaviour has not been measured, because the evaluations need a Claude sign-in.
