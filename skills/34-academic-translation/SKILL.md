---
name: 34-academic-translation
description: "Translates and checks academic text (Hindi, Telugu, Arabic, Chinese and five more), keeping equations, citations and numbers. Use when a second language is involved. English only: 06."
---

# Academic translation

Translate so that a specialist reading the result learns the same as from the source: no more, no less. Numbers, equations, citations and doubts are kept. Unclear places are marked and asked about.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name term sources and conventions of the field. `phd.py discipline setting <id> --skill 34` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

Languages with checks: English `en`, Hindi `hi`, Telugu `te`, Arabic `ar`, French `fr`, German `de`, Spanish `es`, Chinese `zh`, Japanese `ja`. Other languages can be translated, and then the checks do not cover them.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Where is the text, and into which language and variety?
2. What is it for: thesis, journal, participants or own reading?
3. May the text be processed here, and is there a glossary?

Also useful, but not worth a fourth question (look it up, or assume it and say so): style guide and earlier translations. A published translation of someone else's text needs permission from the holder of the rights.

## Workflow

### 1. Prepare the terms

```
phd.py translate terms chapter.md --out glossary.csv
```

This lists candidate terms and abbreviations of an English source. Find the target term in a published source of the field, such as a textbook, a standard or a national term commission, and write that source in `note`. Where two terms compete, give both and ask. Set `status` to agreed only when the researcher or a specialist has confirmed it. See `references/terms-and-languages.md`.

### 2. Protect what must not change

```
phd.py translate protect chapter.md --out chapter.marked.md
```

Equations, citations, links, code and statistics become marks such as ⟦12⟧. For Word files:

```
phd.py translate pull chapter.docx --out segments.json
```

Text comes out as segments, while pictures, tables and layout stay in the file. Paragraphs with equations, fields or notes are listed for work by hand in Word.

### 3. Translate

Work paragraph by paragraph. Keep the order and number of paragraphs. For each passage:

- Keep the strength of statements: "may", "suggests", "was associated with" do not become "shows" or "causes".
- Keep negation, comparison and quantity words exactly.
- Use the glossary term every time. Do not vary for style.
- Leave names, species, genes, chemical formulas and software names as they are.
- Keep direct quotes in the original with a translation, or follow the guide. Never translate a quote back into its original language: find the original.
- Where the source is ambiguous or seems wrong, translate what is there and add a note `[CHECK: …]`. Do not repair the author's facts.

### 4. Put the pieces back

```
phd.py translate restore chapter.de.marked.md --key chapter.marked.md.key.json --out chapter.de.md
phd.py translate push chapter.docx --segments segments.json --to de --out chapter.de.docx
```

Both stop when a mark was lost or the file has changed.

### 5. Compare

```
phd.py translate check chapter.md chapter.de.md --from en --to de --glossary glossary.csv --out quality.docx
```

It lists equations, citations, numbers, units, statistics, headings, tables, terms and paragraphs that differ. Correct them or explain each one. Then read the whole translation once without the source, and once against it for meaning, negation and hedging. The check compares forms. It cannot judge meaning.

### 6. Bilingual abstract

```
phd.py translate bilingual abstract.md abstract.hi.md --to hi --out abstract-bilingual.docx
```

Check the word limit in the target language and the required keywords.

### 7. Reader gate

A person who knows both the language and the field reads the translation before it is submitted, printed or given to participants. Name what they should look at. Disclose AI translation as the university or journal asks.

## If something is missing

- **Python:** Keep the text in a two-column table, count paragraphs, equations and citations in both, and compare every number by eye. Use `templates/review-sheet.md`.
- **Internet:** Translation works offline. Mark terms without a checked source in the glossary.
- **Files:** Work from pasted text.

## Outputs

**Main result:** One translated text with the list of doubtful places for a reader who knows language and field. Give this first. The rest supports it.

Translated document, bilingual abstract, glossary, quality report, list of doubtful places.

## Works with

`06-academic-writing` for style, `09-thesis-development` for chapters and format, `07-citation-manager` for reference lists, `23-survey-questionnaire-designer` for instruments, `21-research-ethics-compliance` for consent texts.

## Quality checks

- [ ] The check shows no errors, or each one is explained
- [ ] Decimal signs follow the target language, and values are the same
- [ ] Each term has one translation with a source
- [ ] Hedging and negation were read against the source
- [ ] `[CHECK: …]` notes were answered by the author
- [ ] A named person with both languages has read it

## Boundaries

- Do not add, leave out, explain or improve content without a note.
- Never invent a reference for a term. If no established term was found, say so and offer a description beside the original.
- Consent forms, questionnaires and clinical texts need a tested procedure, usually with two translators and a translation back. A draft from here is only the first step.
- This is no certified or sworn translation.
- Translating someone else's text and presenting it as one's own is plagiarism.
