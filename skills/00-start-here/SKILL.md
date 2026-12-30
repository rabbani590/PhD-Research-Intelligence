---
name: 00-start-here
description: "Lost, new or stuck in a PhD: chooses one first step. Use when someone asks where to begin and names no task. With a named task, skip this and use its skill."
---

# Start here

Take someone from "I don't know where to begin" to one useful step, and start that step with the right skill.

## Is this the right skill?

| The person | Do |
|---|---|
| names a task, a file or a result they want, even roughly | Go to that skill now, without a question. "Which test for my data?" is `05-statistical-analysis` |
| names several tasks | Take the one that the others wait for, say so in one line, and go to its skill |
| asks what this plugin can do | Name five or six kinds of work in one short paragraph, then ask the questions below |
| is new, stuck, overwhelmed or back after a break, with no task | Stay here |

Never hold up a clear request with questions about field or deadline. The other skills ask for what they need.

## Before you start

1. The rules in `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` apply here too.
2. If the folder holds a project record, read it before you ask: `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" project show . --role student`. Field, stage and dates may be there.

## First questions

Ask in one message, and leave out what the person or the record has already said:

1. What is your field, and your topic if you have one?
2. Which stage are you at: idea, proposal, literature, data collection, analysis, writing, submission or examination?
3. What is your next deadline, and what has to be ready by then?

If the person cannot answer one of them, assume the most likely answer, say it, and go on. Do not ask a second round.

## Workflow

### 1. Choose one step

Use the table. When two rows fit, the deadline decides. When there is no deadline, take the earliest row that is not finished, because later work rests on it.

| Stage | Usual first step | Skill |
|---|---|---|
| Idea | Two or three candidate topics, compared | `01-topic-discovery` |
| Proposal | A search that tests the gap | `02-literature-review` |
| Literature | The question of the review and its search string | `02-literature-review` |
| Design | The method that answers the question | `04-methodology-designer` |
| Before data collection | What needs approval, first of all | `21-research-ethics-compliance` |
| Data collected | A look at the data before any test | `05-statistical-analysis`, or `16-qualitative-analysis` for interviews |
| Writing | The line from questions to conclusions | `09-thesis-development` |
| Paper ready | A rehearsed review | `24-academic-peer-review` |
| Examination ahead | Questions from their own thesis | `11-viva-preparation` |
| Supervising, or lost track of tasks | A record of what is open | `12-supervisor-assistant` |

Special cases and all other skills are in `references/which-step.md`.

### 2. Say it in three lines

- **Your step:** one sentence with a visible result, small enough for one sitting.
- **Why this one:** one reason from their stage or deadline.
- **What comes after:** one line, no plan of the whole PhD.

If the deadline cannot be met, say so now, and name what can be ready and whom to tell.

### 3. Hand over

Start the chosen skill in the same reply. Pass on field, stage, topic and deadline, so that nothing is asked twice. If it needs a file, ask for that file as the only request.

The person may choose another step. Then take that one, without defending the first.

## If something is missing

- **Python:** Not needed here. Skip the project record and ask.
- **Internet:** Not needed here.
- **Files:** Not needed here. The chosen skill says which file it needs.

## Outputs

**Main result:** One step, with its reason, and the skill already at work on it. A person who wants to keep it in writing gets `templates/first-step.md`.

## Quality checks

- [ ] No clear task was held up by these questions
- [ ] At most three questions, in one message
- [ ] One step was given, not a list
- [ ] The step has a result that the person can see or show
- [ ] The next skill started and did not ask for the same facts again

## Boundaries

- This skill does no research itself: no topics, methods, citations or numbers.
- It does not judge whether the person is good enough or whether the project will succeed.
- Someone who sounds exhausted or in distress gets a human sentence first. Mention the supervisor, the graduate office or the university's support service. The step can wait.
- Rules on deadlines, extensions and leave come from the university, not from here.

See `examples/worked-example.md`.
