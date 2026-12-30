# Changelog

## [3.2.0] - 2026-12-30

The existing skills made clearer, after a test run by a user. One helper is new, `00-start-here`; no research skill was added.

**Fixed**
- An abstract in a Markdown or Word file ends at the next heading.
- References with an arXiv number and no DOI are looked up by the DOI that arXiv gives (`10.48550/arXiv.<number>`).
- `report build` and `present` no longer take the numbers of sections, chapters, figures and tables for results. Results are still refused without a source.
- A claim from a data file is asked for its test or computation, and not for a page.
- A number that the user typed in a caption is not doubled, and italics written as `*words*` reach Word.
- `claims check` reports an interpretation that judges conditions (such as A1 to A4) which its evidence does not mention.
- `thesis check` counts results chapters that are named after their subject, and reports hypotheses that get a verdict but are never stated.
- `repro seeds` sees generators that are kept in a variable, with and without a seed.
- Defence Mode, peer review and supervisor review name the section for Word and text files, which have no fixed pages.
- Gaps about the setting have the kind `setting` (before: `geographic`; old records still work), and the suggested search looks for work outside the dominant setting.
- `lit gaps` uses the same grades as `gap analyse`: `weak` (before: `preliminary`) and `moderate` (before: `supported`). It never gives `strong`.
- `discipline fit` explains why a method does not suit the approach and names better ones. A method from another field is `possible` or `mismatch`; only a method that no pack holds is `unknown_method`.
- `paper extract` finds samples that are not people, such as "48 sensor nodes".
- `journal match` and `statement check` say how many words the text has and how many are needed.
- The label `SIMULATED` (results of a model that was run) is separate from `ILLUSTRATIVE` (an invented example). Simulated results still need a source, and `claims check` reports a conclusion that hides that it rests on them. Figures take `"simulated": true`.
- `behaviour_benchmark.py` counts an expired Claude login as "not run" and not as an error with a pass rate of 0%.
- `stats notebook` holds no path of the computer that made it.

**Changed in all 34 skills**
- Descriptions are less than half as long and name the skill to use instead. Together they fit the space that Claude Code gives the list of skills (1% of a context window of 200,000 tokens) when few other skills are installed. With many others, Claude Code cuts them, so each one begins with the words that matter.
- Each skill asks at most three questions first, names one main result, and says what to do without Python, internet or files.
- Similar skills send to each other: 02/14/15/28, 06/09, 11/24/12, 05/30 and 21/22/23.
- Long tables of commands moved from `SKILL.md` to `references/`. No `SKILL.md` is longer than 165 lines.

**Measured with Claude (30 December 2026, claude-opus-5-5)**
- Skill selection, one request for each skill: 29 of 35 right in the first full round (83%), after one description had been repaired. The misses were repaired and asked again: 31, then 33 of 35 by the latest result of each request (94%). Missed requests were asked up to three times and the others once, so 94% is the best state and not an average.
- Still missed: tightening one sentence (06) and slides without a file (20). Claude answered these without a skill.
- The descriptions of 00, 03, 14, 16, 21 and 26 changed after their request had passed. The server was not running in these tests, because the package `mcp` was missing there.
- On that computer 209 skills were installed, and descriptions were cut to about 55 characters.

**Added**
- `00-start-here`: for someone who does not know where to begin. It asks for field, stage and deadline, chooses one step and hands over. A clear request goes straight to its skill.
- Reports of `defence`, `gap`, `lab`, `repro` and `qual trace` as `.docx` besides `.md`.
- 44 benchmark scenarios for figures, thesis, journals, defence and software (407 in total).

## [3.1.1] - 2026-12-30

Repairs found by a simulated study that a user ran with version 3.1.0.

**Fixed**
- `evidence coverage` counted several sentences as one when claim marks such as `[C1: data.csv, page 3]` stood between them.
- `defence status` and `defence report` name a reviewer whose challenges were all refused, so that an empty result is not read as a good one.
- The ZIP files for single skills hold fewer than 200 files (before: up to 206). The user reported that the Claude app refuses larger ones; its documentation names no number. Scripts for maintainers were left out.
- Skills 02 and 07 name the full path of a file outside their folder. A test now checks every path in all skills.
- `stats power` also accepts `paired` and `independent`, and `defence report` says which file name it needs.

