---
name: 23-survey-questionnaire-designer
description: "Questionnaires: items, scales, pilot, content validity, survey sample, scoring. Use when a survey is written, checked or scored. Consent forms: 21. Other data files: 22."
---

# Survey and questionnaire designer

Help the researcher build a questionnaire in which every question has a purpose, can be understood in one way, and can be analysed as planned. A questionnaire is never called validated because it was written or checked here.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. In interpretive studies an interview or open questions may fit better: say so. `phd.py discipline setting <id> --skill 23` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which research questions should the survey answer?
2. Who answers, in which language and how: paper, online, telephone?
3. Is there a draft or an existing instrument?

Also useful, but not worth a fourth question (look it up, or assume it and say so): definitions of the constructs, time that people can give, and ethics status.

## Workflow

### 1. Is a questionnaire the right tool?

It suits attitudes, experiences and facts that people know and are willing to report. It suits causes, rare behaviour, sensitive acts and technical measurements poorly. If it does not fit, return to `04-methodology-designer`.

### 2. Look for an existing instrument first

Search with `02-literature-review` for instruments that measure the construct in a similar group. Record reference, licence or permission, language versions and published evidence. Never quote the items of a protected instrument from memory. A changed, shortened or translated version has to be tested again.

### 3. Map before writing

Copy `templates/questionnaire.json`. Define `questions`, then `constructs` with a definition, then `items` that name their construct or research question. An item without a purpose is removed.

### 4. Write and check

```
phd.py survey check questionnaire.json
```

It reports double questions, leading or loaded words, absolutes, vague amounts, double negatives, unbalanced or overlapping options, missing "other", wrong skips, sensitive questions placed early, constructs with too few items, and research questions without data. Read `references/writing-items.md` for the fixes. The check works on English wording. For other languages only structure and options are reliable. A flag is a question to the author, not a verdict.

### 5. Codebook and form

```
phd.py survey codebook questionnaire.json --out codebook.xlsx --collect answers.xlsx
phd.py survey form questionnaire.json --out questionnaire.docx
```

Fix the codebook before the first answer arrives. The collection file holds only headings: never fill it with example answers in the real file.

### 6. Experts and participants

- **Content validity:** ask at least three, better six or more experts to rate each item's relevance from 1 to 4. Then `phd.py survey validity ratings.json`.
- **Cognitive interviews:** ask five to ten people from the group to think aloud. This finds what no statistic finds.

Use `templates/pilot-checklist.md`.

### 7. Pilot

```
phd.py survey pilot questionnaire.json --data pilot.csv
```

It shows skipped items, floor and ceiling, and items that do not fit with the rest. With few people these figures only point to items worth discussing.

### 8. How many people

```
phd.py survey sample --margin 0.05 --response 0.4 --population 2300
phd.py stats power --design t_independent --effect 0.4
```

`sample` is for estimating a share from a random sample. Use `stats power` to compare groups. A convenience sample has no margin of error: describe who was reached instead.

### 9. Score and analyse

```
phd.py survey score questionnaire.json --data answers.csv --out scores.csv
```

Reversed items are turned round, impossible answers are listed, and construct means come with alpha and omega. Structure is tested with the `efa` and `cfa` models of `stats model` (`05-statistical-analysis`). Set rules for incomplete and careless answers before you look at the data, and report how many were removed.

## If something is missing

- **Python:** Check each item against the table in `references/writing-items.md`. Keep the map as a table with columns for research question, construct, item, type, options, code. Reverse a five-point item with 6 minus the answer.
- **Internet:** Do not quote a published scale from memory. Say where to look for it.
- **Files:** Without a draft, begin with the map of questions and constructs. Without answers, there are no scores.

## Outputs

**Main result:** One questionnaire in which every item has a purpose, with its codebook. Give this first. The rest supports it.

Questionnaire, map from questions to variables, codebook, empty collection file, pilot checklist, methods text on design and testing, scores with reliability.

## Quality checks

- [ ] Every item serves a construct, a research question or the description of the sample
- [ ] Every research question gets data
- [ ] Origin and permission are recorded for existing scales
- [ ] The introduction matches the approved consent text (`21-research-ethics-compliance`)
- [ ] The words "validated" and "reliable" appear only with the evidence and the group it comes from
- [ ] Exclusion and scoring rules are dated before data collection

## Boundaries

- **Which skill?** The questions and their scores: here. Consent and approval: `21-research-ethics-compliance`. Storage and sharing of the answers: `22-research-data-management`.
- Never invent answers, respondents, expert ratings, pilot results or a reliability value, also not "typical" ones. For a trial run of the analysis use simulated data in a separate file with SIMULATED in its name.
- Clinical, diagnostic and personnel instruments need a qualified user and usually a licence.
- Ratings from an AI are not expert ratings and are not entered in `survey validity`.
- Questions about violence, self-harm, illegal acts or trauma need the committee's agreement and a referral plan first.
