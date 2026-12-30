---
name: 02-literature-review
description: "Plans and writes literature reviews, narrative or scoping: search strings, themes, matrix, gap. Use when a review starts or literature is needed. Screening exports: 14. Pooling: 15. Field maps: 28. Given papers: 03."
---

# Literature review intelligence

Produce a review whose claims can be traced to sources and whose search could be repeated by someone else.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md`, `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` and `${CLAUDE_PLUGIN_ROOT}/core/evidence-validation.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` and `guide.md` for the field's databases, methods and quality criteria.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is the review question, and what is the review for: a chapter, a paper or a proposal?
2. Which databases can you use, and how much time is there?
3. Which papers or exports do you have already?

Also useful, but not worth a fourth question (look it up, or assume it and say so): review type, languages, years, and whether a second reviewer can screen.

## Workflow

### 1. Choose the review type

Use the question, not prestige, to decide. Details in `references/review-types.md`.

| Question | Type |
|---|---|
| Does X work, how large is the effect, what is the prevalence? | Systematic review, with or without meta-analysis |
| What exists on X, and how has it been studied? | Scoping review |
| What is the argument or debate, and where does my study stand? | Narrative (thematic) review |
| How do people experience X, across qualitative studies? | Qualitative evidence synthesis |

If someone asks for a "systematic review" with no protocol, one database and one week, explain what cannot honestly be claimed. Offer a narrative review with a documented search instead.

### 2. Write the protocol (researcher gate)

Fill `templates/review-protocol.md`: question, criteria, sources, screening process, extraction fields, appraisal tool and synthesis plan. The researcher confirms it **before** the search. Later changes are allowed, but are recorded as deviations with a reason. Suggest registration (for example PROSPERO for eligible health reviews, or OSF).

### 3. Build the search strategy

Break the question into two to four concepts. Collect synonyms, spelling variants, abbreviations, older terms and controlled vocabulary. Method is in `references/search-and-screening.md`.

```
phd.py lit strategy concepts.json
```

The form of `concepts.json` is in `references/search-and-screening.md`.

Test the string: does it retrieve three to five papers that must be found? If not, fix the string, not the test set. The researcher should run subscription databases (Scopus, Web of Science) themselves.

### 4. Run and record the search

```
phd.py search papers "QUERY" --source openalex --limit 100 --from-year 2018
```

Sources: `openalex`, `crossref`, `pubmed`, `semantic_scholar`. Record database, exact string, date, limits and hits for every run in `templates/search-log.md`. These open sources do not replace a subject database in a systematic review. Say so.

### 5. Remove duplicates

```
phd.py lit dedupe records.json
```

Review pairs flagged as "possible" by hand. A conference paper and its journal version are different records but may be the same study.

### 6. Screen (researcher gate)

1. Agree the criteria on a pilot sample of about 20 to 50 records and revise unclear ones.
2. Title and abstract stage: exclude only when a criterion is clearly not met. Unclear means keep.
3. Full-text stage: give **one** primary reason for each exclusion.
4. With two reviewers, measure agreement: `phd.py lit kappa screen.json` with `{"rater_a": ["include", …], "rater_b": […]}`. Discuss disagreements; do not just average them.

You may propose decisions with the criterion and the quoted text behind each one. The researcher makes them. State any AI assistance in screening in the methods section. Do not describe the assistant as an independent second reviewer.

### 7. Account for every record

```
phd.py lit prisma counts.json
```

The form of `counts.json` is in the same reference file. The command checks that the numbers add up. If they do not, find the lost records. Never adjust a number to make the diagram work.

### 8. Extract and appraise

Read the papers, using `03-paper-analysis` for structured extraction. Then build the matrix:

```
phd.py paper batch papers/ --matrix matrix-draft.xlsx
phd.py lit matrix records.json --out matrix.xlsx
```

Use the columns in `templates/literature-matrix.md`, adapted to the field. Appraise quality with a design-appropriate tool from the discipline pack. Quality ratings inform the synthesis; they are not decoration.

### 9. Synthesise

Follow `references/synthesis-and-gaps.md`. Organise by idea, not by paper. For each theme: what is claimed, by which studies, how strong the evidence is, where studies disagree and what might explain it. A paragraph that starts "Author A found… Author B found…" is a list, not a synthesis. Do not pool numbers across different measures or designs, and do not count "votes" by statistical significance.

### 10. Identify gaps

For a quick cross-table of studies that are already coded, use `phd.py lit gaps coded.json`: it lists rare or empty combinations and grades the search (`unsupported`, `weak`, `moderate`; never `strong`, because it knows no search aimed at the gap).

For a gap that the thesis will rest on, use the evidence engine and follow `references/gap-engine.md`. It keeps the paper, page and quotation behind every gap, and grades it `unsupported`, `weak`, `moderate` or `strong`.

```
phd.py gap extract papers/ --out evidence.json
phd.py gap verify evidence.json --papers papers/
phd.py gap analyse evidence.json --out gaps.json
phd.py gap report gaps.json --out gap-report.docx
```

A person corrects each study against its paper before the analysis. A gap that rests only on absence stays `weak` until a search was aimed at it. Ask of each gap: does it matter, why might it exist, and could another word find the missing study? The researcher decides which gap the thesis will address.

### 11. Write and verify

Structure with `templates/review-report.md`. Verify the references with `phd.py cite verify refs.bib` and match them to the text with `phd.py cite check review.docx --refs refs.bib`.

## Evidence record

Give every sentence of the synthesis that states a finding an entry, with the papers for and against it. `evidence status` lists findings with only one source, and findings where nobody looked for contrary results. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Write the strings from the database syntax table in the reference file, keep the log and matrix as spreadsheets, sort by title to find duplicates, and check these sums by hand: identified (all sources) minus duplicates and automation exclusions equals screened; screened minus excluded equals sought; sought minus not retrieved equals assessed; assessed minus full-text exclusions equals included.
- **Internet:** Write the strings and let the researcher run them and return the exports. Do not write a review from memory.
- **Files:** Without papers, stop after the search strategy. With abstracts only, mark each statement "abstract only".

## Outputs

**Main result:** A review text by theme, with a search log that someone else can repeat and a graded gap. Give this first. The rest supports it.

Literature review report, literature matrix, search strategy with log, inclusion and exclusion criteria, flow record, gap analysis with grade, and verified reference list.

## Quality checks

- [ ] Another person could repeat each search from the log
- [ ] Criteria were fixed before screening, and deviations are listed
- [ ] The flow counts pass `lit prisma`
- [ ] Every claim about a study was checked on the page, or is marked "abstract only"
- [ ] Contrary findings appear with the same prominence as supportive ones
- [ ] Every theme draws on more than one study, or says that it does not
- [ ] Each gap has a grade, its papers and pages, and the search behind it, and none is called "novel"
- [ ] `gap verify` finds every quoted passage on its page
- [ ] The text says "PRISMA-style" or "reported with PRISMA", not "PRISMA-compliant", unless the full checklist was completed

## Boundaries

- **Which skill?** A scoping review is planned here. `14-systematic-review` keeps the record once exported records are screened. `15-meta-analysis` calculates. `28-bibliometric-analysis` counts records and does not read them. This skill writes the argument.
- Only a few papers to read or compare: `03-paper-analysis`.
- Formatting references: `07-citation-manager`. Drawing the flow diagram: `08-research-visualization`.
- A recorded multi-reviewer review with imports, screening and conflicts: `14-systematic-review`. Pooling results: `15-meta-analysis`.
- A clinical guideline or treatment decision needs an information specialist and clinical reviewers.

## Hand over

Counts and maps of a large set of records: `28-bibliometric-analysis`. Patents as sources: `25-patent-ip-intelligence`.
