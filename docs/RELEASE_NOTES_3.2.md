# Release notes: version 3.2.0

30 December 2026

Version 3.2 adds no research skill. It makes the 34 that exist easier for Claude to choose and for researchers to use.

## What is new

- **`00-start-here`** for someone who does not know where to begin. It asks for field, stage and deadline, chooses one step and hands over. A clear request goes straight to its skill.
- **Every skill was reviewed.** Short descriptions that name the skill to use instead, at most three first questions, one main result, and what to do without Python, internet or files. [Table of all skills](SKILL_REVIEW.md)
- **Better advice on methods.** `discipline fit` explains why a method does not suit the question and names better ones.
- **Samples that are not people**, such as "48 sensor nodes", are found in papers.
- **Word files** for the reports of Defence Mode, gaps, laboratory, reproducibility and qualitative themes.
- **`SIMULATED`** marks results of a model that was run. `ILLUSTRATIVE` stays for invented examples. Simulated results still need their source.

## What was repaired

- Section numbers are no longer taken for results, and results chapters named after their subject are counted.
- References with only an arXiv number are looked up.
- Hypotheses that get a verdict but are never stated are reported.
- The full list is in the [changelog](CHANGELOG.md).

## Does Claude choose the right skill?

Measured on 30 December 2026 with claude-opus-5-5, on one computer with 209 skills installed, one request for each skill:

| | Right |
|---|---|
| First full round | 29 of 35 (83%) |
| Latest result of each request, after repairs and retries of the missed ones | 33 of 35 (94%) |

The second figure is the best state and not an average. If a skill is not chosen, call it by name, for example `/phd-research-intelligence:06-academic-writing`.

## Changed words

`lit gaps` uses the same grades as `gap analyse`: `weak` (before: `preliminary`) and `moderate` (before: `supported`). A gap about the setting is called `setting` (before: `geographic`). Scripts that look for the old words need this change. Commands and project files of version 3.1 keep working.

## Update

```
/plugin marketplace update phd-research
claude plugin update phd-research-intelligence@phd-research
```

The tools need the packages in `requirements.txt`: see [Installation](INSTALLATION.md).

What was tested and what is open: [acceptance report](ACCEPTANCE_REPORT.md).
