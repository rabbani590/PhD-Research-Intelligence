# 33 Conferences and collaboration

Choose sound conferences and suitable partners.

| | |
|---|---|
| You give | Calls with link and day of checking, an abstract, and exported records of the topic. |
| You get | A verdict on the recorded evidence, a shortlist with days left and fit, a submission checklist counted back from the deadline, possible partners by shared topics and references, and a draft of a partnership proposal. |
| Built-in checks | An answer without a link is not counted. Old checks and missing time zones give a warning. A verdict names signs and is not a finding of fraud. |
| Limits | Claude finds calls by web search, so the list is never complete. Partner lists describe publications and not people. |

## Commands

| Command | Does |
|---|---|
| `phd.py conference assess` | Weigh recorded evidence about a conference |
| `phd.py conference shortlist` | Open calls, fit and evidence |
| `phd.py conference checklist` | Steps and dates for one submission |
| `phd.py conference partners` | People who work on the topic, from exported records |
| `phd.py conference proposal` | Draft a partnership proposal |

Options: `python scripts/phd.py conference COMMAND --help`. Server tool: `discover_academic_conferences`.

## Files

- [Instructions](../../skills/33-conference-collaboration/SKILL.md)
- [Collaboration](../../skills/33-conference-collaboration/references/collaboration.md)
- [Legitimacy](../../skills/33-conference-collaboration/references/legitimacy.md)
- Template: [conferences.json](../../skills/33-conference-collaboration/templates/conferences.json)
- Template: [networking-plan.md](../../skills/33-conference-collaboration/templates/networking-plan.md)
- [Worked example](../../skills/33-conference-collaboration/examples/worked-example.md)

## Tests

[conferences.yaml](../../tests/benchmarks/conferences.yaml), [test_career_impact_conference_translate.py](../../tests/test_career_impact_conference_translate.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
