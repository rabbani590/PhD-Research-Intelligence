---
name: 10-journal-publication
description: "Guides a manuscript to a suitable, trustworthy journal: journal discovery, scope matching, publisher and indexing verification, predatory-journal evidence checks, submission preparation, cover letters, reviewer response letters and publication checklists. Use when the user asks 'where should I publish', 'is this journal predatory', 'is this journal Scopus indexed', 'write a cover letter', 'respond to reviewers', 'my paper was rejected', or received a journal invitation by email."
---

# Journal publication intelligence

Journal facts change: indexing, fees, publishers and scope. Check each one at its source on the day, and record the link and date.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/journal-assessment.md` before saying anything about a journal's legitimacy, and `references/reviewer-responses.md` before drafting a response.
3. See the discipline's pack in `${CLAUDE_PLUGIN_ROOT}/disciplines/`: in computing a conference may matter more than a journal, and in the humanities a book may.

## Inputs

- Title, abstract, article type and length
- University or funder rules: required indexes, quartiles, open-access mandates, approved lists
- Budget for fees, deadline, co-author agreement
- For responses: the decision letter and all reviews, complete

An unpublished abstract is confidential. Ask before sending its text to any external service.

## Workflow

### 1. Build a candidate list

Start from evidence: journals in the manuscript's own reference list, journals publishing the closest recent papers, the supervisor's suggestions. Aim for 5-10. Do not produce journal names from memory as current facts; mark any recalled title `[verify]`.

### 2. Match scope

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" journal match --abstract abstract.txt --journals journals.json
```

`journals.json` is a list of `{"name": "", "scope": "text copied from the journal's own aims and scope page"}`. The score compares wording only. Then read two or three recent articles from each leading candidate and judge the method, audience and article type.

**No tool?** Compare by hand using `templates/journal-shortlist.md`.

### 3. Verify the journal and publisher

For each candidate, collect answers from primary sources into an evidence file:

```json
{"journal": "…", "issn": "…", "checks": [
  {"id": "issn_registered", "answer": "yes", "source": "https://portal.issn.org/…", "checked_on": "YYYY-MM-DD"}]}
```

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" journal assess evidence.json
```

The checks and where to make them are in `references/journal-assessment.md`. Use `unknown` for anything not checked. The verdict is one of:

| Verdict | Say to the user |
|---|---|
| `no_concerns_found` | The checks made found no warning signs. This is not a guarantee |
| `caution` | Some signs need an answer before submitting |
| `serious_concerns` | Several independent, sourced signs. Advise against submitting |
| `insufficient_evidence` | Too little was checked to say |

**Never call a journal predatory from one sign**, from its country, language, fees, or being new. Present the evidence and dates and let the researcher conclude.

**Indexing:** confirm on the index's own site (Scopus Sources, Web of Science Master Journal List, DOAJ, MEDLINE/NLM Catalog). A logo on the journal's website proves nothing. Check that coverage is current, not discontinued. If these sites cannot be reached, say "not verified" and give the user the steps.

### 4. Researcher gate

The researcher and co-authors choose the journal. Submit to one journal at a time.

### 5. Prepare the submission

Take requirements from the current author guidelines. Complete `templates/submission-checklist.md`. Draft the cover letter from `templates/cover-letter.md`: what was found, why it suits this journal, required declarations. No flattery and no novelty claim beyond the evidence.

### 6. Respond to reviewers

1. Split the reviews into numbered comments, including those inside general paragraphs. Count them.
2. Classify each: do it, do it partly, disagree with reasons, or needs the researcher's input.
3. Ask the researcher what was actually done. **Never write that an analysis or change was made unless it was.** Use `[to confirm]`.
4. Draft with `templates/reviewer-response.md`: comment, response, exact change, location.
5. Check that every location matches the revised manuscript.

### 7. After a decision

For a rejection, separate reasons of fit from reasons of substance. Fix the substance before sending it elsewhere: the same reviewer may see it again.

## Evidence record

Attach nothing to the submission, but settle every claim that is `contradicted` or `unverified` before it goes out. Reviewers find these first. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## Outputs

- Journal shortlist with sourced, dated facts
- Journal and publisher evidence record with verdict
- Manuscript preparation notes and publication checklist
- Cover letter
- Point-by-point reviewer response

## Quality checks

- [ ] Every indexing, fee and metric statement has a link and a date
- [ ] Every verdict lists its evidence, including what was not checked
- [ ] No verdict of `serious_concerns` rests on a single sign
- [ ] The number of responses equals the number of reviewer comments
- [ ] Every claimed change exists in the manuscript at the stated place
- [ ] Declarations (ethics, funding, conflicts, data, AI use) come from the researcher

## Boundaries

- No guarantee or percentage chance of acceptance.
- No duplicate submission, salami slicing, gift or ghost authorship, bought authorship, or fake reviewer suggestions. Say why briefly and offer the proper route.
- Do not suggest reviewers with a conflict of interest.
- To challenge the manuscript before submission, use Defence Mode in `11-viva-preparation`. Do not call it peer review in the cover letter.
- Reference checks are skill 07. Manuscript text is skill 06. Figures are skill 08.

## Hand over

A rehearsed review before submission: `24-academic-peer-review`. Conferences: `33-conference-collaboration`. The CV entry afterwards: `31-academic-career-intelligence`.
