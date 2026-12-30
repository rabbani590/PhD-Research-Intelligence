# Research gap evidence engine

Commands: `phd.py gap`. Code: `scripts/phdri/gapengine.py`. Used by skills 01 and 02.

## What it does

It compares coded studies, proposes gaps, and shows for each one what supports it, what weakens it and what to do next. It does not invent gaps from general knowledge, and it never states that a study would be new.

| Step | Command | Who does the thinking |
|---|---|---|
| Draft a coding sheet from papers | `gap extract papers/ --out evidence.json` | Pattern matching; a draft |
| Correct and code it | edit `evidence.json` | A reader, who puts their name in `checked_by` |
| Check that quotations are on their pages | `gap verify evidence.json --papers papers/` | The program |
| List studies that disagree | `gap contradictions evidence.json` | The program, from the reader's coding |
| Propose and grade gaps | `gap analyse evidence.json --out gaps.json` | Fixed rules, below |
| See what changed after a new search | `gap compare old.json new.json` | The program |
| Write it up | `gap report gaps.json --out gap-report.md` (or `.docx`) | The program |

The input format is `schemas/gap-evidence.schema.json`.

## Kinds of gap

| Kind | Found from |
|---|---|
| Methodological | Limits that at least two papers report about themselves; a method you listed as important that at most one study uses; one method used by 70% or more of at least five studies |
| Population, setting (place, or simulation and real device), theoretical, data, application | The same three signs, for that dimension |
| Contradiction | Two or more studies that report different directions for the same relationship |

For a contradiction, the engine lists how the two sides differ in method, population, setting, theory, data and sample size. These are places to look, not explanations. "Effect against no clear effect" is marked separately, because a result that is not significant does not show that there is no effect.

Sentences that share words and seem to point in different directions, but were not coded, are listed under `to_check`. They count as nothing until a reader codes them.

## How a gap is graded

Points: one for each paper that states the need with a page, or a section where the file has no page numbers (up to 3), one for each database in the search log (up to 2), one for each database in which a search was aimed at this gap (up to 2). Four points allow `moderate`, six allow `strong`; fewer give `weak`. Each gap shows its score out of 7, the reason for every point, and what would make the record stronger. Then these ceilings apply, whatever the points:

| Situation | Highest grade |
|---|---|
| No search recorded at all | unsupported |
| An aimed search found work that already answers it | unsupported |
| Three or more studies in the set already answer it | unsupported |
| One or two studies already answer part of it | weak |
| Fewer than half of the records behind it were checked by a reader | weak |
| It rests on absence, and no search was aimed at it | weak |
| It rests on papers' own words or a pattern, and no search was aimed at it | moderate |
| It rests on absence, and no paper says that the work is needed | moderate |
| The last search is more than a year old | moderate |

The point values and ceilings are design decisions of this project. They are fixed and shown in full, so that the reason for a grade can be read and challenged.

A grade describes the record behind a gap. It says nothing about importance, feasibility or novelty.

## Limits

- In a check on 30 published articles, all 324 drafted passages were found again on their pages.
- Extraction uses headings and word patterns. It is weakest on papers without section headings, on scans and in languages other than English.
- The year is read only when the first page states it clearly. Otherwise it is left empty.
- Values are matched by wording. "Adolescents" and "teenagers" are two values unless you code them the same way.
- The engine sees only the papers that you give it. The report states this at the top.
