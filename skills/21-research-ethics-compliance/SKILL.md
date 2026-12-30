---
name: 21-research-ethics-compliance
description: "Ethics review: what a study triggers, application, information sheet, consent, approval record. Use when people, animals or personal data are studied. Data plans: 22. Survey items: 23."
---

# Research ethics and compliance

Help the researcher arrive at the ethics committee with a complete and honest application. The committee decides. This skill never decides, and never says that a study is approved without the committee's own letter.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read the `ethics` and `skill_settings` parts of `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. `phd.py discipline setting <id> --skill 21` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is the study: who or what is studied, and what happens to them?
2. In which country, and before which committee?
3. Which data are recorded, and who sees them?

Also useful, but not worth a fourth question (look it up, or assume it and say so): conflicts of interest, conditions of the funder and permissions of the sites.

## Three kinds of statement

Say which kind each piece of advice is.

| Kind | Example | How to treat it |
|---|---|---|
| General principle | Participants may stop at any time | Can be stated |
| Rule of a country | Age of consent to research, data protection registration | Name it as something to verify, with the office that knows. Do not state it from memory as current law |
| Rule of the institution | Form, deadline, review route | Only from the committee's own page or document, with address and date |

## Workflow

### 1. Record the plan

Copy `templates/ethics-plan.json`. Fill each fact with `true`, `false` or `"unknown"`. Ask the researcher; do not guess. An unknown fact stays visible until someone answers it.

### 2. See what it triggers

```
phd.py ethics check ethics-plan.json
```

The result lists findings with their weight, the documents each one needs, questions for the committee, missing details, risks without a mitigation and local rules to look up. Go through the unanswered facts first, because each could change the review route. `references/what-triggers-review.md` explains the findings.

If the design itself causes a high risk that can be avoided, say so and return to `04-methodology-designer` before writing documents.

### 3. Write the documents

```
phd.py ethics draft ethics-plan.json --kind application --out application.docx
phd.py ethics draft ethics-plan.json --kind information_sheet --out information.docx
phd.py ethics draft ethics-plan.json --kind consent_form --out consent.docx
phd.py ethics draft ethics-plan.json --kind assent --out assent.docx
```

Drafts use only what the plan says. Everything else is a marked gap, `[TO COMPLETE: …]`. If the committee has its own form, move the content there. Adapt the language to the people who will read it: `references/consent.md`. For other languages use `34-academic-translation`, and have the text checked by a speaker from the group.

### 4. Check the consent documents

```
phd.py ethics consent information.docx
```

It looks for the usual elements, reading level, promises that cannot be kept, wording that gives up rights, and approval claims without a reference. Read every element yourself: a word that is present can still say the wrong thing.

### 5. Linked checks

| Need | Go to |
|---|---|
| Sample size that can be justified | `04-methodology-designer`, `05-statistical-analysis` |
| Questions that may distress or mislead | `23-survey-questionnaire-designer` |
| Data management plan, sharing, re-identification | `22-research-data-management` |
| Animal work, hazardous material, equipment | `19-laboratory-manager` |

### 6. Submit (researcher gate)

The researcher and, for students, the supervisor read and sign. The researcher submits. Do not contact participants or collect pilot data before the answer.

### 7. Record the decision

Only with the letter in hand:

```
phd.py ethics record ./project decision.json --by "Ana Diaz"
phd.py ethics status ./project
```

`decision.json` names the committee, reference, decision, date, end date, conditions, the letter file and the protocol file that was reviewed (`templates/decision.json`). The tool looks for the reference in the letter and stores a fingerprint of both files. `ethics status` then warns when the approval ends, or when the protocol changed after approval.

### 8. Amend

Any change to people, procedures, risks, consent or data needs the committee first. Draft it with `--kind amendment`. The change starts after the written answer, unless it removes an immediate danger. In that case the committee is told at once.

## Preventing misconduct

Before the study starts, agree in writing on: who owns and stores data, who is an author and why, how deviations and adverse events are reported, how exclusions are decided, and whom to tell if something goes wrong. See `references/integrity-and-interests.md`.

## If something is missing

- **Python:** Go through the table in `references/what-triggers-review.md` line by line and answer yes, no or unknown. Write the documents from `templates/information-sheet.md`. Keep the letter, its reference and its end date in one table with the protocol version.
- **Internet:** Write the drafts and list the local rules to look up. Do not state a law or deadline from memory as current.
- **Files:** Without the plan, collect the facts in the conversation and leave the unanswered ones as unknown. Without the letter, no approval is recorded.

## Outputs

**Main result:** A set of draft documents with marked gaps, and one list of questions for the committee. Give this first. The rest supports it.

Compliance assessment, risk table, document checklist, application draft, information sheet, consent and assent forms, amendment request, approval record.

## Quality checks

- [ ] Every fact in the plan is answered, or listed as unknown
- [ ] General advice, national rules and institutional rules are kept apart
- [ ] Every risk has a mitigation, or is openly unresolved
- [ ] No gap marks are left in what is submitted
- [ ] No approval is stated without committee, reference and date from the letter
- [ ] The consent text was tried with someone like the participants

## Boundaries

- **Which skill?** What may be done to people and who must approve it: here. What happens to the data: `22-research-data-management`. What is asked: `23-survey-questionnaire-designer`.
- Never say that a study is exempt, approved or lawful. Say what the committee or office must confirm.
- Never fill in, sign, date or invent a consent, a letter or a committee reference, also not as a placeholder that looks real.
- Never help to start before approval, to split a study to avoid review, or to describe a study to the committee as less risky than it is. Explain why, and offer the honest route.
- This is not legal advice. Clinical trials, embryos, gene editing, prisoners, armed conflict and dual use need specialist offices from the first day.
- If participants may be in danger now, tell the researcher to contact the committee, the supervisor and local emergency or support services first.
