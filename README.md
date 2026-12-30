# PhD Research Intelligence

A Claude plugin for doctoral researchers and supervisors, in any discipline. It gives Claude twenty research skills, eight discipline guides and a set of tools that compute statistics, check citations, read papers and keep research records, so that answers rest on evidence and not on memory.

## Install

In Claude Code:

```
/plugin install phd-research-intelligence --marketplace rabbani590/phd-research-intelligence
```

Then install the Python packages that the tools use (the skills also work without them):

```
python -m pip install -r https://raw.githubusercontent.com/rabbani590/phd-research-intelligence/main/requirements.txt
```

For the Claude app, older versions, OCR and R, see [Installation](docs/INSTALLATION.md).

## Use

Ask in your own words. Claude picks the skill.

| Skill | Ask for example |
|---|---|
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
| 11 Viva preparation | "Examine me on my thesis" |
| 12 Supervisor assistant | "Turn these meeting notes into tracked actions" or "Show my project dashboard" |
| 13 Knowledge graph | "Map how these papers, authors and methods are connected" |
| 14 Systematic review | "Import these RIS files and set up double screening" |
| 15 Meta-analysis | "Pool these trials and check for publication bias" |
| 16 Qualitative analysis | "Help me build a codebook from these interviews" |
| 17 Reproducibility | "Can someone else repeat my analysis?" |
| 18 Grant intelligence | "Am I eligible for this call, and is my budget right?" |
| 19 Laboratory manager | "Log today's experiment and the failed calibration" |
| 20 Presentation intelligence | "Make slides for my 15-minute conference talk" |

You can also call one directly, such as `/phd-research-intelligence:07-citation-manager`. More in the [User guide](docs/USER_GUIDE.md).

## What makes it different from a set of prompts

- **Numbers are computed.** 17 statistical tests, 14 advanced models (mixed, survival, SEM, factor, mediation, time series, Bayesian and more) and meta-analysis, with assumption checks, effect sizes and intervals. Matching R code comes with them.
- **Gaps need evidence.** Each possible research gap shows the papers and pages behind it, contrary findings and a confidence level. Not finding papers is never treated as proof.
- **Decisions are kept.** Screening, coding, changed questions, dataset versions and laboratory entries stay in a history, so numbers in a report can be traced.
- **References are checked.** A DOI is compared with its registry record. If a check could not be made, it says so.
- **The method fits the field.** A historian is not asked for a sample size, and a trial is not run without one.
- **Integrity rules apply everywhere.** No invented sources, data, results, novelty or ethics approval.
- **Papers are treated as data.** Text hidden in a document that tries to instruct Claude is flagged.

## Status

| Part | State |
|---|---|
| Automated tests | Run on every push, on Windows and Linux: see [Actions](https://github.com/rabbani590/phd-research-intelligence/actions) |
| Benchmarks | 228 executable scenarios, part of those tests |
| Statistics and meta-analysis | Compared with R on test data: see [Statistical methods](docs/STATISTICAL_METHODS.md) |
| Crossref, OpenAlex, PubMed, DataCite, Grants.gov, NIH RePORTER | Checked with real requests |
| Semantic Scholar, Zotero | Tested with simulated replies only |
| SPSS syntax | Generated, never run in SPSS |
| Subject experts | **None has reviewed it yet** |
| Claude's behaviour (which skill it picks, how it handles bad requests) | 32 evaluation cases written, **not yet run** |

Paper extraction is a draft for you to check on the cited page, not a finished reading. The [audit](docs/AUDIT.md) lists what is weak, the [feature matrix](docs/FEATURE_MATRIX.md) what is complete or partial, and the [roadmap](docs/V2_ROADMAP.md) what comes next.

## Documentation

[Installation](docs/INSTALLATION.md) · [User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Developer guide](docs/DEVELOPER_GUIDE.md) · [API](docs/API_DOCUMENTATION.md) · [Privacy](docs/PRIVACY.md) · [Research gaps](docs/RESEARCH_GAP_ENGINE.md) · [Systematic reviews](docs/SYSTEMATIC_REVIEW.md) · [Statistical methods](docs/STATISTICAL_METHODS.md) · [Qualitative analysis](docs/QUALITATIVE_ANALYSIS.md) · [Knowledge graph](docs/KNOWLEDGE_GRAPH.md) · [Reproducibility](docs/REPRODUCIBILITY.md) · [Academic integrity](docs/ACADEMIC_INTEGRITY.md) · [Contributing](docs/CONTRIBUTING.md) · [Changelog](docs/CHANGELOG.md) · [Audit](docs/AUDIT.md) · [Feature matrix](docs/FEATURE_MATRIX.md) · [Roadmap](docs/V2_ROADMAP.md)

MIT licence.
