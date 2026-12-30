# Searching and screening

## Building a string

1. Split the question into concepts. Use only those that must appear in every relevant paper; outcomes are often missing from abstracts, so leave them out at first.
2. Within a concept, join synonyms with OR. Between concepts, use AND.
3. Add truncation (`educat*`), phrases in quotation marks and spelling variants (`behavio?r` where the database supports it).
4. Add controlled vocabulary (MeSH, Emtree, IEEE terms) alongside free text, never instead of it: new papers may not be indexed yet.
5. Use NOT rarely. It silently removes relevant papers.
6. Validate against a small set of papers known to be relevant and chosen before the string was written.

## Database syntax

| Database | Title, abstract, keywords | Phrase | Truncation | Nearness |
|---|---|---|---|---|
| Scopus | `TITLE-ABS-KEY( )` | `"loose"` or `{exact}` | `*` | `W/3`, `PRE/3` |
| Web of Science | `TS=( )` | `" "` | `*` | `NEAR/3` |
| PubMed | `[tiab]`, `[MeSH Terms]` | `" "` | `*` (at least 4 letters before it) | `"a b"[tiab:~3]` |
| IEEE Xplore | `"All Metadata": ` | `" "` | `*` | `NEAR/3` |
| Google Scholar | none | `" "` | none | not usable for a repeatable systematic search |

Interfaces change. Ask the researcher to check the database's own help page before the final run.

## Beyond databases

Backward citation (reference lists), forward citation ("cited by"), hand-searching key journals, theses repositories, preprints, trial registries, and organisational reports. Record each as a separate source.

## Screening

- Order the criteria from quickest to slowest to judge.
- Pilot with a shared sample until people agree on what the words mean.
- Record: record id, stage, decision, criterion, quoted evidence, who decided, date.
- Unclear at title and abstract stage means keep. Missing information is not a reason to exclude.
- Fatigue changes decisions. Screen in blocks and recheck a sample of early exclusions.

## Agreement

Cohen's kappa corrects agreement for chance. Common labels (0.61 to 0.80 "substantial") are conventions, not thresholds with a theoretical basis. When almost everything is excluded, kappa can be low although raw agreement is high; report both, and the counts.

## Reports and studies

One study may produce several papers, and one paper may report several studies. PRISMA counts both. Link reports of the same study (same registration number, sample, dates and authors) so that participants are not counted twice.

## Input files

`concepts.json` for `lit strategy`:

```json
{"concepts": [
   {"name": "population", "terms": ["doctoral student*", "PhD candidate*"]},
   {"name": "phenomenon", "terms": ["burnout", "exhaustion"]}],
 "databases": ["scopus", "wos", "pubmed", "ieee", "generic"], "from_year": 2018}
```

`counts.json` for `lit prisma`:

```json
{"identified": {"Scopus": 120, "PubMed": 80}, "other_sources": 5, "duplicates": 45, "automation_excluded": 0,
 "screened": 160, "excluded_screening": 110, "sought": 50, "not_retrieved": 3, "assessed": 47,
 "excluded_fulltext": {"wrong population": 12, "no primary data": 9}, "included_studies": 26}
```
