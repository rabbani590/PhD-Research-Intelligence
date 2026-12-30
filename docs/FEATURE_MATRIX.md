# Feature matrix

State of version 2.0.0, 30 December 2026. "Tested" means automated tests with known answers. It does not mean that a researcher or subject expert has confirmed the feature on real work; nobody has yet.

## Skills and engines

| Area | Complete and tested | Partial | Not included |
|---|---|---|---|
| 01 to 12 | All features of version 1.0 | Paper extraction is pattern-based and gives drafts | |
| Research gaps (02) | Contradictions, thin areas, repeated limitations, missing contexts, contrary evidence, confidence levels, quotation check on the page | Coding starts as a draft that a person corrects | A judgement of whether a gap is worth studying |
| 13 Knowledge graph | Papers, authors, topics, methods, datasets, findings, gaps; co-citation, coupling, co-authors, themes over time, interactive map, GEXF | Topics merge only on exact names; the map draws at most 300 nodes | Citation links from subscription databases |
| 14 Systematic review | RIS, BibTeX, PubMed, CSV and DOI import, duplicates, criteria, double screening, conflicts, extraction, PRISMA counts | Import tested on small files written for the tests; blinding holds only through the commands | Risk-of-bias tools, simultaneous editing |
| 15 Meta-analysis | Eight effect measures, fixed and random effects, heterogeneity, forest and funnel plots, bias checks, subgroups, meta-regression, sensitivity | | Multilevel, network and individual-participant data |
| 16 Qualitative | Transcripts, pseudonyms by map, coding stages, codebook versions, themes, content and narrative analysis, agreement, traced quotations | Finding names in text is tuned to English | Audio transcription |
| 17 Reproducibility | Dataset versions, environments, runs, seeds, repeat checks, provenance, notebook checks | Seed detection is pattern-based; tolerance works for CSV, TSV and JSON | Containers |
| 18 Grants | Eligibility from the call's wording, budgets, documents, deadlines, proposal check | Search covers Grants.gov, NIH RePORTER and OpenAlex awards only | Most national funders, submission |
| 19 Laboratory | Append-only notebook, protocols, equipment, samples, bookings, deviations | | Validation for GxP or 21 CFR Part 11 |
| 20 Presentations | Editable PowerPoint decks and posters, notes, timing, review | Layout checks are estimates | University templates |
| Statistics (05) | 17 tests, 14 models, sample size for 10 designs, R code | See the "not covered" column in [Statistical methods](STATISTICAL_METHODS.md) | |
| Dashboard (12) | Stage, milestones, chapters, datasets, publications, review, feedback, actions, alerts | Must be built again after a change | |
| Quality log | Issues recorded by category | Entered by people, not detected automatically | |
| Encryption | Record, single files, supervisor copy | Roles are declared, not logins | Key recovery, accounts |

## Where version 1.0 stood

Skills 13 to 20, the advanced models, contradictions, page-level gap evidence, screening history, dataset versions, the dashboard and encryption did not exist. `lit prisma` could only check typed numbers, and the project history kept the names of changed fields but not the old values.
