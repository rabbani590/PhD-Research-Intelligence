# Supervisor Review Mode

The mode prepares a supervisor's review. It does not replace the supervisor, an examiner or a subject expert, and it approves nothing.

## The order of work

1. `supervision start DIR files…` reads the text, writes `manuscript.txt` with numbered parts, and runs the checks a program can do: numbering, sample sizes, reported statistics, wording that claims too much, references. Add `--evidence DIR` if the project has an evidence record.
2. Read `manuscript.txt` in full, part by part. For a long thesis, read in several rounds and add each reading. Only list a part in `pages_read` if you read all of it.
3. Write `reading.json` (`schemas/supervision.schema.json`) and add it. A quotation that is not in the text is refused.
4. `supervision status` shows areas without a judgement and parts nobody read. Go back to them.
5. Show the points to the supervisor. They confirm, drop or change each one, and write their own conclusion.
6. `supervision report` writes the ten parts: overview, strengths, critical concerns, methodological problems, evidence gaps, statistical issues, citation issues, revisions needed, readiness, recommended next steps.
7. When a new version comes, `supervision revise DIR files…` starts the next round. Points whose words are still there stay open.

## The 13 areas

| Area | Ask |
|---|---|
| `objectives` | Can each objective be reached and be seen to be reached? |
| `problem` | Is there a problem, for whom, and what shows it? |
| `questions` | Can the method answer them? Is each answered later? |
| `literature` | Is it argued or only listed? Is recent and opposing work there? |
| `gap` | Which search shows the gap? Does it matter? |
| `methodology` | Does the design fit the question? What else could explain the result? |
| `sampling` | Who was chosen, how, how many, and who is missing? |
| `statistics` | Right test, assumptions, effect sizes, intervals, number of tests? |
| `findings` | Do the conclusions go further than the results? |
| `limitations` | Are the real ones named, with their effect? |
| `citations` | Do the sources exist and say what is claimed? |
| `structure` | Can a reader follow one line from question to answer? |
| `readiness` | What is left before the next step? |

## Categories

| Category | Use when | Not for |
|---|---|---|
| Critical | A main conclusion does not hold, or integrity, consent or approval is in doubt | Something you would have done in another way |
| Major | An important part must be done again or argued anew | A missing reference |
| Moderate | A clear weakness that the present data and text can repair | |
| Minor | Wording, form, small gaps | |

If more than a third of the points are Critical, read them again: most theses do not fail in so many ways.

## A good point

> **Moderate, sampling.** "Students chose whether to attend the weekly sessions." The two groups may differ in motivation, which could explain the result. **Revision:** compare the groups on what was recorded at the start, and discuss self-selection in 4.2. Done when a reader finds both.

Name the words, the consequence and the repair. Judge the text and not the person. Say what is good in the same exact way: a list of praise without quotations helps nobody.

## Limits

- Knowledge of the field, of the university's rules and of what the student can still do in the time left belongs to the supervisor.
- The readiness line follows from the open points by a fixed rule. It predicts no examiner.
- If the text belongs to somebody else and is confidential, ask first whether it may be processed with an AI service.
