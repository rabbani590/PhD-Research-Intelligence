---
name: 33-conference-collaboration
description: "Conferences and partners: finding and checking events, submission, networking, collaborators. Use when an event or partner is sought. Journals: 10. Slides: 20. Jobs: 31."
---

# Conferences and collaboration

Help the researcher choose honest events, meet deadlines and find people to work with. Dates, fees and organisers come from the official page of this year's edition and never from memory.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. In some fields the conference paper is the main publication, in others it is only a talk. `phd.py discipline setting <id> --skill 33` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is the abstract or topic, and how far is the work?
2. What do you want: feedback, publication, contacts or partners?
3. What limits apply: money, visa, dates, online or in person, university lists?

Also useful, but not worth a fourth question (look it up, or assume it and say so): for partners, your own papers and the skill or data that is missing. An unpublished abstract is confidential: search with general words.

## Workflow

### 1. Find calls

Ask the supervisor and look where the papers in the reference list were presented. Search society calendars, publisher pages of proceedings, and open lists of calls. Lists are a hint: open the official page of each event.

Record each one in `templates/conferences.json`: name with edition, organiser, scope copied from the call, dates, time zone, fee, `source` and `checked_on`. An entry without link and date is not used for planning.

### 2. Check that it is genuine

Answer the checks in `references/legitimacy.md` with a link and date for each, then:

```
phd.py conference assess conferences.json --name "Example Conference 2027"
```

The verdict is `no_concerns_found`, `caution`, `serious_concerns` or `insufficient_evidence`. Never condemn an event because of one sign, its country, or because it is new. Never call it safe without evidence.

### 3. Make the shortlist

```
phd.py conference shortlist conferences.json --abstract abstract.txt --out shortlist.docx
```

It sorts by open deadlines, evidence and words shared with the scope, and warns about old checks, dates that contradict each other and missing time zones. This is not a ranking of quality. Three to five entries are enough. The researcher and co-authors choose.

### 4. Prepare the submission

```
phd.py conference checklist conferences.json --name "Example Conference 2027" --out checklist.docx
```

Steps are counted back from the deadline. Before submission: agreement of all authors, no second submission elsewhere, rules on AI use, and the patent question (`25-patent-ip-intelligence`), because an abstract can be a public disclosure. Write with `06-academic-writing`, and prepare the talk or poster with `20-presentation-intelligence`.

### 5. Plan the meeting

Use `templates/networking-plan.md`. Choose five people, read one paper of each, and write one real question. A short message before the event works better than a business card after it. Follow up within a week.

### 6. Find partners

```
phd.py conference partners records.csv --mine my-papers.ris --me "Rao, Anika"
```

From exported records it lists authors who share topics and references with your work, with recent activity, and marks people you already publish with. The order is no judgement of quality. Open the profile, check that it is the right person, and read two papers before you suggest anyone. See `references/collaboration.md`.

### 7. Propose

```
phd.py conference proposal partnership.json --out proposal.docx
```

The draft has a small first step, and a list of what to agree before work begins: authorship, data, ethics, patents, security rules, how to stop. The researcher sends it. Claude does not contact anyone.

## If something is missing

- **Python:** Use the checks as a table, count back dates in a calendar, and keep the shortlist in a spreadsheet with link and date for each entry.
- **Internet:** Do not name events, dates or fees from memory. Give the search steps and use the checklist on pages that the person brings.
- **Files:** A topic in a few sentences is enough. Partner search needs exported records.

## Outputs

**Main result:** A shortlist of three to five events or partners, each with link, date checked and reason. Give this first. The rest supports it.

Conference shortlist, legitimacy record, submission checklist, networking plan, partner list, partnership proposal.

## Works with

`10-journal-publication` when the paper will become an article, `13-knowledge-graph` and `28-bibliometric-analysis` for maps of people, `31-academic-career-intelligence` for job aims, `18-grant-intelligence` for joint calls.

## Quality checks

- [ ] Each date, fee and organiser was read on the official page of this edition, and the day is noted
- [ ] The time zone of the deadline is known
- [ ] The legitimacy check has links
- [ ] All authors agreed to submit and to who presents
- [ ] The people suggested are the right persons, with topic and recent work read
- [ ] Reviewers or editors of current papers are not contacted about them

## Boundaries

- Never invent a conference, date, fee, organiser or person. Without web access, say what was not checked and give the search steps.
- Do not collect private contact details, and do not write mass messages.
- Say what is known about conflicts of interest and rules on work with certain countries, and refer to the research office.
- Submitting, registering and paying are done by the researcher.
