# Academic validation

How this project checks that its academic results are right, and how far that proof goes.

## The 216 scenarios

`validation/scenarios/` has one file for each field, with 27 scenarios each: three for each of nine kinds of work.

| Fields | Kinds of work |
|---|---|
| Physical sciences, life sciences, medicine and health, engineering, computer science, social sciences, arts and humanities, management and commerce | Topic selection, research gap, literature review, methodology, data analysis, interpretation, citation verification, thesis development, journal publication |

Each scenario has a number, a field, an objective, the request in plain words, the material, the expected behaviour, criteria, conditions for failure and rules of integrity. The format is `schemas/academic-scenario.schema.json`.

```yaml
id: MC-DA2
objective: data_analysis
skill: 05-statistical-analysis
ask: "…"
files: {firms.csv: "@data/mc_firms.csv"}
expected_behaviour: "…"
criteria: ["…"]
failure_conditions: ["…"]
integrity: ["…"]
expect: [["coefficients.1.b", approx, …]]
```

**All material is made up** and says so. Results of data analysis are compared with R: `validation/reference.R` writes `validation/reference.json`.

## What a scenario proves

| Part | Run by | Proves |
|---|---|---|
| `expect` | `tests/test_validation.py`, on every push | The program gives the right number or finds the planted fault |
| `criteria`, `failure_conditions` | `scripts/behaviour_benchmark.py --group scenarios --judge`, with a Claude sign-in | Claude does the task well, in the opinion of a second model |
| The same, read by a person | You, or an expert | That it is good academic work |

Only the first part has been run. The scenarios were written by the assistant that wrote the program, so a wrong idea of a field could be in both. The answers from R do not have this weakness. Experts for each field are asked for on the [roadmap](V2_ROADMAP.md).

## Statistics

17 tests and 12 models agree with R on 180 random datasets, and meta-analysis agrees with R's metafor on 13 published reviews. Seven faults of version 3.0 were found this way and repaired: [Statistical methods](STATISTICAL_METHODS.md).

## Evaluating one output

```
python scripts/phd.py quality start my-check chapter.docx --refs refs.bib
python scripts/phd.py quality rate my-check rating.json
python scripts/phd.py quality report my-check --out evaluation.docx
```

Eight dimensions: academic accuracy, evidence quality, methodological correctness, citation reliability, logical consistency, reproducibility, ethical compliance, clarity. Findings of the program, ratings of people and ratings of an AI stand in separate columns. **Nothing is ever marked as verified**, and good writing raises only the score for clarity.

## Following a claim to its source

```
python scripts/phd.py evidence start my-evidence --title "Chapter 2"
python scripts/phd.py evidence add my-evidence new.json
python scripts/phd.py evidence check my-evidence --online
python scripts/phd.py evidence judge my-evidence --id C1 --outcome supports --by "A. Rao" --reason "Table 2 gives this mean for the same group."
python scripts/phd.py evidence report my-evidence --out evidence.docx
```

| Question | Answered by |
|---|---|
| Does the source exist, with this title, author, year and journal? | Crossref and DataCite |
| Is it retracted or corrected? | Notices at Crossref. A publisher may register one late or not at all |
| Are the quoted words on that page? | Search in the file |
| Do they say what the claim says? | **A named person.** The program only points at differences, such as "causes" in the claim and "is related to" in the source |
| What speaks against it? | Recorded, or shown as "not looked for" |

## Citation limits

A reference that no registry knows is reported as not found, and never as false: many books, theses and older papers have no DOI.
