# 31 Academic career

Applications that rest on a checked record.

| | |
|---|---|
| You give | One record with evidence for each entry (`templates/record.json`), a post with its criteria, and draft letters. |
| You get | A check for gaps, contradictions and missing evidence, academic and narrative CVs in five orders, the criteria of a post beside the record, sentences that go beyond the record, and an interview sheet. |
| Built-in checks | Published, accepted, submitted and planned work stay apart. A CV is not written while the record has errors. `career start` builds a first record from reference files. |
| Limits | It compares counts, degrees, prizes and strong words. It does not predict success. Sending is up to you. |

## Commands

| Command | Does |
|---|---|
| `phd.py career check` | Look for gaps, contradictions and missing evidence |
| `phd.py career start` | First record from reference files and project memory |
| `phd.py career cv` | Write a CV from the record |
| `phd.py career support` | Compare a letter or statement with the record |
| `phd.py career match` | Criteria of a post beside the record |
| `phd.py career interview` | Prepare for an interview |

Options: `python scripts/phd.py career COMMAND --help`. Server tool: `prepare_academic_cv`.

## Files

- [Instructions](../../skills/31-academic-career-intelligence/SKILL.md)
- [Finding posts](../../skills/31-academic-career-intelligence/references/finding-posts.md)
- [Statements](../../skills/31-academic-career-intelligence/references/statements.md)
- Template: [facts-for-a-referee.md](../../skills/31-academic-career-intelligence/templates/facts-for-a-referee.md)
- Template: [post.json](../../skills/31-academic-career-intelligence/templates/post.json)
- Template: [record.json](../../skills/31-academic-career-intelligence/templates/record.json)
- [Worked example](../../skills/31-academic-career-intelligence/examples/worked-example.md)

## Tests

[career.yaml](../../tests/benchmarks/career.yaml), [test_career_impact_conference_translate.py](../../tests/test_career_impact_conference_translate.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
