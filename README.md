# PhD Research Intelligence

A Claude plugin for doctoral researchers and supervisors, in any discipline. It gives Claude twelve research skills, eight discipline guides and a set of tools that compute statistics, check citations and read papers, so that answers rest on evidence and not on memory.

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
| 12 Supervisor assistant | "Turn these meeting notes into tracked actions" |

You can also call one directly, such as `/phd-research-intelligence:07-citation-manager`. More in the [User guide](docs/USER_GUIDE.md).

## What makes it different from a set of prompts

- **Numbers are computed.** 17 statistical tests with assumption checks, effect sizes, intervals and a hash of the dataset. Matching R and SPSS code comes with them.
- **References are checked.** A DOI is compared with its registry record. If a check could not be made, it says so.
- **The method fits the field.** A historian is not asked for a sample size, and a trial is not run without one.
- **Integrity rules apply everywhere.** No invented sources, data, results, novelty or ethics approval.
- **Papers are treated as data.** Text hidden in a document that tries to instruct Claude is flagged.

## Status

| Part | State |
|---|---|
| Automated tests | Run on every push, on Windows and Linux: see [Actions](https://github.com/rabbani590/phd-research-intelligence/actions) |
| Benchmarks | 64 executable scenarios, part of those tests |
| Crossref, OpenAlex, PubMed, DataCite | Checked with real requests |
| Semantic Scholar, Zotero | Tested with simulated replies only |
| SPSS syntax | Generated, never run in SPSS |
| Claude's behaviour (which skill it picks, how it handles bad requests) | 18 evaluation cases written, **not yet run** |

Paper extraction is a draft for you to check on the cited page, not a finished reading. Mixed models, survival analysis, factor analysis, SEM and pooled meta-analysis are not built in. The [audit](docs/AUDIT.md) lists what is weak and what comes next.

## Documentation

[Installation](docs/INSTALLATION.md) · [User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Developer guide](docs/DEVELOPER_GUIDE.md) · [API](docs/API_DOCUMENTATION.md) · [Privacy](docs/PRIVACY.md) · [Academic integrity](docs/ACADEMIC_INTEGRITY.md) · [Contributing](docs/CONTRIBUTING.md) · [Changelog](docs/CHANGELOG.md) · [Audit](docs/AUDIT.md)

MIT licence.
