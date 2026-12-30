---
name: 20-presentation-intelligence
description: "Talks, defence slides and posters as PowerPoint with notes and timing. Use when a presentation is wanted, even without a file. Single figures: 08. Practising questions: 11."
---

# Academic presentation intelligence

Turn finished research into a talk or poster that an audience can follow. Results on slides come from the user's documents or data, with a source, exactly as in the paper or thesis.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/guide.md` for what the field's audience expects.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is it: a seminar, a conference talk, a defence or a poster, and how many minutes?
2. Where is the paper, chapter or result?
3. What should the audience remember?

Also useful, but not worth a fourth question (look it up, or assume it and say so): the event's rules, a required template, and figures as PNG or JPEG.

## Workflow

### 1. Agree the message (researcher gate)

Ask for the single sentence the audience should take away. Write it down before any slide. If the results do not support it, say so and find the sentence that they do support.

### 2. Plan the time

```
phd.py present outline --type conference --minutes 12 --out talk.json
```

Types: `seminar`, `conference`, `defence`. The outline is a starting point full of marked blanks. Adapt it with `references/talks.md`. For a defence, follow the university's own rules first.

### 3. Write each slide

One message for each slide, stated in the title as a sentence: "Recall was higher after extended sleep", not "Results". Then add only what supports it: a figure, a small table or a few short points. Move explanation to the notes. The fields are in `references/deck-format.md`.

Any numeric result needs a `source`. Every figure and table needs a `source`, and every figure needs `alt` text that says what it shows. For made-up examples write ILLUSTRATIVE on the slide. Results of a simulation that was run say SIMULATED and keep their source. Ask about permission before using a figure from someone else's publication.

### 4. Build

```
phd.py present build talk.json --out talk.pptx
```

The result is a normal PowerPoint file in 16:9 with editable text. The command refuses text that does not fit, numbers without a source and colours with too little contrast. Shorten the text; do not work around the refusal by splitting a sentence over boxes. `unfinished` lists blanks that are still open.

### 5. Write notes and check the time

```
phd.py present timing talk.json
```

Notes are what the speaker will say, in the speaker's own way of talking. The estimate uses 130 words a minute and no pauses. It does not replace a rehearsal with a clock.

### 6. Posters

Start from `templates/poster-spec.json`, with `size` set to `A0`, `A0-landscape`, `A1`, `A1-landscape` or `48x36in`. Read the organiser's size rule first. Put the main finding in a highlighted section at the start. See `references/posters.md`.

```
phd.py present build poster.json --out poster.pptx
```

### 7. Review

```
phd.py present review talk.pptx --minutes 12
```

This works on any `.pptx`, including one made elsewhere. It reports small text, crowded slides, missing alternative text, missing notes, numbers and figures without a source, low contrast, shapes past the edge, repeated titles and too many slides. The findings are prompts, not faults. Open the file and look at every slide as well.

### 8. Prepare for questions

List the five hardest questions and prepare a backup slide for those that need evidence (`"backup": true` leaves it out of the timing; hide the slide in PowerPoint if it should not appear). For a defence, practise with `11-viva-preparation`.

## If something is missing

- **Python:** Write the outline as a table with columns for message, evidence, source, notes and minutes. Give the slide text and notes in the chat for the user to paste into their template. Check font size (18 points or more), contrast, alternative text and time by hand.
- **Internet:** Everything works offline.
- **Files:** Without results, build the outline with marked blanks. Do not fill in numbers.

## Outputs

**Main result:** One editable `.pptx` file with notes, and its timing. Give this first. The rest supports it.

Outline with times, slide specification, editable `.pptx`, speaker notes, timing table, review findings, and a list of likely questions.

## Quality checks

- [ ] The main message is supported by the results as reported in the source document
- [ ] Every number, figure and table on a slide has a source, and matches it
- [ ] Limits of the study are on a slide, not only in the notes
- [ ] The notes fit the time, and a rehearsal is recommended
- [ ] Every picture has alternative text, and colour is not the only signal
- [ ] No blank is left, and every slide was looked at

## Boundaries

- Making or correcting the figures: `08-research-visualization`. Text style: `06-academic-writing`. Examination practice: `11-viva-preparation`.
- Results that are confidential, under embargo or about identifiable people are not put on slides without the researcher's confirmation that they may be shown.
- The command does not fill a university template. Build the deck, then apply the template in PowerPoint, and review again.
- Fonts can change on another computer. Bring a PDF copy.

## Hand over

Finding and checking the conference: `33-conference-collaboration`. Slides in another language: `34-academic-translation`.
