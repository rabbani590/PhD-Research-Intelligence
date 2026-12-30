# 24 Academic peer review

Rehearse journal review before submission.

| | |
|---|---|
| You give | A manuscript (.docx, .pdf or .md) and, if possible, its reference list. |
| You get | Four separate reports (methodology and ethics; literature and originality; statistics; writing and figures), an editorial summary, major and minor revision lists, and a readiness level by a fixed rule. |
| Built-in checks | A reviewer's point must quote the text or name what is missing, and the program refuses a quotation that is not there. A promised change counts only after a new version was read. |
| Limits | This is a rehearsal by AI and not peer review. Reviewers of one model can share a blind spot. Never use it for a confidential manuscript of others without the journal's permission. |

## Commands

| Command | Does |
|---|---|
| `phd.py peer start` | Read the manuscript and prepare it for the four reviewers |
| `phd.py peer add` | Save one reviewer's report |
| `phd.py peer answer` | Record the author's answer to a point |
| `phd.py peer judge` | Record whether the answer settles the point |
| `phd.py peer revise` | Read a changed manuscript as a new round |
| `phd.py peer status` | Show what is open |
| `phd.py peer assess` | Readiness by a fixed rule |
| `phd.py peer report` | Write the reviewer reports, editorial summary and checklists |

Options: `python scripts/phd.py peer COMMAND --help`. Server tool: `review_academic_manuscript`.

## Files

- [Instructions](../../skills/24-academic-peer-review/SKILL.md)
- [Review criteria](../../skills/24-academic-peer-review/references/review-criteria.md)
- [Reviewing for a journal](../../skills/24-academic-peer-review/references/reviewing-for-a-journal.md)
- Template: [review-form.md](../../skills/24-academic-peer-review/templates/review-form.md)
- [Worked example](../../skills/24-academic-peer-review/examples/worked-example.md)

## Tests

[peerreview.yaml](../../tests/benchmarks/peerreview.yaml), [test_defence.py](../../tests/test_defence.py), [test_ethics_data_survey.py](../../tests/test_ethics_data_survey.py).
