# Shared engines

Ten parts of the library serve all skills. They exist once in `scripts/phdri/`, and the command line and the server call the same code. Every engine raises `PhdriError` with a code, a message and a hint; the common codes are in the [API documentation](API_DOCUMENTATION.md).

| Engine | Code | Used by |
|---|---|---|
| 1 Evidence verification | `citations.py`, `sources.py`, quotation checks in `gapengine.py`, `qualitative.py`, `defence.py` | 01, 02, 03, 07, 10, 11, 16, 24, 31, 32, 33 |
| 2 Research claim ledger | `integrity.py`, `report.py` | 06, 09, 10, 12, 32 |
| 3 Knowledge graph | `kgraph.py` | 02, 13, 25, 28 |
| 4 Workflow orchestrator | `workflow.py`, `core/workflows/` | all |
| 5 Provenance | `repro.py`, `datasets.provenance` | 05, 17, 19, 22, 26, 29, 30 |
| 6 Document intelligence | `documents.py`, `papers.py`, `translate.py` | 02, 03, 09, 11, 21, 24, 34 |
| 7 Statistical validation | `stats.py`, `models.py`, `meta.py`, `reported.py`, `aieval.py` | 04, 05, 15, 23, 24, 28, 29, 30 |
| 8 Academic integrity | `integrity.py`, `career.support`, `impact.matrix` | all |
| 9 Research data governance | `rdm.release`, `rdm.risk`, `ethics.status`, `geo.mask` | 16, 21, 22, 23, 29 |
| 10 Research project memory | `project.py`, `dashboard.py`, `secure.py` | 12, 18, 31 |

## 1 Evidence verification

- **Input:** references with a DOI, quotations with file and page, or answers with a link and a day of checking.
- **Output:** `verified`, `mismatch`, `not_found`, `retracted`, `resolved` or `unverified` for references; found or not found on the page for quotations; counted or rejected, with the reason, for links.
- **Errors:** `offline`, `network_error`, `rate_limited`, `invalid_input`. A lookup that failed gives `unverified` and never "does not exist".
- **Tests:** `test_citations.py`, `test_integrations.py`, `test_gapengine.py`, `test_defence.py`, `scripts/live_check.py`.

## 2 Research claim ledger

- **Input:** `schemas/claim-ledger.schema.json`: each claim with its type (evidence, inference, assumption and so on) and its source.
- **Output:** claims without a source, wording that goes beyond the evidence, and reports in which every number leads to a claim.
- **Errors:** `invalid_input`; a report with a number that is in no claim is refused.
- **Tests:** `test_integrity.py`, `test_cli.py`.

## 3 Knowledge graph

- **Input:** reference files, coded papers, and patents from `patent records`.
- **Output:** a graph file with papers, patents, authors, institutions, topics, methods, datasets, findings and gaps. Each link names its source. Questions: neighbours, paths, themes, contradictions.
- **Errors:** `unknown_node`, `ambiguous_node`, `no_citations`, `invalid_input`.
- **Tests:** `test_kgraph.py`, `graph.yaml`, `test_cross_skill.py`.

## 4 Workflow orchestrator

- **Input:** a workflow id, the field, the approach, and whether people or animals are involved.
- **Output:** the steps that fit, those left out with the reason, and which step can start now. A step is done when its files exist. Some steps need a named person or a document.
- **Errors:** `unknown_workflow`, `prerequisite_missing`, `confirmation_required`, `artifact_required`.
- **Workflows:** lifecycle, systematic review, empirical paper, thesis finalisation, survey study, simulation study, model study, spatial study, field mapping, invention to paper, paper to submission.
- **Tests:** `test_project.py`; `test_cross_skill.py` walks through each workflow except the lifecycle from the first to the last step.

## 5 Provenance

- **Input:** datasets, scripts, seeds and commands.
- **Output:** hashes, dataset versions and differences, a run log, the computing environment, and the chain from a result back to its data.
- **Errors:** `version_lost`, `not_found`, `file_not_found`.
- **Tests:** `test_repro.py`, `repro.yaml`.

## 6 Document intelligence

- **Input:** PDF, Word, Markdown, text and images (with Tesseract).
- **Output:** text with pages, tables, figures, a draft record of a paper, or numbered segments for translation.
- **Errors:** `unsupported_type`, `corrupt_file`, `password_protected`, `ocr_unavailable`, `file_changed`, `marks_changed`.
- **Tests:** `test_documents.py`, `test_career_impact_conference_translate.py`, `scripts/extraction_check.py`.

## 7 Statistical validation

- **Input:** a dataset, a named test or model and its columns; or a manuscript with numbers.
- **Output:** the result with assumptions, effect size, interval and R code; recalculated p-values of a manuscript.
- **Errors:** `invalid_input`, `missing_dependency`, with the accepted column names.
- **Tests:** `test_stats.py`, `test_models.py`, `test_meta.py`, comparison with R in `tests/data/reference.R`.

## 8 Academic integrity

- **Input:** any text, claim, record or application.
- **Output:** flags for instructions hidden in documents, for claims of novelty or approval without evidence, and for sentences that go beyond a record.
- **Errors:** `invalid_input`. Flags are findings and not errors: a person decides.
- **Tests:** `test_integrity.py`, `career.yaml`, `impact.yaml`.

## 9 Research data governance

- **Input:** a dataset record, the files, the ethics record and the dataset versions.
- **Output:** `may_be_shared` with every reason against it. The rules cover classification, personal data, consent, material of others, licence, retention, the named person who agreed, and columns that look personal.
- **Errors:** `invalid_input`, `path_not_allowed`. A file that is missing or unreadable gives a warning in the answer.
- **Tests:** `datamanagement.yaml`, `test_ethics_data_survey.py`, `test_cross_skill.py`.

## 10 Research project memory

- **Input:** questions, methods, datasets, chapters, publications, decisions and milestones with a role (student or supervisor).
- **Output:** a record on the researcher's computer with old and new values, a report, a dashboard and an encrypted copy without private notes.
- **Errors:** `permission_denied`, `reason_required`, `record_damaged`, `wrong_passphrase`.
- **Tests:** `test_project.py`, `test_dashboard.py`, `project.yaml`.
