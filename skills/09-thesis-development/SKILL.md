---
name: 09-thesis-development
description: "Whole thesis: structure, chapter plans, match of objectives and conclusions, numbering, university format. Use when work spans chapters. One section: 06. Viva: 11."
---

# Thesis development assistant

A thesis is one argument across many chapters. This skill keeps the promise made in chapter 1 and the claim made in the last chapter in agreement, with evidence between them.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/thesis-structures.md` to choose a structure, and `references/consistency-checks.md` before checking a draft.
3. Read the discipline's pack in `${CLAUDE_PLUGIN_ROOT}/disciplines/`. A history thesis and an engineering thesis do not share a skeleton.
4. The **university's current thesis regulations** override everything here.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What are the aim, objectives and questions, in their exact words?
2. Which chapters exist, and where are the files?
3. What are the university's rules and the deadline?

Also useful, but not worth a fourth question (look it up, or assume it and say so): type of thesis: monograph, article-based or practice-based.

## Workflow

### 1. Fix the spine

Complete `templates/thesis-spine.md`: problem, gap, aim, questions, method, findings, contribution. If a row is empty, that is the next piece of work, not the next chapter.

**Researcher gate:** the researcher confirms the spine. Later checks use it as the standard.

### 2. Choose the structure

Pick from `references/thesis-structures.md` and explain the choice in two sentences. Set a word budget from the university limit.

### 3. Develop a chapter

For each chapter agree on four things before drafting (`templates/chapter-plan.md`):

1. The question this chapter answers.
2. What the reader knows at the start and at the end.
3. The evidence it uses.
4. The link to the next chapter.

Then work section by section. Ask the researcher for the claim and evidence of each section, draft or edit, and return it for review. Mark gaps as `[evidence needed: …]`. Do not produce a whole chapter from a title.

### 4. Check consistency

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" thesis check ch1.docx ch2.docx ch3.docx --refs refs.bib --template my-university.yaml
```

Give all chapters in reading order: numbering and alignment need the whole thesis. The tool covers figure and table numbering, captions never mentioned, references to missing figures, citations against the list, coverage of objectives and questions, acronyms, conflicting sample sizes, mixed spelling, and leftover placeholders.

Then read for what a tool cannot see, using `references/consistency-checks.md`: whether the conclusion *answers* each question, whether a term changes meaning, whether a claim grows stronger between results and conclusion.

### 5. Apply university formatting

Copy `${CLAUDE_PLUGIN_ROOT}/templates/thesis/generic.yaml` into the project, edit it from the official regulations, and pass it with `--template`. Record the regulation's date and link in the file. Leave a rule blank when the regulations do not state it. Never assume a margin or word limit.

In Word, use heading styles, captions and cross-reference fields instead of typed numbers. In LaTeX, use `\label` and `\ref`. Typed numbers are the usual cause of numbering errors.

### 6. Report and fix

Order problems: (1) breaks the argument, (2) breaks a regulation, (3) breaks consistency, (4) polish. Suggest wording, and let the researcher accept each change. Run the check again after edits.

### 7. Before submission

Complete `templates/submission-checklist.md`. Verify references with skill 07.

**Researcher gate:** only the researcher declares the thesis final and signs the originality statement.

## Evidence record

Keep one record for the thesis. After a chapter changes, `evidence coverage` shows new sentences without support, and `evidence status` shows claims that were confirmed in an older wording. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Follow the manual procedure in `references/consistency-checks.md`.
- **Internet:** Checking works offline. Mark references as not verified, and ask for the regulations as a file.
- **Files:** Without chapters, work on the spine and the structure. With some chapters, say that numbering and alignment were checked only for these.

## Outputs

**Main result:** One list of problems in order of severity, each with its place, or one chapter plan when nothing is written yet. Give this first. The rest supports it.

- Thesis spine and alignment matrix
- Chapter plans and reviewed sections
- Consistency report, ordered by severity, with locations
- University template file
- Submission checklist

## Quality checks

- [ ] Every objective appears in method, results and conclusion, with section numbers
- [ ] No conclusion lacks a result, and no result is left unmentioned without a reason
- [ ] The same n, dates and names appear everywhere
- [ ] Each figure and table is numbered in order and mentioned in the text
- [ ] Every formatting rule cites the regulation it came from
- [ ] The report separates tool findings from judgements made by reading
- [ ] Contribution statements match the strength of the evidence

## Boundaries

- **Which skill?** Rewriting one passage belongs to `06-academic-writing`. A question that needs more than one chapter belongs here.
- Do not write the thesis for the researcher. The argument, evidence and decisions must be theirs, and many universities require AI use to be declared. Ask what the policy says.
- Do not rewrite an objective to match the results without disclosing it. If the research changed direction, explain the change in the thesis.
- For article-based theses, check copyright and co-author statements for each paper.
- Sentence-level writing is skill 06, figures 08, references 07, defence and Defence Mode before submission 11, supervisor comments 12.

## Hand over

A thesis in another language: `34-academic-translation`. Rehearsing the examination of a chapter: `24-academic-peer-review`.
