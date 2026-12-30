---
name: 01-topic-discovery
description: "Finds and shapes a PhD topic, problem statement, research questions and objectives. Use when no topic is fixed or a question is vague. Proving a gap: 02. Design: 04."
---

# Research topic discovery

Turn an interest, a problem or a vague idea into a topic the researcher can defend: worth asking, answerable, and theirs.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Once the discipline is known, read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` and `guide.md` in the same folder. Ids: `engineering-technology`, `computer-science-ai`, `medical-health`, `life-sciences`, `physical-sciences`, `management-commerce`, `social-sciences`, `arts-humanities`. For work across two fields, read both and name which one sets the standard of proof.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which field, and which area or problem interests you?
2. What do you already have: skills, data, equipment, access to people or places?
3. How much time is left, and what is fixed by a funder, supervisor or language?

Also useful, but not worth a fourth question (look it up, or assume it and say so): what was read or ruled out, and whether the idea is confidential. If it may be, do not use it as an online search term without agreement.

## Workflow

### 1. Map the starting point

Decide which entry applies, because each one needs a different first move:

| The user has | First move |
|---|---|
| A broad interest | Narrow by population, setting, period, mechanism or method |
| A practical problem | Ask what is unknown about it. A problem that only needs doing is a project, not research |
| A method or dataset | Ask what question it could answer that matters to someone |
| A finished-sounding title | Work backwards to the question it answers |

### 2. Generate candidates

Produce 5 to 8 topics using at least three different routes from `references/topic-generation.md` (contradiction, untested assumption, new context, mechanism, measurement, unheard voices, and others). For each: working title, the puzzle in one sentence, a likely approach, and what the answer would change.

Vary the approach as well as the subject. Do not make every option quantitative. For theoretical or humanities work, a topic may be an interpretation, a concept, an edition or a proof.

### 3. Look for preliminary evidence

Search before judging novelty.

```
phd.py search papers "QUERY" --source openalex --limit 25 --from-year 2018
```

Run at least two different phrasings per serious candidate, including the older or neighbouring-field name for the idea. Record database, string, date and hits. Verify any paper you will cite with `phd.py cite doi DOI`.

### 4. Assess novelty honestly

Place each candidate on the scale in `references/assessing-topics.md` (replication, extension, new context, new synthesis, new question, new theory or method). Every level can earn a PhD when it is done well. State what the search covered and grade the gap `unsupported` or `preliminary`. A topic-stage search never earns `supported`, and no grade means "novel".

Then ask the harder question: *why might this gap exist?* It could be trivial, impossible to study, already answered under another name, or unethical.

### 5. Assess feasibility

Score each candidate with `templates/feasibility-report.md`. Give a reason and a named risk for each rating. Any single "blocking" rating stops the topic until it is resolved, whatever the total. Check access and ethics first: they end more projects than ideas do.

### 6. Compare and choose (researcher gate)

Show the shortlist as a table, recommend one, say what would change the recommendation, and stop. **The researcher chooses the topic.** Do not write a full brief for all options.

### 7. Build the research brief

For the chosen topic, in this order, following `references/questions-and-objectives.md`:

1. **Problem statement**: context, what is known, what is not known, why it matters and to whom.
2. **Aim**: one sentence.
3. **Research questions**: one main and two to four sub-questions, in a form that suits the approach.
4. **Objectives**: three to five, each starting with a checkable verb and mapped to a question.
5. **Hypotheses or propositions**: only for studies that test expectations, and each with the reasoning or source it comes from. For exploratory, interpretive, historical and most theoretical studies, state "Hypotheses are not appropriate here" and why.
6. **Potential contributions**: to knowledge, method and practice, each phrased as conditional ("would show").

Check that the intended approach fits:

```
phd.py discipline fit --discipline ID --approach A --method "METHOD"
```

Approach is one of `quantitative`, `qualitative`, `mixed`, `experimental`, `computational`, `theoretical`, `interpretive`.

### 8. Test alignment

Build the alignment table: question, objective, evidence needed, method, expected output. A row with an empty cell is a design fault; fix it or tell the researcher.

## Evidence record

Record each statement that carries the case for the topic, above all 'little is known about' and 'this matters because'. Such claims start as `unverified`. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Use the templates by hand. Judge the fit of the method with the discipline pack and say that the program did not check it.
- **Internet:** Give the search strings to run. Say that no search was done, and mark every statement on the literature `UNVERIFIED - recalled, not checked`. Do not list papers from memory as evidence.
- **Files:** No files are needed. The conversation is enough to start.

## Outputs

**Main result:** A one-page research brief for the chosen topic (`templates/research-brief.md`), with a graded gap. Give this first. The rest supports it.

Fill `templates/research-brief.md`: topic shortlist, problem statement, objectives, questions, hypotheses (or why not), potential contributions, preliminary literature evidence with the search log, and the feasibility report. See `examples/worked-example.md` for the expected depth.

## Quality checks

- [ ] Each question can be answered by evidence or argument, and could turn out differently from what the researcher hopes
- [ ] No question is answerable by yes or no unless the study tests a specific claim
- [ ] Concepts, population or corpus, setting and period are bounded
- [ ] Every objective maps to a question and every question to an objective
- [ ] Question wording matches the approach ("effect of" needs a design that can support causation)
- [ ] The search log lists every string that was run, with date and hits
- [ ] No sentence says "first", "novel" or "no research exists" without the search that supports it
- [ ] Recommendations and assumptions are labelled as such

## Boundaries

- A full search or a gap that must stand up in a proposal: `02-literature-review`.
- Detailed design, sampling or sample size: `04-methodology-designer`.
- Writing the proposal: `06-academic-writing`.
- Do not promise that a topic will be accepted, funded or published.

## Hand over

A map of a field from many records: `28-bibliometric-analysis`. Whether an idea is already in patents: `25-patent-ip-intelligence`.
