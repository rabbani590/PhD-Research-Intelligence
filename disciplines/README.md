# Discipline packs

A pack tells the assistant how research is done and judged in one field. The shared rules in `core/` still apply on top of it.

| Pack id | Field |
|---|---|
| `engineering-technology` | Engineering and Technology |
| `computer-science-ai` | Computer Science and Artificial Intelligence |
| `medical-health` | Medical and Health Sciences |
| `life-sciences` | Life Sciences and Biotechnology |
| `physical-sciences` | Physical Sciences |
| `management-commerce` | Management and Commerce |
| `social-sciences` | Social Sciences |
| `arts-humanities` | Arts and Humanities |

## Files in a pack

| File | Purpose |
|---|---|
| `pack.yaml` | Machine-readable terminology, methodologies, criteria and checklist |
| `guide.md` | How to advise in this field, and the flaws examiners raise |
| `template.md` | Research design template with the field's own fields |
| `workflow.md` | One worked example workflow, marked illustrative |

For work that crosses fields, load both packs. Where their criteria differ, say so and ask the researcher which community will examine the work.

## Adding a pack

1. Create `disciplines/<id>/` using a lower-case, hyphenated id.
2. Write the four files. `pack.yaml` must satisfy `schemas/discipline-pack.schema.json`, and its `id` must match the folder name.
3. Give each methodology honest `approaches`. `fit()` uses them to warn about mismatches, so listing every approach on every method defeats the check.
4. Fill `do_not_impose` with the demands outsiders wrongly make of this field. This is what protects non-empirical and qualitative research.
5. Name a reporting guideline only where one exists and applies to that design. Leave the field out otherwise; an invented guideline is worse than none.
6. Have someone who examines doctorates in the field read the pack before relying on it.
7. Check it:

```
python scripts/phd.py discipline show <id>
python scripts/phd.py discipline fit --discipline ID --approach qualitative --method "case study"
```

A pack summarises common practice. University regulations, funder requirements and national law override it.
