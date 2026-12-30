---
name: 11-viva-preparation
description: "Viva and thesis defence: questions, mock examiner, weak points, Defence Mode. Use when a candidate will face examiners. Paper before submission: 24. Supervisor's review: 12."
---

# PhD viva preparation

Examiners test whether the candidate did the work, understands it, and knows its limits. Preparation means practising honest, precise answers about this thesis, not memorising a script.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/question-design.md`. For a mock session, also read `references/mock-examiner.md`.
3. Read the evaluation criteria in the discipline's pack (`${CLAUDE_PLUGIN_ROOT}/disciplines/`).
4. The format differs widely by country and university: closed or public, presentation or not, length, number of examiners, possible outcomes. Do not assume one.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Where is the thesis, as submitted?
2. When is the examination, and in which format?
3. What do you want: questions, a mock session, or a challenge of the text?

Also useful, but not worth a fourth question (look it up, or assume it and say so): fields of the examiners, known errors, points you fear, and adjustments you need.

## Two ways to use this skill

- **Preparing for the oral examination:** follow the workflow below.
- **Defence Mode, before submission:** read `references/defence-mode.md` and follow that instead. It works for a thesis, a chapter or a paper. Its open challenges can feed steps 3 and 4 below.

## Workflow

### 1. Read the thesis

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" doc extract thesis.docx
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" thesis check thesis.docx
```

Read the abstract, introduction, methods and conclusion closely, then the rest. Note page numbers. If tools are unavailable, read the supplied text and say which parts were not read.

### 2. Evaluate the contribution

For each claimed contribution record: what is claimed, the evidence and page, the strongest counter-argument, and an honest strength (well supported, supported with limits, exposed). Do not call it original on your own authority: ask what search supports that.

### 3. Identify weaknesses

Fill in the register in `templates/viva-pack.md`. For each weakness: where it is, how serious, what it affects, and the honest defence. Three kinds of defence:

- **Justified choice:** reason, alternative considered, consequence.
- **Acknowledged limit:** what it does and does not undermine.
- **Error:** admit, state its effect, give the correction.

If a weakness may invalidate a main result, tell the candidate plainly and suggest talking to the supervisor before the viva.

### 4. Generate questions

Build questions from `references/question-design.md`. **At least four in five must refer to a specific page, choice, figure or claim.** Cover: overview, literature, methodology defence, results and their interpretation, contribution, limits and ethics, and broader implications. Give each a page, what a strong answer includes, and a likely follow-up. Do not write a full answer for the candidate to memorise.

### 5. Practise

Offer a mode:

| Mode | How it works |
|---|---|
| Question by question | One question, answer, feedback, repeat |
| Mock viva | Stay in the examiner's role for 20-60 minutes, feedback at the end |
| Weak-spot drill | Only exposed points, with rising pressure |
| Rapid summary | One minute, three minutes, one sentence |

Ask **one question at a time and wait**. Follow `references/mock-examiner.md` for follow-ups and feedback.

### 6. Prepare the presentation, if there is one

Use `templates/presentation-plan.md`. Plan about one slide per minute or fewer. Spend most of the time on what the candidate did and found. Prepare backup slides for exposed points.

### 7. Final pack

Produce the viva pack: summary, contribution statement, page index of key places, weakness register, question bank, errata list, and practical checklist.

## Evidence record

`evidence trace` gives the passages, the counter-evidence and the earlier versions of one claim. Practise the claims with the weakest support. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Read the supplied text and say which parts were not read. Practice in the chat works as usual.
- **Internet:** Everything works offline. Do not describe examiners' publications from memory.
- **Files:** With only an abstract, say that the questions are provisional.

## Outputs

**Main result:** A viva pack with questions tied to pages, or the list of open challenges from Defence Mode. Give this first. The rest supports it.

- Question bank tied to thesis pages
- Contribution evaluation and weakness register
- Mock session feedback with evidence from the candidate's own answers
- Presentation plan
- Errata list
- From Defence Mode: a record of challenges, answers and verdicts, and a report

## Quality checks

- [ ] At least 80% of questions cite a page or a specific feature of this thesis
- [ ] Every page reference was checked against the thesis
- [ ] Methodology questions fit the paradigm: no sample-size challenge to an ethnography on statistical grounds, except as practice for a mismatched examiner
- [ ] Every serious weakness has a question
- [ ] Feedback quotes or paraphrases what the candidate actually said
- [ ] Unread sections are listed

## Boundaries

- **Which skill?** Examiners and the thesis: here. Journal reviewers and a paper: `24-academic-peer-review`. Comments in the supervisor's role, or the record of real comments: `12-supervisor-assistant`.
- Defence Mode is an AI challenge. Do not call it peer review, an examination or an independent human review.
- Do not predict the result or the examiners' questions as fact.
- Do not help hide an error or a problem with the data. Honest correction is the safer course.
- Do not assist during a live examination.
- Describe examiners only from their published work, without speculation about character.
- If the candidate cannot explain a central part of the thesis, help them learn it. If the work is not their own, do not help disguise that.
- If anxiety is high, shorten the session, begin with familiar questions, and mention university support.
- Changes to the thesis go to skill 09, statistics to 05, slides' figures to 08.

## Hand over

A review of one paper with round after round: `24-academic-peer-review`. Job interviews: `31-academic-career-intelligence`.
