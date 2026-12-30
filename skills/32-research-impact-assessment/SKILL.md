---
name: 32-research-impact-assessment
description: "Research impact on policy, society and industry: evidence matrix, indicators, report, case study. Use when someone must show that research was used. Citations of a field: 28. Proposals: 18."
---

# Research impact

Help the researcher show what their work has changed, for whom, and how this is known. Effects that are hoped for are named as such.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name usual users, kinds of evidence and schemes of the field. `phd.py discipline setting <id> --skill 32` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Four kinds of evidence

| Kind | Question | Example |
|---|---|---|
| **Reach** | Did people meet it? | Citations, downloads, news, visitors |
| **Use** | Did someone apply it? | A guideline cites it, a firm licenses it, a teacher uses it |
| **Change** | Is something different now? | Fewer failures, a new rule, a saved cost, against a value before |
| **Link** | Does the change come from this work? | A statement by the user, a citation in the document, a comparison group |

Impact is demonstrated only with change and link, a named group that benefits, and a research output behind it.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which outputs, and which effect do you see or hope for?
2. What evidence is there: documents, data, letters, web pages?
3. For which scheme or reader, and by when?

Also useful, but not worth a fourth question (look it up, or assume it and say so): baseline values and permission to use letters.

## Workflow

### 1. Collect effects

Ask: Who does something differently because of this? How do you know? What would have happened anyway? Copy `templates/impact.json`. Write one effect in one sentence, with the area, the group and the outputs behind it. Set `claimed_as` to what the researcher believes.

### 2. Add evidence

For each piece give what it is, which kind it shows, the link or "email", and the date it was checked. For numbers give the value before (`baseline`). See `references/evidence.md`. Mark letters that may not be published.

### 3. Look at the matrix

```
phd.py impact matrix impact.json
```

The tool gives each effect the strongest state that its evidence allows: demonstrated; in use, change not shown; reached people, use not shown; expected. Claims without enough evidence are lowered and named in `claims_lowered`. They are never raised. Discuss each lowered claim: is there evidence that was not entered?

### 4. Indicators with context

Citations come from `28-bibliometric-analysis` or a database, with field, years, database and date. `phd.py impact indicators mine.ris --database Scopus --source https://www.scopus.com --exported-on 2026-01-10 --field "soil science"` counts them from an export. They show reach among scholars and not quality or benefit. Do not add up different indicators to one score.

### 5. Plan what is missing

```
phd.py impact plan impact.json --out evidence-plan.docx
```

Impact that is still possible needs a value measured now. Plan dissemination for each audience, with something they can use and not only the paper.

### 6. Write

```
phd.py impact report impact.json --kind societal --out societal.docx
phd.py impact report impact.json --kind case-study --out case-study.docx
```

Kinds: `impact`, `academic`, `societal`, `industry`, `policy`, `case-study`. Headings follow the state of the evidence. Read `references/case-studies.md`, then shape the text with the researcher without changing the state.

### 7. Researcher gate

The researcher confirms each effect, asks partners for permission, and decides what is sent.

## If something is missing

- **Python:** Use `templates/evidence-matrix.md` and the four kinds of evidence. An effect without change and link is written with "aims to" or "is used by".
- **Internet:** Links stay unchecked, so mark them. Do not give citation counts from memory.
- **Files:** Without evidence, call every effect expected and write the evidence plan.

## Outputs

**Main result:** One table of effects, each marked demonstrated, in use, reached or expected, and the text built on it. Give this first. The rest supports it.

Evidence matrix, indicator table, evidence and dissemination plan, impact report, societal, industry or policy report, case study.

## Works with

`28-bibliometric-analysis` for citations, `10-journal-publication` for outlets, `18-grant-intelligence` for pathways in proposals, `25-patent-ip-intelligence` for licences, `21-research-ethics-compliance` for quotes and data on people.

## Quality checks

- [ ] Every effect names who benefits
- [ ] Demonstrated effects have change and link, both with source and date
- [ ] Numbers have a value before or a comparison
- [ ] Other possible causes are named
- [ ] Citations, downloads and news are called reach
- [ ] Partners agreed to be named
- [ ] Negative and unintended effects were asked about

## Boundaries

- Never invent a user, a quote, a figure or a letter, and never write a testimonial for someone to sign as their own finding.
- Do not turn "could" into "has". Expected effects are fine when they are called expected.
- Impact is no measure of the worth of basic research. Say so when a scheme allows it.
- Assessment of persons follows DORA. Indicators do not replace reading.
