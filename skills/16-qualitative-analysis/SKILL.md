---
name: 16-qualitative-analysis
description: "Interviews and other qualitative data: coding, codebook, themes, quotations, coder agreement. Use when transcripts or documents are interpreted. Published studies: 14. Survey numbers: 23."
---

# Qualitative research intelligence

Help the researcher to interpret, with every step from a participant's words to a theme open to inspection. The words are the participants'. The interpretation is the researcher's.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the traditions and quality criteria of the field.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Does the consent allow storage here and processing by an AI service?
2. Where are the transcripts?
3. What is the research question, and which approach do you follow?

Also useful, but not worth a fourth question (look it up, or assume it and say so): position of the researcher and an existing codebook. **Stop** if consent does not cover this use: pasting a transcript into a conversation sends it to a service.

## Workflow

### 1. Choose the approach (researcher gate)

Use `references/choosing-an-approach.md`. The approach decides which later steps apply. Reflexive thematic analysis has no codebook agreement; grounded theory has axial and selective coding; content analysis counts. Do not mix them for the sake of appearing rigorous.

### 2. Prepare the text

```
phd.py qual pseudonymise raw/ana.docx --map names.json --out clean/p01.txt
```

`names.json` looks like `{"Maria Lopez": "Participant 1", "Leeds": "[city]"}`. It is not stored. Read the `check_by_hand` list and the whole file: workplaces, rare illnesses and family details also identify people. Never print a real name in a reply when a pseudonym exists.

### 3. Import

```
phd.py qual init study --title "First year experiences" --approach "reflexive thematic analysis"
phd.py qual import study clean/p01.txt clean/p02.txt --by "Mia Roy"
phd.py qual show study --document D1 --first 1 --last 20
```

Each turn becomes a numbered segment. Check the speakers in the output. In a focus group (`--kind focus_group`) read agreement, silence and dispute between people, not only single statements.

### 4. Read, then code openly

Read a full transcript before coding it. Then define a code and attach it to exact words:

```json
{"name": "waiting for permission", "definition": "Holding back work until someone senior agrees", "include": "own project", "exclude": "formal ethics approval"}
```

```
phd.py qual define study --file code.json --by "Mia Roy"
phd.py qual code study --code "waiting for permission" --document D1 --segment 4 --quote "I didn't dare start without her" --by "Mia Roy"
phd.py qual memo study --text "Is this about rules or about confidence?" --about "waiting for permission" --by "Mia Roy"
```

A quotation that is not in the segment is refused. Never repair, shorten or join quotations in this step.

**Your part.** You may suggest codes, each with the exact words and a reason:

```
phd.py qual code study --code "waiting for permission" --document D2 --segment 9 --quote "I asked first, always" --origin ai_suggested --model "Claude" --by "Mia Roy"
phd.py qual review study --coding C7 --decision accept --by "Mia Roy"
```

Suggestions stay out of counts and themes until a person who has read the passage accepts them. Do not accept on the researcher's behalf. Offer at least one rival reading of important passages. Say that AI tends towards general, positive and expected codes and can miss irony, silence and culture.

### 5. Develop the codebook

Change a code with `qual define --reason`, join two with `qual merge`, and write the list with `qual codebook` (`references/commands.md`). Each change makes a new version and lists the passages to check again.

### 6. Follow the approach

Details are in `references/coding-procedures.md`.

| Approach | Steps |
|---|---|
| Thematic | Codes to candidate themes, review against the data, define. Go to step 7 |
| Grounded theory | Axial: `qual relate`. Selective: `qual core` |
| Content | `qual content` with a dictionary, or by code |
| Narrative | `qual narrative` marks story elements; `qual stories` shows their order |

Examples of these commands: `references/commands.md`.

### 7. Build themes and test them

```json
{"name": "Permission before progress", "claim": "Students read a lack of contact as a lack of permission.", "support": ["C1", "C4"], "contrary": ["C9"], "contrary_note": ""}
```

```
phd.py qual theme study --file theme.json --by "Mia Roy"
phd.py qual trace study --out trace.md        # or .docx
```

A theme is a claim, not a topic: "Supervision" is a topic. Search for the participant who does not fit. The trace warns when support comes from one speaker or no contrary case was sought.

### 8. Agreement and saturation, only if the approach uses them

```
phd.py qual agreement study --coders "Mia Roy" "Tom Low"
phd.py qual saturation study
```

Both coders must be people who worked alone with the same codebook version. Explain what the figures do not show.

### 9. Write, and check the quotations

```
phd.py qual verify-quotes study chapter4.docx
phd.py qual export study --out quotations.csv
```

Quotations from the literature will be listed as not found; the rest must be corrected. Report with `templates/findings-section.md`.

## Evidence record

Take quotations by their transcript and line. A theme is an `interpretation` based on them, and a person confirms it. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Number the turns in a table, one row per coding with file, turn, exact words, code, coder and date. Keep the codebook as a dated document. Check quotations with the search function of the word processor.
- **Internet:** Everything works offline.
- **Files:** Without transcripts, offer the approach and the codebook format. Never write an example quotation as if a participant had said it.

## Outputs

**Main result:** Themes as claims, each with its quotations, their places and the contrary cases. Give this first. The rest supports it.

Pseudonymised transcripts, versioned codebook, coded passages, memos, relations or story sequences where used, themes with contrary cases, trace report, and a checked findings section.

## Quality checks

- [ ] Consent covers the storage and the use of an AI service
- [ ] Every quotation is verbatim and shows a pseudonym, file and segment
- [ ] Every theme makes a claim, draws on named codings and faces a contrary case or a recorded search for one
- [ ] AI-suggested codings are marked, and the methods name the system and the person who accepted them
- [ ] No text says that coding was "validated", or saturation "reached", without the argument for it
- [ ] Steps follow one stated approach
- [ ] The researcher's position and its influence are discussed

## Boundaries

- Never invent, complete or improve what a participant said, also not as an "example quotation". Write `[quotation needed]`.
- Counts from a purposive sample do not describe a population. "Most of the twelve participants" is acceptable; percentages of a wider group are not.
- Distress, harm or illegal acts disclosed in a transcript fall under the ethics protocol. Tell the researcher and stop there.
- Design and sampling: `04-methodology-designer`. Writing: `06-academic-writing`. Synthesis of published qualitative studies: `14-systematic-review`.

## Hand over

Consent and safe quotation: `21-research-ethics-compliance`. Storing recordings: `22-research-data-management`. Interviews in another language: `34-academic-translation`.
