# Getting usable records

| Source | Export | Carries references | Note |
|---|---|---|---|
| Web of Science | Plain text, "Full Record and Cited References" | yes | Limited number of records for each file; export in parts and give all files |
| Scopus | CSV with all fields ticked, including references and affiliations | yes | References are free text, so matching is imperfect |
| OpenAlex | `phd.py biblio fetch` | yes, as identifiers | Open data; keywords are assigned by a model |
| PubMed | PubMed or .nbib format | no | MeSH terms are assigned by indexers |
| Crossref | through the search of `02-literature-review` | only when the publisher deposits them | No topics |
| Semantic Scholar | search | partly | Shared request limit |
| RIS or BibTeX from any database | file | no | Enough for years, authors, journals, keywords |

RIS files hold no cited references. Co-citation and coupling then stop with a message, and the full export is needed.

## Report for every search

Database and collection, query as typed, fields searched, filters, date, hits, records exported, duplicates removed, records removed by reading and why.

## Known weaknesses

- Databases cover journals in English and the natural sciences best. Books, theses, local journals and other languages are thin.
- Two databases give different citation counts for the same paper.
- Addresses are missing in older records, so country tables describe recent years better.
- The latest year is never complete. Indexing can take months.
- One person can have several spellings, and several people can share one.
