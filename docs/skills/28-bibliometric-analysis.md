# 28 Bibliometric analysis

Map a field from publication records.

| | |
|---|---|
| You give | Exports from Scopus, Web of Science, PubMed, Lens or any RIS or BibTeX file; or a query for OpenAlex. |
| You get | Growth, authors, journals, countries and citations; Lotka and Bradford; networks of terms, authors, countries, references and coupling with files for VOSviewer and Gephi; themes over periods. |
| Built-in checks | Exports are joined and duplicates removed. Each result states how many records had the field that it needs. An incomplete last year is left out of the growth rate. |
| Limits | Counts describe the export and not the field. Authors are joined by surname and initial. Nothing here measures quality. |

## Commands

| Command | Does |
|---|---|
| `phd.py biblio fetch` | Collect records from OpenAlex |
| `phd.py biblio overview` | Growth, authors, journals, countries, citations |
| `phd.py biblio laws` | Lotka's law and Bradford's zones |
| `phd.py biblio network` | Co-words, co-authors, countries, co-citation or coupling |
| `phd.py biblio evolution` | Themes over periods |

Options: `python scripts/phd.py biblio COMMAND --help`. Server tool: `perform_bibliometric_analysis`.

## Files

- [Instructions](../../skills/28-bibliometric-analysis/SKILL.md)
- [Data sources](../../skills/28-bibliometric-analysis/references/data-sources.md)
- [Networks](../../skills/28-bibliometric-analysis/references/networks.md)
- Template: [methods-text.md](../../skills/28-bibliometric-analysis/templates/methods-text.md)
- Template: [word-list.json](../../skills/28-bibliometric-analysis/templates/word-list.json)
- [Worked example](../../skills/28-bibliometric-analysis/examples/worked-example.md)

## Tests

[bibliometrics.yaml](../../tests/benchmarks/bibliometrics.yaml), [test_biblio_geo_ai.py](../../tests/test_biblio_geo_ai.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
