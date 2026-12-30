# Review of all skills

State of 30 December 2026, branch `improve-skills`. Each `SKILL.md` was read in full and checked on six points: description, first questions, length, one main result, what to do when something is missing, and the worked example.

**Changed in every skill:** a shorter description that names the skills to use instead, at most three first questions, one main result, and a section on missing Python, internet or files. **Not changed in any skill:** the worked examples, which were already realistic and labelled ILLUSTRATIVE (only the gap grade in 01 was corrected). Skill 15 uses published data and says so.

**Why the descriptions are short:** Claude Code gives the list of all skills [1% of the context window](https://code.claude.com/docs/en/skills) and shortens or drops descriptions beyond it. That is about 8,000 characters at 200,000 tokens. The list needed about 19,077 characters before and 7,958 now, with `00-start-here`. Skills from other plugins share the same space. On a computer with 209 skills, Claude Code cut each description to its first 51 to 57 characters, so every description now begins with the words that matter, and the instructions of the server ask Claude to load the matching skill.

**Evidence:** `tests/test_skill_review.py` checks every point for every skill. **Measured with Claude:** see the changelog. `scripts/behaviour_benchmark.py` measures it.

| Skill | Problem found | Change made | Description, characters | `SKILL.md`, lines |
|---|---|---|---|---|
| 01-topic-discovery | Repeated advice on missing tools; example used an old gap grade | Advice moved to one place; grade corrected | 463 to 165 | 124 to 128 |
| 02-literature-review | 185 lines; gap engine steps and file formats in the main text; two grade scales | Moved to `gap-engine.md` and `search-and-screening.md`; one scale | 481 to 215 | 184 to 162 |
| 03-paper-analysis | No line on missing internet | Added; Phase 2 finds samples that are not people | 465 to 177 | 120 to 130 |
| 04-methodology-designer | No help without Python; unsuitable method not explained | Added; Phase 2 explains and suggests better methods | 519 to 176 | 115 to 129 |
| 05-statistical-analysis | 177 lines, two long parameter tables | Tables moved to `commands.md` | 638 to 173 | 176 to 157 |
| 06-academic-writing | Advice on missing tools in two places | One place | 495 to 169 | 119 to 128 |
| 07-citation-manager | Table of needed inputs in place of questions | Three questions | 430 to 176 | 112 to 117 |
| 08-research-visualization | Asked for journal rules as an extra question; no SIMULATED flag | Part of the three questions; flag explained | 436 to 159 | 108 to 117 |
| 09-thesis-development | Asked for the regulations as an extra question | Part of the three questions | 461 to 163 | 109 to 116 |
| 10-journal-publication | Same questions for choosing a journal and for replies | Replies now ask first for the decision letter | 483 to 178 | 118 to 125 |
| 11-viva-preparation | Description of 688 characters; border to 24 unclear | Shortened; "Which skill?" line | 688 to 173 | 114 to 126 |
| 12-supervisor-assistant | 179 lines; role was a further question; overlapped with 11 and 24 | Record types moved to `record-types.md`; role is question 1 | 678 to 182 | 178 to 162 |
| 13-knowledge-graph | Border to 28 unclear; long JSON in the main text | Named; example moved to `graph-model.md` | 547 to 176 | 135 to 134 |
| 14-systematic-review | 178 lines; every command in the main text | Later commands moved to `commands.md` | 526 to 187 | 177 to 162 |
| 15-meta-analysis | Border to 05 only in the text | Now in the description | 511 to 185 | 116 to 122 |
| 16-qualitative-analysis | 176 lines; consent question came last | Consent is question 1; commands moved to `commands.md` | 550 to 187 | 175 to 158 |
| 17-reproducibility | Border to 26 only in the text | Now in the description | 589 to 185 | 142 to 148 |
| 18-grant-intelligence | Five groups of questions | Three | 448 to 149 | 122 to 128 |
| 19-laboratory-manager | Asked about the notebook system before starting | Mentioned once, not asked | 474 to 168 | 122 to 128 |
| 20-presentation-intelligence | Main result not named | One editable file with timing | 453 to 166 | 106 to 112 |
| 21-research-ethics-compliance | No way back to 22 and 23 in the description | Added | 505 to 163 | 124 to 131 |
| 22-research-data-management | Border to 23 (codebook) unclear | Added | 492 to 176 | 122 to 131 |
| 23-survey-questionnaire-designer | Border to 05 and 22 unclear | Added | 501 to 169 | 108 to 116 |
| 24-academic-peer-review | "Yours or invited?" was not asked first | Question 1, because an invited review is confidential | 460 to 178 | 128 to 136 |
| 25-patent-ip-intelligence | Public showing was asked late | Question 2 | 487 to 160 | 113 to 120 |
| 26-research-software-engineering | Border to 17 only in the text | Now in the description | 453 to 179 | 111 to 118 |
| 27-simulation-modelling | Result was not marked | Main result is marked SIMULATED | 505 to 181 | 118 to 124 |
| 28-bibliometric-analysis | Border to 02 and 13 unclear | Added | 562 to 189 | 108 to 117 |
| 29-gis-geospatial | Reference system was one item among many | Question 1 | 540 to 145 | 113 to 120 |
| 30-ai-model-evaluation | Border to 05 missing in the description | Added, both ways | 522 to 193 | 114 to 122 |
| 31-academic-career-intelligence | Border to 10 (cover letters) unclear | Added | 488 to 183 | 108 to 113 |
| 32-research-impact-assessment | Border to 28 only in the text | Now in the description | 493 to 189 | 104 to 111 |
| 33-conference-collaboration | Danger of events named from memory without internet | Ruled out in the new section | 461 to 169 | 105 to 110 |
| 34-academic-translation | Only "without Python" covered | Internet and files added | 475 to 178 | 118 to 123 |
| 00-start-here | Did not exist | New: field, stage and deadline, one step, hand-over. Clear tasks pass by | new | new |
