---
name: 28-bibliometric-analysis
description: "Maps a research field with bibliometrics: publication trends, citations, productive authors, journals and countries, collaboration networks, keyword co-occurrence, co-citation, bibliographic coupling, themes over time, Lotka and Bradford, with files for VOSviewer, Gephi and Bibliometrix. Reads Web of Science, Scopus, PubMed, RIS and OpenAlex records. Use when someone asks for a bibliometric or scientometric analysis, a science map, keyword co-occurrence, co-citation, top authors or journals in a field, or research trends from Scopus or Web of Science data."
---

# Bibliometric analysis

Describe the literature of a field with counts and networks that others can repeat. The results describe one set of records. They do not rank the quality of papers, people or institutions.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. Database coverage and citation habits differ strongly between fields. `phd.py discipline setting <id> --skill 28` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## Inputs

- The question: growth, structure, themes, collaboration, or a base for a review
- Search strategy, databases, dates, document types, languages
- Exported records with all fields: authors, addresses, keywords, times cited, cited references

## Workflow

### 1. Is bibliometrics the right method?

It shows the shape of a field. It does not say what studies found or how sound they are. For that use `02-literature-review` or `14-systematic-review`. With fewer than about 200 records, networks are unstable and reading is better.

### 2. Fix the search

Write the strategy with the researcher and save query, database, date and number of hits. Every later number depends on it. See `references/data-sources.md` for how to export full records. One database gives consistent citation counts. Mixing databases mixes their counting rules.

Without a subscription, OpenAlex is open:

```
phd.py biblio fetch "microplastics in soil" --from-year 2010 --to-year 2025 --limit 2000 --out openalex.json
```

If only part of the hits was collected, say so beside every count.

### 3. Check and clean

```
phd.py biblio overview savedrecs.txt
```

Look first at `field_completeness`, duplicates and the warning about the last year. Then prepare a word list from `templates/word-list.json`, so that variants such as "behaviour" and "behavior" count as one term. `possible_variants` in the keyword network suggests pairs. The researcher decides about each one.

Authors are joined by surname and first initial. Check the names in the top list with ORCID or affiliations before they appear in a table.

### 4. Describe

`overview` gives records by year, growth, authors, journals, countries, international share and most cited records. `phd.py biblio laws savedrecs.txt` fits Lotka's law and finds Bradford's core journals.

### 5. Map

```
phd.py biblio network savedrecs.txt --kind terms --least 5 --words words.json --out map.txt
phd.py biblio network savedrecs.txt --kind references --least 10
```

| Question | `--kind` |
|---|---|
| Which topics occur together? | `terms` |
| Who works with whom? | `authors`, `countries` |
| What is the intellectual base? | `references` (co-citation) |
| Which present papers resemble each other? | `coupling` |

`--out` writes files for VOSviewer (`.txt`), Gephi (`.gexf`) or a table (`.csv`). Repeat with another `--least` and another `--seed`. Groups that change are not findings. Name a group only after reading several of its papers. See `references/networks.md`.

### 6. Follow themes over time

```
phd.py biblio evolution savedrecs.txt --cuts 2014,2019
```

Choose the periods from events in the field and not from the result.

### 7. Read and interpret

For each main statement, open some of the records behind it. A topic that is rare in the map may be a gap, or a matter of words, language or database. Test it with `01-topic-discovery` before calling it a gap.

## Manual fallback

Without Python: use the analysis pages of the database for years, countries and journals, and VOSviewer with the original export for maps. Note its version and settings.

## Outputs

Search record, cleaned set, table of main figures, network files and figures, table of themes, limits, methods text (`templates/methods-text.md`).

## Works with

`02-literature-review` for reading, `08-research-visualization` for figures, `13-knowledge-graph` for single links, `10-journal-publication` for journals, `32-research-impact-assessment` for indicators.

## Quality checks

- [ ] Query, database, date and hits are reported
- [ ] Completeness of each field is given
- [ ] The current and last year are marked as incomplete where needed
- [ ] Limits, seed and method of grouping are stated
- [ ] Names in tables were checked
- [ ] No sentence turns a citation count into a judgement of quality

## Boundaries

- Never invent counts, papers, clusters or citation figures.
- Do not rank people for hiring, promotion or funding from these figures. Follow the San Francisco Declaration (DORA) and the Leiden Manifesto.
- Comparisons between fields or years need normalised indicators. This plugin does not calculate them, so do not compare raw counts.
- Respect the licence of the database for sharing exported records.
