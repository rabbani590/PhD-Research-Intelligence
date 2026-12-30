---
name: 28-bibliometric-analysis
description: "Bibliometrics from Scopus, Web of Science or OpenAlex: growth, authors, journals, co-citation, keywords. Use when many records are counted. What studies found: 02. Links in a small set: 13."
---

# Bibliometric analysis

Describe the literature of a field with counts and networks that others can repeat. The results describe one set of records. They do not rank the quality of papers, people or institutions.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. Database coverage and citation habits differ strongly between fields. `phd.py discipline setting <id> --skill 28` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What do you want to know: growth, structure, themes or collaboration?
2. Which export files do you have, with which fields?
3. What were the search string, database and date?

Also useful, but not worth a fourth question (look it up, or assume it and say so): document types, years and languages.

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

## If something is missing

- **Python:** Use the analysis pages of the database for years, countries and journals, and VOSviewer with the original export for maps. Note its version and settings.
- **Internet:** Work from exported files. `biblio fetch` needs a connection.
- **Files:** Without records, give the search and the export steps. Never give counts from memory.

## Outputs

**Main result:** One figure or table for the question, with the search and the limits of the records. Give this first. The rest supports it.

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

- **Which skill?** Use `02-literature-review` when the question is what studies found, and `14-systematic-review` when each study must be judged.
- Never invent counts, papers, clusters or citation figures.
- Do not rank people for hiring, promotion or funding from these figures. Follow the San Francisco Declaration (DORA) and the Leiden Manifesto.
- Comparisons between fields or years need normalised indicators. This plugin does not calculate them, so do not compare raw counts.
- Respect the licence of the database for sharing exported records.
