# 32 Research impact

Describe impact at the strength that its evidence allows.

| | |
|---|---|
| You give | Effects, who benefits, and evidence with source and date (`templates/impact.json`). |
| You get | A state for each effect (demonstrated, in use, reached people, expected), what is missing, citation indicators from an export, a plan for collecting evidence, and reports or a case study. |
| Built-in checks | A claim is lowered when evidence is missing and never raised. Evidence marked as confidential stays out of the report. |
| Limits | Whether a source is true has to be checked by a person. Citations and downloads show reach only. |

## Commands

| Command | Does |
|---|---|
| `phd.py impact matrix` | What the evidence shows for each effect |
| `phd.py impact report` | Draft a report or case study |
| `phd.py impact plan` | What evidence to collect next |
| `phd.py impact indicators` | Citation indicators from an export of your papers |

Options: `python scripts/phd.py impact COMMAND --help`. Server tool: `assess_research_impact`.

## Files

- [Instructions](../../skills/32-research-impact-assessment/SKILL.md)
- [Case studies](../../skills/32-research-impact-assessment/references/case-studies.md)
- [Evidence](../../skills/32-research-impact-assessment/references/evidence.md)
- Template: [evidence-matrix.md](../../skills/32-research-impact-assessment/templates/evidence-matrix.md)
- Template: [impact.json](../../skills/32-research-impact-assessment/templates/impact.json)
- [Worked example](../../skills/32-research-impact-assessment/examples/worked-example.md)

## Tests

[impact.yaml](../../tests/benchmarks/impact.yaml), [test_career_impact_conference_translate.py](../../tests/test_career_impact_conference_translate.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
