# Changelog

## [2.0.1] - 2026-12-30

**Improved, after checks on real files**
- Paper reading, checked on 59 published articles. On the 30 used for development, the abstract is now found in 26 of 28 (before: 10) and the DOI in 30 (before: 18). On 29 others: title 29, DOI 27, abstract 23. `scripts/extraction_check.py` repeats this.
- Words split at the end of a line in a PDF are joined again.
- Import reads Web of Science text files, EndNote desktop files, Embase CSV, and RIS or PubMed records saved as `.txt`. The year is no longer lost when an export gives a month first.
- SPSS syntax for logistic regression also runs in GNU PSPP.
- All documentation compared with the code and corrected.

## [2.0.0] - 2026-12-30

Projects, commands and server tools from version 1 keep working.

**Added**
- Eight skills: knowledge graph, systematic review, meta-analysis, qualitative analysis, reproducibility, grant intelligence, laboratory manager, presentation intelligence.
- Research gap engine with contradictions, page-level evidence and confidence levels.
- 14 advanced models, five more sample-size designs and meta-analysis, compared with R.
- Project dashboard; chapters, datasets, publications, questions, methods, conclusions and quality issues in the project record; a history of changed wording.
- Encryption for the project record and single files, and an encrypted supervisor copy without private notes.
- Nine more server tools (20 in total), 164 more benchmark scenarios (228 in total) and 14 more evaluation cases (32 in total).

**Fixed**
- CSV files with one column were split at a letter by the automatic separator guess.
- Meta-analysis did not start on Python 3.10.
- Input of the wrong shape was reported as a bug in the tool.

## [1.0.0] - 2026-12-29

First release, for Claude.

- Twelve research skills with references, templates and worked examples.
- Eight discipline packs and a check of method against approach.
- Shared rules for integrity, evidence, citations and output, and four workflows.
- Tools for documents and OCR, paper extraction, literature reviews, statistics, citations in six styles, figures, thesis checks, journal evidence, project records and reports.
- MCP server with 11 tools, and optional Crossref, OpenAlex, PubMed, Semantic Scholar, DataCite, Zotero, R and Jupyter connections.
- 64 benchmark scenarios, automated tests on Windows and Linux, live service checks, and 18 evaluation cases for Claude's behaviour.
