---
name: 32-research-impact-assessment
description: "Assesses and documents research impact on scholarship, society, policy, health, environment and industry: evidence matrix, indicators, dissemination and evidence-collection plan, impact report and case study, with demonstrated impact kept apart from expected impact. Use when someone asks about research impact, an impact statement, an impact case study, pathways to impact, societal or industry benefit, evidence that research was used, or metrics such as citations and Altmetric in a report."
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

## Inputs

- Outputs with DOI, and the period
- Effects seen or hoped for, and who benefits
- Documents, data, letters, web pages, with permission to use them
- The scheme and its rules: funder report, promotion, national assessment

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

## Manual fallback

Without Python: use `templates/evidence-matrix.md` and the four kinds of evidence. An effect without change and link is written with "aims to" or "is used by".

## Outputs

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
