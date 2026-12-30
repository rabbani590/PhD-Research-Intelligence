# The gap engine, step by step

For a gap that the thesis will rest on, use the evidence engine. It keeps the paper, page and quotation behind every gap.

```
phd.py gap extract papers/ --out evidence.json
```

This drafts a coding sheet: aims, findings, limitations and calls for further work, each with a page. Then:

1. Correct each study against its paper, code `population`, `setting`, `method`, `theory`, `data` and `application`, and set `checked_by` to the name of the person who read it. Never enter a name for someone who did not.
2. For findings, word the relationship the same way in every study in `about`, and set `direction` to `positive`, `negative`, `none` or `mixed`.
3. Fill `expected` with the values that matter **before** looking at the counts, and `search_log` with every search.

Without PDFs, start from `${CLAUDE_PLUGIN_ROOT}/templates/project/gap-evidence.json`.

```
phd.py gap verify evidence.json --papers papers/
phd.py gap contradictions evidence.json
phd.py gap analyse evidence.json --out gaps.json
phd.py gap report gaps.json --out gap-report.md        # or .docx
phd.py gap compare gaps-before.json gaps.json
```

Kinds proposed: methodological, population, setting, theoretical, data, application and contradiction. Each gap has an `id`, the papers for and against, publication years, the grade (`unsupported`, `weak`, `moderate`, `strong`) and what holds the grade back.

4. For each gap worth keeping, run a search aimed at it and add it to `targeted_searches` with the gap's `id` and what it found. Analyse again. A gap that rests only on absence cannot rise above `weak` without this step.
5. Ask of each one: does it matter, why might it exist, and could a different word find the missing study? Drop gaps that fail.

The researcher decides which gap the thesis will address. The rules behind the grades are in `docs/RESEARCH_GAP_ENGINE.md` of the repository.
