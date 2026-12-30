# Feature matrix

State of version 2.1.0, 30 December 2026. "Tested" means automated tests with known answers. The [audit](AUDIT.md) describes the other checks and their limits.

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

## Where version 1.0 stood

Skills 13 to 20, the advanced models, contradictions, page-level gap evidence, screening history, dataset versions, the dashboard and encryption did not exist. `lit prisma` could only check typed numbers, and the project history kept the names of changed fields but not the old values.
