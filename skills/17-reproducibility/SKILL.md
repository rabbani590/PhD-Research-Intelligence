---
name: 17-reproducibility
description: "Repeatable analysis: data versions, environment, seeds, recorded runs, provenance of a figure. Use when results must be rerun or differ between runs. Code quality: 26. Sharing data: 22."
---

# Research reproducibility

Record what was run on what, then run it again. Only a repeat with matching outputs supports the word "reproducible".

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md`, `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` and `${CLAUDE_PLUGIN_ROOT}/core/reproducibility.md`.
2. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`. The first argument of most commands is the project folder; `.` is the current one. File paths are read from that folder.
3. Fit the effort to the study. Archival, interpretive and most qualitative work is not repeated by computation. For it, keep an audit trail with `16-qualitative-analysis` instead.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Where is the project folder, and which file is the raw data?
2. Which results matter: tables, figures or numbers in the text?
3. How is the analysis started, and may data be copied here?

Also useful, but not worth a fourth question (look it up, or assume it and say so): language and versions, and what identifies a row.

## Workflow

### 1. Look before recording

```
phd.py repro seeds analysis/
phd.py repro notebook analysis.ipynb
```

`seeds` lists scripts that use random numbers without a seed. `notebook` finds cells run out of order, errors, missing results and paths that exist on one computer only. Fix these first. Rules are in `references/seeds-and-environments.md`.

### 2. Register the data

```
phd.py repro dataset . data/raw.csv --name "survey wave 1" --note "export of 3 May"
phd.py repro dataset . data/clean.csv --parent D1 --note "exclusions in cleaning log" --snapshot
```

Only the hash, size and column names are stored, unless `--snapshot` is given. A snapshot is another copy of the data: ask first if the data describe people. Clean with `phd.py data clean`, which keeps its own log.

```
phd.py repro diff . D1 D2 --key participant_id
```

This counts rows added, removed and changed, by column. It prints values only with `--show-values`.

### 3. Record the environment

```
phd.py repro env . --lock requirements-lock.txt
phd.py repro env . --compare E3
```

### 4. Run through the recorder (researcher gate)

Read the script first, tell the researcher what it does, and run it only when they agree. A script can delete or send files.

```
phd.py repro run . --input data/clean.csv --output results/table1.csv --seed 20 -- python analysis/table1.py
phd.py repro run . --input data/clean.csv --output results/model.csv -- Rscript analysis/model.R
```

Name every file that the script reads and writes. The script gets the seed as `PHDRI_SEED` and must use it. The record holds the command, exit code, time, hashes, environment and git commit. Read `warnings`: an output "not written by this run" means that the file is older than the run.

### 5. Repeat it

```
phd.py repro check . R4
phd.py repro check . R4 --tolerance 1e-8
```

The outputs are moved away, the command runs again, the results are compared and the originals are put back. Choose the tolerance from the precision you report, before looking at the difference.

| Verdict | Say |
|---|---|
| `matched_exactly` | "A repeat on the same computer gave identical files" |
| `matched_within_tolerance` | The same, with the tolerance |
| `did_not_match` | Not reproducible yet. Work through `references/when-results-differ.md` |
| `run_failed` | The repeat stopped. Give the error |

If the command answers `inputs_changed`, the data or code moved on. Record a new run.

### 6. Log experiments run elsewhere

For work on a cluster or in another program:

```
phd.py repro log . --data @entry.json
```

Fields: `name`, `params`, `seed`, `metrics`, `inputs`, `outputs`, `note`, `run`. Metrics are stored as the researcher states them. Log failed and abandoned experiments too.

### 7. Trace and verify

```
phd.py repro trace . results/table1.csv
phd.py repro verify .
phd.py repro show .
```

`trace` walks from a result to its run, code, inputs and registered data. `open_ends` lists where the chain breaks. Run `verify` before submission: it finds recorded files that changed.

### 8. Report

```
phd.py repro report . --out reproducibility.md        # or .docx
```

Complete `templates/reproducibility-statement.md` for the thesis or paper. For a notebook that repeats one statistical test, use `phd.py stats notebook` from `05-statistical-analysis`.

## If something is missing

- **Python:** Keep the raw file read-only; keep a table with date, script, input, output and seed; write the software versions (`sessionInfo()` in R); start a clean session, run everything from top to bottom and compare the results with the ones in the text.
- **Internet:** Everything works offline.
- **Files:** Without the scripts or data, write the reproducibility statement as a list of what is missing. Do not claim a repeat.

## Outputs

**Main result:** A verdict for each result: repeated exactly, within the tolerance, not repeated, or not tried. Give this first. The rest supports it.

Reproducibility record in `.phd-research/repro.json`, dataset versions, lock file, repeat verdicts, provenance of results, and a reproducibility report and statement.

## Quality checks

- [ ] Raw data are registered and were never edited
- [ ] Every reported table and figure has a run that wrote it
- [ ] Each run names all of its inputs and outputs
- [ ] Random steps have a seed that the script really uses
- [ ] Important runs were repeated, and the verdict is quoted as given
- [ ] The report's open problems were fixed or are disclosed
- [ ] No participant data went into a snapshot, a log or a public repository without permission

## Boundaries

- Repeatable does not mean correct. For the choice of analysis: `05-statistical-analysis` and `04-methodology-designer`.
- Replication, meaning new data, is a new study.
- Never call an analysis reproducible because files are tidy, seeds are set or a report exists.
- For long-term archives, containers or clusters, involve the library's data service or research computing staff.
- `.phd-research/` holds file names and notes. It is ignored by git by default. Review it before sharing.

## Hand over

Tests, packaging and speed of code: `26-research-software-engineering`. Sharing the data: `22-research-data-management`.
