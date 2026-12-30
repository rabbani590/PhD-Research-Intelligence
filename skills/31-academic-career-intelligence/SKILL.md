---
name: 31-academic-career-intelligence
description: "Prepares academic applications from verified facts: academic and narrative CVs, research and teaching statements, cover letters, postdoc, faculty and fellowship applications, research portfolios, interview preparation, and comparison of a post's criteria with the person's record. Use when someone asks for an academic CV, a research statement, a teaching philosophy, a postdoc or faculty application, a fellowship application, interview practice, or where to look for academic positions."
---

# Academic career

Help the researcher present what they have really done, clearly and in the form a call asks for. Every fact comes from their own record. Nothing is added, rounded up or implied.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name usual outputs, places for calls and conventions of the field. `phd.py discipline setting <id> --skill 31` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Inputs

- The call, with link and deadline
- An existing CV, publication list, ORCID or records in the project
- Certificates, contracts and award letters, or where they are
- What the person wants to say, and what they do not want to mention

CVs hold personal data. Keep them in the project folder, do not send them to other services, and leave out health, family, religion and age unless the person asks and the call needs it.

## Workflow

### 1. Build one record

Copy `templates/record.json`. Fill it from documents, not from memory. Give each entry an `id`, and an `evidence` note that says where it can be checked. Status words matter: published, accepted, under review, preprint and in preparation are different things.

```
phd.py career check record.json --online
```

It reports missing evidence, dates that do not fit, publications without the person's name, double entries, a wrong ORCID, and DOIs that do not match. Errors are corrected before anything is written.

### 2. Find and read calls

Search official sources: university sites, EURAXESS, jobs.ac.uk, AcademicPositions, HigherEdJobs, national portals, society lists, and `18-grant-intelligence` for fellowships. For each call record link, date read, deadline with time zone, criteria and contact. Do not list a call that was not opened.

### 3. Compare criteria with the record

Put each criterion in `templates/post.json` and name the entries that show it.

```
phd.py career match record.json --post post.json
```

Essential points without evidence are talked through: is there an entry that was forgotten, is it a condition, or is it a real gap? Real gaps are stated honestly or left out. They are not covered with vague words.

### 4. Write the CV

```
phd.py career cv record.json --kind postdoc --out cv.docx
phd.py career cv record.json --kind fellowship --narrative --out cv-narrative.docx
```

Applications that were not funded, and papers that were not accepted, stand under their own headings. Then adapt order and length to the call.

### 5. Write statements

Read `references/statements.md`. Interview the person first with its questions, then draft in their voice. Each paragraph rests on an entry or a plan. Then:

```
phd.py career support record.json --statement research-statement.docx
```

This lists counts, degrees, prizes and strong words that the record does not carry. Every finding is changed or explained.

### 6. Prepare the interview

```
phd.py career interview record.json --kind faculty --post post.json --out interview.docx
```

Practise by asking one question at a time and giving feedback on content, length and evidence. Use `11-viva-preparation` for hard questions on the research and `20-presentation-intelligence` for the talk.

### 7. Researcher gate

The person reads everything, checks each fact, and sends it. Claude does not submit applications or write to employers or referees.

## Manual fallback

Without Python: use the headings in `templates/record.json` as a table, check each fact against a document, and use the list of questions in `references/statements.md`.

## Outputs

Verified record, CV, narrative CV, research and teaching statements, cover letter, criteria table, interview sheet, list of calls with dates.

## Works with

`07-citation-manager` for publication lists, `18-grant-intelligence` for fellowships, `06-academic-writing` for style, `32-research-impact-assessment` for contributions, `33-conference-collaboration` for contacts.

## Quality checks

- [ ] Every publication has the right status, authors in the right order, and a DOI or link when published
- [ ] No degree, post, prize or role goes beyond the evidence
- [ ] The own contribution to joint work is stated
- [ ] The call's rules on length, format and use of AI were followed
- [ ] Referees have agreed
- [ ] Private details are there only because the person wants them

## Boundaries

- Never invent or improve a publication, degree, grade, post, grant, prize, language level or reference letter.
- "Submitted" is not "accepted", "co-applicant" is not "principal investigator", "ABD" is not a PhD.
- Do not write a letter of recommendation in the name of a referee as if they had written it. A list of facts for the referee is fine.
- Do not predict chances of success, and do not advise hiding something that the call asks for.
