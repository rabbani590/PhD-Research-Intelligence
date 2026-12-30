---
name: 24-academic-peer-review
description: "Rehearses journal peer review before submission with four separate reviewers for methodology and ethics, literature and originality, statistics, and writing and figures, then gives an editorial summary, major and minor revision checklists and a readiness level. Use when someone asks for a peer review or mock review of a manuscript, reviewer comments before submission, whether a paper is ready to submit, or help to write a fair review as an invited referee."
---

# Academic peer review

Show the author what careful reviewers could ask before real ones do. The result is a rehearsal by an AI. It is never a journal's decision, and never replaces independent experts.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`: `evaluation_criteria`, `do_not_impose` and `skill_settings`. `phd.py discipline setting <id> --skill 24` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Which mode?

| Request | Use |
|---|---|
| "Review my paper before I submit" | This workflow |
| "Challenge my thesis before the viva" | Defence Mode in `11-viva-preparation` |
| "I was invited to review a paper for a journal" | `references/reviewing-for-a-journal.md` first. A manuscript under review is confidential, and many journals forbid giving it to an AI |
| "The journal's reviewers wrote this. Help me answer" | `10-journal-publication` |

## Inputs

- The author's own manuscript, .docx, .pdf or .md, with tables
- Reference list as .bib or .json, if there is one
- Target journal and article type, with its author guidelines
- Data and code, if results should be recalculated

## Workflow

### 1. Prepare

```
phd.py peer start ./review paper.docx --title "Short title" --refs refs.bib
```

The folder holds the text of an unpublished paper. Keep it private. The result gives the path of `manuscript.txt` and leads for each reviewer: statistics that do not add up, claims of being first, citations without a reference, figures that are never mentioned, statements that were not found.

### 2. Four reviews, apart

| Reviewer | Looks at | Agent |
|---|---|---|
| 1 | Methodology and ethics | `phd-research-intelligence:methodology-reviewer` |
| 2 | Literature, citations, originality | `phd-research-intelligence:literature-reviewer` |
| 3 | Statistics and results | `phd-research-intelligence:statistics-reviewer` |
| 4 | Writing, figures, publication quality | `phd-research-intelligence:presentation-reviewer` |

Give each only the path of `manuscript.txt`, its own leads, the discipline, the approach and the article type. Do not pass on the author's hopes, the other reports or your opinion.

Without agents, read the files in `${CLAUDE_PLUGIN_ROOT}/agents/` one after the other. Finish and save one review before you open the next, and set `"separate_context": false`.

Save each reply unchanged:

```
phd.py peer add ./review methodology.json
```

A point is refused if its quotation is not in the manuscript, or if something called missing is there. Give it back to its reviewer once with the reason.

### 3. Verify what a reader cannot see

- References: `phd.py cite verify refs.bib` (`07-citation-manager`). A reference that could not be checked is not a false one.
- Reported statistics: `phd.py stats reported paper.docx`. With the data: recalculate (`05-statistical-analysis`).
- A cited source that carries a main claim: read it (`03-paper-analysis`).
- Ethics statements against the record: `phd.py ethics status ./project` (`21-research-ethics-compliance`).

### 3b. Evaluate the output on eight dimensions

For a check of any research text, also one that Claude wrote, run `phd.py quality start ./quality text.docx --refs refs.bib`. It covers academic accuracy, evidence, method, citations, logic, reproducibility, ethics and clarity. Add ratings with `quality rate`, under the reader's own role; yours is `ai`. Clear writing never raises any score but clarity, and nothing is called verified.

### 4. Editorial summary

```
phd.py peer assess ./review
phd.py peer report ./review --out review.docx
```

The readiness level follows a fixed rule: an open critical point means not ready, an open major point means major revision first, only minor points mean minor changes first. The review is incomplete until all four reviewers have reported and every page was read. Present the most serious points first and those raised by several reviewers together.

### 5. Answer and revise (author gate)

The author decides on each point: defend, revise or accept a limit.

```
phd.py peer answer ./review --id D3 --how revise --text "I will report the exact p-value and the interval on page 7." --by "Ana Diaz"
phd.py peer revise ./review paper-v2.docx
phd.py peer judge ./review --id D3 --outcome resolved --reason "Page 7 now gives the interval and the exact value." --by "statistics reviewer"
```

A promised change can be judged only on the new version. If you are not sure, the point stands.

## Judging fairly

- Judge the work by its own tradition. Do not ask an ethnography for a power calculation, or a proof for a control group.
- Separate what must change for the conclusions to stand from what you would have done differently.
- Every point says what would settle it.
- Unusual topics, null results, small fields and non-native English are not weaknesses.

## Manual fallback

Without Python: use `templates/review-form.md` four times, each in a fresh conversation. Look up every quotation in the manuscript yourself before you pass it on.

## Evidence record

If the authors kept an evidence record, give its folder to the review. Claims that are open there are the first place to look. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## Outputs

Reports of reviewers 1 to 4, consolidated editorial assessment, major and minor revision checklists, readiness level with its rule.

## Quality checks

- [ ] All four reviewers reported, or the gap is named
- [ ] Every point quotes the text or names what is missing
- [ ] Verified, unverified and false are kept apart for references
- [ ] Strengths come from the text and are not politeness
- [ ] The document says that it is a rehearsal by an AI
- [ ] No chance of acceptance and no journal decision is stated

## Boundaries

- Never write "accepted", "rejected" or "reviewed by" as if a journal had decided, and never produce a review that claims to come from a human expert or a named journal.
- Never help to submit an AI text as an independent review, or to suggest a false reviewer.
- Do not accuse anyone of misconduct. Describe what was found, and what the journal or institution should check.
- Reviewers from the same model can share a blind spot. Ask the author to have a colleague read the paper too.
