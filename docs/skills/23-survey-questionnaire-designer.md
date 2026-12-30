# 23 Survey and questionnaire designer

Design, check, pilot and score questionnaires.

| | |
|---|---|
| You give | Research questions and constructs; later the pilot or main answers. |
| You get | Findings on wording, options, order and purpose; the form as a document; a codebook; content validity (I-CVI, kappa, S-CVI) from expert ratings; pilot results; construct scores with alpha and omega; sample size and invitations. |
| Built-in checks | Every item needs a construct or a purpose. Impossible answers are left out and listed. Scores keep the other columns, so that they go straight into the statistics. |
| Limits | Wording checks are written for English. Alpha does not show validity. Published scales need permission. |

## Commands

| Command | Does |
|---|---|
| `phd.py survey check` | Check wording, options, order and purpose |
| `phd.py survey codebook` | Write the codebook and an empty table for answers |
| `phd.py survey form` | Write the questionnaire as a document |
| `phd.py survey validity` | Content validity from expert ratings |
| `phd.py survey pilot` | Analyse a pilot |
| `phd.py survey score` | Score the constructs |
| `phd.py survey sample` | How many people to invite |

Options: `python scripts/phd.py survey COMMAND --help`. Server tool: `generate_questionnaire`.

## Files

- [Instructions](../../skills/23-survey-questionnaire-designer/SKILL.md)
- [Validity and reliability](../../skills/23-survey-questionnaire-designer/references/validity-and-reliability.md)
- [Writing items](../../skills/23-survey-questionnaire-designer/references/writing-items.md)
- Template: [pilot-checklist.md](../../skills/23-survey-questionnaire-designer/templates/pilot-checklist.md)
- Template: [questionnaire.json](../../skills/23-survey-questionnaire-designer/templates/questionnaire.json)
- [Worked example](../../skills/23-survey-questionnaire-designer/examples/worked-example.md)

## Tests

[survey.yaml](../../tests/benchmarks/survey.yaml), [test_ethics_data_survey.py](../../tests/test_ethics_data_survey.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
