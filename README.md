# PhD Research Intelligence

A Claude plugin for doctoral researchers and supervisors, in any discipline. It gives Claude 34 research skills, eight discipline guides and a set of tools that compute statistics, check citations, read papers and keep research records, so that answers rest on evidence and not on memory.

## Install

In Claude Code:

```
/plugin install phd-research-intelligence --marketplace rabbani590/phd-research-intelligence
```

Then install the Python packages that the tools use, in your normal terminal (the skills also work without them; on Mac and Linux the command may be `python3`):

```
python -m pip install -r https://raw.githubusercontent.com/rabbani590/phd-research-intelligence/main/requirements.txt
```

For the Claude app, older versions, OCR and R, see [Installation](docs/INSTALLATION.md).

## Use

Ask in your own words. Claude picks the skill. If you do not know where to begin, say so: `00-start-here` asks for your field, stage and deadline and starts one step with you.

| Skill | Ask for example |
|---|---|
| 00 Start here | "I am new to my PhD and do not know where to begin" |
| 01 Topic discovery | "Help me find a feasible PhD topic on heat and outdoor workers" |
| 02 Literature review | "Set up a scoping review on remote work and burnout" |
| 03 Paper analysis | "Compare the methods and limitations of the PDFs in this folder" |
| 04 Methodology designer | "Which design answers this question, and how many people do I need?" |
| 05 Statistical analysis | "Do these three groups differ? The data is in scores.csv" |
| 06 Academic writing | "Tighten this discussion without changing my claims" |
| 07 Citation manager | "Check every DOI in my .bib file and format it in APA 7" |
| 08 Research visualization | "Draw my conceptual framework" |
| 09 Thesis development | "Do my objectives and conclusions still match?" |
| 10 Journal publication | "Is this journal genuine?" |
| 11 Viva preparation | "Examine me on my thesis" or "Challenge my paper in Defence Mode before I submit it" |
| 12 Supervisor assistant | "Prepare a supervisor review of this thesis" or "Turn these meeting notes into tracked actions" |
| 13 Knowledge graph | "Map how these papers, authors and methods are connected" |
| 14 Systematic review | "Import these RIS files and set up double screening" |
| 15 Meta-analysis | "Pool these trials and check for publication bias" |
| 16 Qualitative analysis | "Help me build a codebook from these interviews" |
| 17 Reproducibility | "Can someone else repeat my analysis?" |
| 18 Grant intelligence | "Am I eligible for this call, and is my budget right?" |
| 19 Laboratory manager | "Log today's experiment and the failed calibration" |
| 20 Presentation intelligence | "Make slides for my 15-minute conference talk" |
| 21 Research ethics | "What does my study need before ethics review? Draft the consent form" |
| 22 Data management | "Write my data management plan" or "May I share this dataset?" |
| 23 Questionnaires | "Check my survey questions and analyse the pilot" |
| 24 Peer review rehearsal | "Review my paper before I submit it" |
| 25 Patents | "Which patents are close to my idea?" |
| 26 Research software | "Review my analysis code and write tests for it" |
| 27 Simulation and modelling | "Model this process and tell me which inputs matter" |
| 28 Bibliometrics | "Map who works on this topic from my Scopus export" |
| 29 Maps and spatial analysis | "Are these cases clustered in space?" |
| 30 AI model evaluation | "Is my classifier really this good?" |
| 31 Academic career | "Write my academic CV for this post" |
| 32 Research impact | "Write my impact case from this evidence" |
| 33 Conferences and partners | "Is this conference genuine, and what is the deadline?" |
| 34 Academic translation | "Translate this chapter into German and keep the equations" |

You can also call one directly, such as `/phd-research-intelligence:07-citation-manager`. More in the [User guide](docs/USER_GUIDE.md) and on the [pages of the new skills](docs/skills/README.md).

## What makes it different from a set of prompts

- **Numbers are computed.** 17 statistical tests, 14 advanced models (mixed, survival, SEM, factor, mediation, time series, Bayesian and more) and meta-analysis, with assumption checks, effect sizes and intervals. Matching R code comes with them, and SPSS syntax with the basic tests.
- **Gaps need evidence.** Each possible research gap shows the papers and pages behind it, contrary findings, its score with the reason for every point, and what would strengthen it. Not finding papers is never treated as proof.
- **Every claim can be followed to its source.** The evidence record keeps the exact passage, what speaks against it, who confirmed it, and earlier versions. Only a named person can confirm.
- **Supervisors get a prepared review.** Thirteen areas, points by severity with quotations, and nothing is final before the supervisor decides.
- **Your work is challenged before others do it.** In Research Defence Mode, four separate AI reviewers question the methodology, evidence, statistics and conclusions. Every challenge must quote your text, and the record keeps your answers. It prepares you for human review and does not replace it.
- **Nothing goes beyond the evidence.** An impact claim is lowered when evidence is missing, a CV holds only what your record shows, and a patent search never ends in a legal opinion.
- **Private data stay private.** Before a dataset is shared, the files, the ethics approval and the licence are checked. Homes and sensitive places are masked before a map is published. The tools upload nothing.
- **The skills work together.** Eleven workflows lead through a survey, a simulation, a model study, a review or a submission, and remember what is done.
- **Decisions are kept.** Screening, coding, changed questions, dataset versions and laboratory entries stay in a history, so numbers in a report can be traced.
- **References are checked.** A DOI is compared with its registry record. If a check could not be made, it says so.
- **The method fits the field.** A historian is not asked for a sample size, and a trial is not run without one.
- **Integrity rules apply everywhere.** No invented sources, data, results, novelty or ethics approval.
- **Papers are treated as data.** Text hidden in a document that tries to instruct Claude is flagged.

