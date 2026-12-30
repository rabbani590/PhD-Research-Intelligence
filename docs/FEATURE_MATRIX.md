# Feature matrix

State of version 3.2.0, 30 December 2026. "Tested" means automated tests with known answers. The [audit](AUDIT.md) describes the other checks and their limits.

## Skills and engines

| Area | Complete and tested | Partial | Not included |
|---|---|---|---|
| 01 to 12 | All features of version 1.0 | Paper extraction is pattern-based and gives drafts; results on published papers are in the [audit](AUDIT.md) | |
| Research gaps (02) | Contradictions, thin areas, repeated limitations, missing contexts, contrary evidence, confidence levels with score and reasons, comparison over time, quotation check on the page | Coding starts as a draft that a person corrects | A judgement of whether a gap is worth studying |
| Research Defence Mode (11) | Four reviewer agents, leads from automatic checks, quotations and missing items checked against the text, answers, verdicts, new versions, report | Finding real weaknesses depends on Claude; tried on one made-up study | Peer review |
| 13 Knowledge graph | Papers, authors, topics, methods, datasets, findings, gaps; co-citation, coupling, co-authors, themes over time, interactive map, GEXF | Topics merge only on exact names; the map draws at most 300 nodes | Citation links from subscription databases |
| 14 Systematic review | RIS, BibTeX, PubMed, Web of Science, CSV and DOI import, duplicates, criteria, double screening, conflicts, extraction, PRISMA counts | Blinding holds only through the commands | Risk-of-bias tools, simultaneous editing |
| 15 Meta-analysis | Eight effect measures, fixed and random effects, heterogeneity, forest and funnel plots, bias checks, subgroups, meta-regression, sensitivity | | Multilevel, network and individual-participant data |
| 16 Qualitative | Transcripts, pseudonyms by map, coding stages, codebook versions, themes, content and narrative analysis, agreement, traced quotations | Finding names in text is tuned to English | Audio transcription |
| 17 Reproducibility | Dataset versions, environments, runs, seeds, repeat checks, provenance, notebook checks | Seed detection is pattern-based; tolerance works for CSV, TSV and JSON | Containers |
| 18 Grants | Eligibility from the call's wording, budgets, documents, deadlines, proposal check | Search covers Grants.gov, NIH RePORTER and OpenAlex awards only | Most national funders, submission |
| 19 Laboratory | Append-only notebook, protocols, equipment, samples, bookings, deviations | | Validation for GxP or 21 CFR Part 11 |
| 20 Presentations | Editable PowerPoint decks and posters, notes, timing, review | Layout checks are estimates | University templates |
| Statistics (05) | 17 tests, 14 models, sample size for 10 designs, R code, check of numbers written in a manuscript | See the "not covered" column in [Statistical methods](STATISTICAL_METHODS.md) | |
| Dashboard (12) | Progress over time, stage, milestones, chapters, datasets, publications, review, gaps, Defence Mode, feedback, actions, alerts | Must be built again after a change | |
| Quality log | Issues recorded by category | Entered by people, not detected automatically | |
| Encryption | Record, single files, supervisor copy | Roles are declared, not logins | Key recovery, accounts |

| 21 Ethics | Triggers, drafts, consent check, approval record | Questions are general and not those of one country | Approval, legal advice |
| 22 Data management | Dictionary, quality, risk, protected copies, metadata, FAIR, plan, release decision | Personal data are found by name and pattern | Upload to repositories |
| 23 Questionnaires | Wording, codebook, form, content validity, pilot, scores, sample | Wording checks for English | Hosting a survey |
| 24 Peer review | Four reviewers, quotations checked, rounds, readiness, report | Depends on Claude, as Defence Mode does | Real peer review |
| 25 Patents | Search strings, landscape, families, claims, comparison, disclosure, graph records | Live search only for US applications, with a key | Legal opinions |
| 26 Software | Code review, tests, benchmarks, starter projects in six languages | Findings are pattern-based outside Python | Isolation of the code that you run |
| 27 Simulation | Equations, maps, sensitivity, uncertainty, calibration, validation, grid convergence, scripts | FEA and CFD are planned and checked only | Solving FEA or CFD |
| 28 Bibliometrics | Import, overview, laws, five networks, themes, OpenAlex | Author names are joined by initial | Author disambiguation |
| 29 Maps | Formats, reference systems, masks, statistics, rasters, accuracy, maps | Up to 5,000 features for weights | Routing, 3D |
| 30 AI evaluation | Leakage, splits, nested validation, scores, calibration, groups, explanations, report | Training of scikit-learn models only; SHAP is optional | Deep-learning training |
| 31 Career | Record, CV, letter check, criteria, interview | Compares counts, degrees, prizes, strong words | Predicting success, applying |
| 32 Impact | Evidence matrix, indicators, plan, reports | A person checks the sources | Scores of researchers |
| 33 Conferences | Evidence, shortlist, checklist, partners, proposal | Calls come from Claude's web search | A complete list of conferences |
| 34 Translation | Protected parts, Word files, terms, comparison, bilingual text, nine languages | Meaning needs a reader | Certified translation |

## Versions compared

| | 1.0 | 2.1 | 3.0 | 3.2 |
|---|---|---|---|---|
| Skills | 12 | 20 | 34 | 35 |
| Command groups | 15 | 27 | 41 | 45 |
| Commands | 46 | 163 | 263 | 290 |
| Server tools | 11 | 20 | 37 | 40 |
| Workflows | 4 | 4 | 11 | 11 |
| Reviewer agents | 0 | 4 | 6 | 6 |
| Benchmark scenarios | 64 | 228 | 363 | 407 |
| Automated tests, scenarios included | 267 | 689 | see [readiness report](V3_READINESS.md) | see [readiness report](V3_READINESS.md) |
| Academic scenarios | 0 | 0 | 0 | 216 |
| Behaviour cases for Claude | 18 | 34 | 52 | 57 |

## Where version 1.0 stood

Skills 13 to 20, the advanced models, contradictions, page-level gap evidence, screening history, dataset versions, the dashboard and encryption did not exist. `lit prisma` could only check typed numbers, and the project history kept the names of changed fields but not the old values.