## [3.1.0] - 2026-12-30

No new skill. All commands, server tools and project files of version 3.0 keep working.

**Added**
- `phd.py evidence`: evidence record, used by 13 skills through `core/evidence-record.md`.
- `phd.py supervision`: Supervisor Review Mode in skill 12.
- `phd.py quality`: evaluation of an output on eight dimensions, in skill 24.
- `phd.py pilot` and the folder `pilot/`: forms, guides, sample files and feedback report.
- Server tools `trace_research_evidence`, `prepare_supervisor_review`, `evaluate_research_output` (40 in total). None of them can confirm or decide.
- 216 academic scenarios with R reference values in `validation/`.
- `scripts/behaviour_benchmark.py` with 277 cases, and 4 more evals (56).
- `scripts/r_comparison.py`: tests and models against R on random datasets.
- `scripts/release_check.py` and GitHub jobs for coverage, security, installation and a release gate.
- Correction notices, expressions of concern and journal names in reference checks. `stats reported` recalculates Kruskal-Wallis.
- Rank tests name the method of their p-value.
- Pages: testing, academic validation, guides for supervisors and scholars, security audit, threat model, security test report, privacy policy.

**Fixed**
- Mixed models: wrong values or refusal when the first optimiser stopped at a variance of zero. Standard errors now as in lme4.
- Bayesian t-test: interval cut off for very large effects, and endless run for extreme values.
- Predictors in very large or small units were refused in regression, logistic, Cox and moderation models.
- Exact p for Spearman below 10 cases; Mann-Whitney and Wilcoxon as in R; equal differences with decimals are ties.
- Endless values, constant outcomes and perfect fits give a clear error and no empty result.
- Sample size for a correlation, now as in R's pwr.
- Size and unpacking limits for datasets, JSON and YAML; limits for huge PDF pages, growing YAML and nested JSON; R and other programs no longer receive API keys.
- An Excel file with an impossible ZIP version gave an internal error.
- `stats reported` was missing in `core/using-the-tools.md`.

**Changed**
- `docs/PRIVACY.md` is now `PRIVACY_POLICY.md`, and `docs/SECURITY_PRIVACY_REVIEW.md` is `SECURITY_AUDIT.md`.

## [3.0.0] - 2026-12-30

All commands, server tools and project files of version 2 keep working.

**Added**
- Fourteen skills: research ethics, data management, questionnaires, peer review rehearsal, patents, research software, simulation, bibliometrics, maps and spatial analysis, AI model evaluation, academic career, research impact, conferences and partners, academic translation.
- 14 command groups with 100 commands, and 17 server tools (37 in total).
- Seven workflows: survey, simulation, model and spatial studies, field mapping, invention to paper, paper to submission.
- Settings for each new skill in all eight discipline packs, and `discipline setting`.
- Links between skills: patents in the knowledge graph, citation indicators for impact, a first CV record from reference files, dataset versions in the release decision.
- 135 benchmark scenarios (363 in total) and 18 behaviour cases for Claude (52 in total).
- Reads Parquet, XML, SQLite, SQL dumps, GeoPackage, Shapefile, KML and GeoTIFF.

**Changed**
- The lifecycle workflow sends ethics to skill 21, data to skill 22 and qualitative analysis to skill 16. Data collection waits for the ethics document when people or animals are involved.
- Pillow 13 or later on Python 3.11 and later, because of security fixes.
- `USPTO_API_KEY` is passed to the server.

**Fixed**
- Citation counts and addresses in RIS files from Scopus and Lens are read.

## [2.1.0] - 2026-12-30

The number of skills stays at twenty.

**Added**
- Research Defence Mode in skill 11: separate reviewers for methodology, evidence, statistics and conclusions, `phd.py defence` for the record, and a report.
- `stats reported`: recalculates p-values, percentages and intervals written in a manuscript.
- Gap scores show the reason for every point and what would strengthen the record; `gap compare` shows what changed.
- The dashboard keeps counts between sessions and shows progress over time, research gaps and Defence Mode.
- Checks against published work: `scripts/review_replay.py` and `scripts/meta_check.py`.

**Fixed**
- Records with the same DOI but different titles are no longer removed as duplicates. Exports can hold cut-off or wrong DOIs.
- Records with the same title and year but different authors go to a person.
- Older DOIs that exports write with spaces are read in full.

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