## What has been tested

| Part | How |
|---|---|
| All tools | Automated tests on every push, on Windows and Linux with Python 3.10 and 3.13: see [Actions](https://github.com/rabbani590/phd-research-intelligence/actions) |
| Research tasks | 407 executable scenarios with known answers, part of those tests |
| Academic work in eight fields | 216 further scenarios, from the choice of a topic to publication: see [Academic validation](docs/ACADEMIC_VALIDATION.md) |
| Statistics | 17 tests and 12 models gave the results of R on 180 random datasets: see [Statistical methods](docs/STATISTICAL_METHODS.md) |
| Meta-analysis on real studies | Data of 13 published meta-analyses, 96 analyses, same results as R. The published results of Colditz 1994 (BCG vaccine) and Hackshaw 1997 (passive smoking) were reproduced |
| Systematic review records | Replay of a published review on forests and poverty (Cheng 2019): 7,360 search records gave 5,612 unique ones; the authors report 5,619 |
| Research Defence Mode | A made-up study with 14 planted mistakes: the four reviewers found all 14, and all their quotations were in the text |
| Generated SPSS syntax | Checked in GNU PSPP, a free program that reads the same syntax |
| Spatial statistics | Same results as PySAL and rasterio on test data. A published example of map accuracy (Olofsson 2014) was reproduced |
| Model evaluation | AUC standard errors agree with a bootstrap; leakage planted in test data was found |
| Bibliometrics | A public export of 255 Scopus records: growth, countries, citations and networks |
| Research code | Starter projects in Python, C, C++ and R were built, and their tests passed |
| Translation checks | Planted errors in numbers, citations, equations, units and terms were found; correct German and Hindi texts passed |
| Hostile files | More than 2,800 damaged files, packed bombs and equations that try to run code or freeze the computer were refused |
| Paper reading | 59 published open access articles from many publishers. On the 29 kept aside for the check: title right in 29, DOI in 27, abstract in 23 |
| Import of search results | 22 real export files from Scopus, Web of Science, PubMed, Embase, Ovid, ProQuest, EndNote and Zotero |
| Crossref, OpenAlex, PubMed, DataCite, Grants.gov, NIH RePORTER, Zotero | Real requests |
| Semantic Scholar | Simulated replies |
| Installation | Into a clean Claude Code on every push: all skills and 40 server tools found, each tool called |

Check extracted fields on the cited page before you use them. More: [acceptance report of version 3.2](docs/ACCEPTANCE_REPORT.md), [testing](docs/TESTING.md), [audit and known limits](docs/AUDIT.md), [feature matrix](docs/FEATURE_MATRIX.md), [roadmap](docs/V2_ROADMAP.md).

## Documentation

[Installation](docs/INSTALLATION.md) · [For scholars](docs/PHDSCHOLAR_GUIDE.md) · [For supervisors](docs/SUPERVISOR_GUIDE.md) · [User guide](docs/USER_GUIDE.md) · [New skills](docs/skills/README.md) · [Architecture](docs/ARCHITECTURE.md) · [Engines](docs/ENGINES.md) · [Developer guide](docs/DEVELOPER_GUIDE.md) · [API](docs/API_DOCUMENTATION.md) · [Privacy](docs/PRIVACY_POLICY.md) · [Security audit](docs/SECURITY_AUDIT.md) · [Threat model](docs/THREAT_MODEL.md) · [Research gaps](docs/RESEARCH_GAP_ENGINE.md) · [Systematic reviews](docs/SYSTEMATIC_REVIEW.md) · [Statistical methods](docs/STATISTICAL_METHODS.md) · [Qualitative analysis](docs/QUALITATIVE_ANALYSIS.md) · [Knowledge graph](docs/KNOWLEDGE_GRAPH.md) · [Reproducibility](docs/REPRODUCIBILITY.md) · [Academic integrity](docs/ACADEMIC_INTEGRITY.md) · [Contributing](docs/CONTRIBUTING.md) · [Release notes](docs/RELEASE_NOTES_3.1.md) · [Changelog](docs/CHANGELOG.md) · [Audit](docs/AUDIT.md) · [Feature matrix](docs/FEATURE_MATRIX.md) · [Roadmap](docs/V2_ROADMAP.md)

MIT licence.
