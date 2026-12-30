---
name: 02-literature-review
description: "Plans and carries out literature reviews: search strategies and Boolean strings, systematic, scoping and narrative reviews, inclusion and exclusion criteria, PRISMA-style screening records, deduplication, literature matrices, thematic synthesis and evidence-graded research gaps. Use when someone asks for a literature review, search strings for Scopus or PubMed, a PRISMA flow, screening help, a literature matrix, a synthesis of papers, or wants to know what the research gap is."
---

# Literature review intelligence

Produce a review whose claims can be traced to sources and whose search could be repeated by someone else.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md`, `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` and `${CLAUDE_PLUGIN_ROOT}/core/evidence-validation.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` and `guide.md` for the field's databases, methods and quality criteria.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Inputs

- Review question and purpose (thesis chapter, standalone paper, proposal section)
- Review type, if already fixed by the supervisor or journal
- Databases the user can access, languages, and time available
- Papers already collected (PDFs, `.bib`, `.ris` exports)
- Whether a second reviewer is available for screening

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

```json
{"concepts": [
   {"name": "population", "terms": ["doctoral student*", "PhD candidate*"]},
   {"name": "phenomenon", "terms": ["burnout", "exhaustion"]}],
 "databases": ["scopus", "wos", "pubmed", "ieee", "generic"], "from_year": 2018}
```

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

```json
{"identified": {"Scopus": 120, "PubMed": 80}, "other_sources": 5, "duplicates": 45, "automation_excluded": 0,
 "screened": 160, "excluded_screening": 110, "sought": 50, "not_retrieved": 3, "assessed": 47,
 "excluded_fulltext": {"wrong population": 12, "no primary data": 9}, "included_studies": 26}
```

The command checks that the numbers add up. If they do not, find the lost records. Never adjust a number to make the diagram work.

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

For a gap that the thesis will rest on, use the evidence engine. It keeps the paper, page and quotation behind every gap.

```
phd.py gap extract papers/ --out evidence.json
```

This drafts a coding sheet: aims, findings, limitations and calls for further work, each with a page. Then:

1. Correct each study against its paper, code `population`, `setting`, `method`, `theory`, `data` and `application`, and set `checked_by` to the name of the person who read it. Never enter a name for someone who did not.
2. For findings, word the relationship the same way in every study in `about`, and set `direction` to `positive`, `negative`, `none` or `mixed`.
3. Fill `expected` with the values that matter **before** looking at the counts, and `search_log` with every search.

Without PDFs, start from `${CLAUDE_PLUGIN_ROOT}/templates/project/gap-evidence.json`.

```
phd.py gap verify evidence.json --papers papers/
phd.py gap contradictions evidence.json
phd.py gap analyse evidence.json --out gaps.json
phd.py gap report gaps.json --out gap-report.md        # or .docx
phd.py gap compare gaps-before.json gaps.json
```

Kinds proposed: methodological, population, setting, theoretical, data, application and contradiction. Each gap has an `id`, the papers for and against, publication years, the grade (`unsupported`, `weak`, `moderate`, `strong`) and what holds the grade back.

4. For each gap worth keeping, run a search aimed at it and add it to `targeted_searches` with the gap's `id` and what it found. Analyse again. A gap that rests only on absence cannot rise above `weak` without this step.
5. Ask of each one: does it matter, why might it exist, and could a different word find the missing study? Drop gaps that fail.

The researcher decides which gap the thesis will address. The rules behind the grades are in `docs/RESEARCH_GAP_ENGINE.md` of the repository.

### 11. Write and verify

Structure with `templates/review-report.md`. Verify the references with `phd.py cite verify refs.bib` and match them to the text with `phd.py cite check review.docx --refs refs.bib`.

## Manual fallback

Without Python: write the strings from the database syntax table in the reference file, keep the log and matrix as spreadsheets, sort by title to find duplicates, and check these sums by hand: identified (all sources) minus duplicates and automation exclusions equals screened; screened minus excluded equals sought; sought minus not retrieved equals assessed; assessed minus full-text exclusions equals included.

## Evidence record

Give every sentence of the synthesis that states a finding an entry, with the papers for and against it. `evidence status` lists findings with only one source, and findings where nobody looked for contrary results. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## Outputs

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

- Only a few papers to read or compare: `03-paper-analysis`.
- Formatting references: `07-citation-manager`. Drawing the flow diagram: `08-research-visualization`.
- A recorded multi-reviewer review with imports, screening and conflicts: `14-systematic-review`. Pooling results: `15-meta-analysis`.
- A clinical guideline or treatment decision needs an information specialist and clinical reviewers.

## Hand over

Counts and maps of a large set of records: `28-bibliometric-analysis`. Patents as sources: `25-patent-ip-intelligence`.
