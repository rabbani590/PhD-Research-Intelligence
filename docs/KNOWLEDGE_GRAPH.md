# Knowledge graph

The `graph` commands link papers, authors, topics, methods, datasets, findings and gaps. Skill `13-knowledge-graph` explains how to read the results. The file format is `schemas/graph.schema.json`.

| Command | What it does |
|---|---|
| `phd.py graph build FILE.json FILE.bib --out graph.json` | Merges records. Accepts `.bib`, CSL, search results, `paper batch` output and coded studies |
| `phd.py graph cite graph.json --out graph2.json` | Adds citation links from OpenAlex. Sends DOIs only |
| `phd.py graph stats graph.json` | Counts, coverage, open names |
| `phd.py graph neighbours graph.json NODE` | Links of one node, with sources |
| `phd.py graph path graph.json A1 B1` | One shortest chain between two nodes |
| `phd.py graph shared graph.json --by method` | Papers grouped by what they share |
| `phd.py graph related graph.json --how cocitation` | Co-citation, or `coupling` |
| `phd.py graph authors graph.json` | Collaboration |
| `phd.py graph communities graph.json --seed 0` | Louvain groups with modularity |
| `phd.py graph central graph.json --type paper` | Most linked nodes |
| `phd.py graph themes graph.json --by topic` | Share of papers per year |
| `phd.py graph contradictions graph.json` | Recorded contradictions and candidates |
| `phd.py graph filter graph.json --from-year 2020 --out part.json` | Saves a part, also by `--type`, `--link`, `--around` |
| `phd.py graph export graph.json --out map.html` | Also `.graphml`, `.csv` and `.json` |

A node can be named by id, DOI, record id or label. If a name fits several nodes, the command lists them and stops.

## Rules built in

- Every link keeps its source and origin: `metadata`, `service`, `reader` or `draft`.
- Authors merge on ORCID or an identical name. Similar names are reported, not merged. Two people with an identical name and no ORCID do become one node.
- "Emerging" needs at least 5 recent papers, twice the earlier share, and 10 papers in each period.
- A finding coded "no clear effect" against one coded "effect" is a candidate, not a contradiction.

## The map

`.html` is one file that loads nothing from the network. Text from papers is inserted as text, so markup inside a title does nothing. Colour shows the family of a node and shape shows its type. All nodes and links are also in a table. At most 300 nodes are drawn, the most linked first. Labels that would overlap appear when you zoom, search or select.

## Limits

Topic, method and dataset names must match exactly to become one node. Layout and groups help reading; positions have no meaning. OpenAlex reference lists are incomplete. The commands are meant for collections up to a few thousand papers.
