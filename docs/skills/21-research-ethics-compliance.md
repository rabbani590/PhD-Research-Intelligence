# 21 Research ethics and compliance

Prepare a study for ethics review and keep the approval on record.

| | |
|---|---|
| You give | A study plan (`templates/ethics-plan.json`), or an existing information sheet or consent form. |
| You get | A list of what the plan triggers, with the reason for each point; drafts of the application, information sheet, consent and assent forms and amendments; a record of the committee's decision with the hash of its letter. |
| Built-in checks | Drafts use only facts of the plan, and every other place is a marked gap. A decision is recorded only with its letter and the name of the person who enters it. `ethics status` checks the end date of the approval and whether the protocol file changed since. |
| Limits | It gives no approval, exemption or legal advice. The questions are general, and the form of your committee comes first. |

## Commands

| Command | Does |
|---|---|
| `phd.py ethics check` | List what a study plan needs before review |
| `phd.py ethics draft` | Draft an application, information sheet, consent form, assent form or amendment |
| `phd.py ethics consent` | Check an information sheet or consent form |
| `phd.py ethics record` | Record a committee's decision with its letter |
| `phd.py ethics status` | Show whether a recorded approval covers the work today |

Options: `python scripts/phd.py ethics COMMAND --help`. Server tools: `research_ethics_check`, `generate_consent_document`.

## Files

- [Instructions](../../skills/21-research-ethics-compliance/SKILL.md)
- [Consent](../../skills/21-research-ethics-compliance/references/consent.md)
- [Integrity and interests](../../skills/21-research-ethics-compliance/references/integrity-and-interests.md)
- [What triggers review](../../skills/21-research-ethics-compliance/references/what-triggers-review.md)
- Template: [decision.json](../../skills/21-research-ethics-compliance/templates/decision.json)
- Template: [ethics-plan.json](../../skills/21-research-ethics-compliance/templates/ethics-plan.json)
- Template: [information-sheet.md](../../skills/21-research-ethics-compliance/templates/information-sheet.md)
- [Worked example](../../skills/21-research-ethics-compliance/examples/worked-example.md)

## Tests

[ethics.yaml](../../tests/benchmarks/ethics.yaml), [test_ethics_data_survey.py](../../tests/test_ethics_data_survey.py).
