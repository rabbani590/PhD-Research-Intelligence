# 34 Academic translation

Translate and proofread academic text without changing its facts.

| | |
|---|---|
| You give | A document, the languages, and a glossary if there is one. Languages: English, Hindi, Telugu, Arabic, French, German, Spanish, Chinese, Japanese. |
| You get | A translation by Claude in which equations, citations, code and statistics are kept by marks; a Word copy with tables and pictures in place; term candidates; a comparison of source and translation; a bilingual version. |
| Built-in checks | Numbers are compared by value in each notation, and units, statistics, citations, equations, headings and glossary terms by form. A lost mark stops the restoring. |
| Limits | A clean check does not judge meaning. A reader who knows both languages and the field must read the text. This is no certified translation. |

## Commands

| Command | Does |
|---|---|
| `phd.py translate protect` | Replace equations, citations and statistics by marks |
| `phd.py translate restore` | Put the protected pieces back |
| `phd.py translate terms` | Candidate terms for a glossary |
| `phd.py translate pull` | Take the text out of a .docx as segments |
| `phd.py translate push` | Put translated segments into a copy of the .docx |
| `phd.py translate check` | Compare a source with its translation |
| `phd.py translate bilingual` | Source and translation side by side |

Options: `python scripts/phd.py translate COMMAND --help`. Server tool: `translate_academic_document`.

## Files

- [Instructions](../../skills/34-academic-translation/SKILL.md)
- [Quality](../../skills/34-academic-translation/references/quality.md)
- [Terms and languages](../../skills/34-academic-translation/references/terms-and-languages.md)
- Template: [glossary.csv](../../skills/34-academic-translation/templates/glossary.csv)
- Template: [review-sheet.md](../../skills/34-academic-translation/templates/review-sheet.md)
- [Worked example](../../skills/34-academic-translation/examples/worked-example.md)

## Tests

[translation.yaml](../../tests/benchmarks/translation.yaml), [test_career_impact_conference_translate.py](../../tests/test_career_impact_conference_translate.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
