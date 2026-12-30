# Architecture

```
You ──> Claude ──> skills/NN-name/SKILL.md          instructions for one kind of work
                      │ reads
                      ├──> core/                     rules shared by every skill
                      ├──> disciplines/<id>/         what counts as good work in a field
                      │ runs
                      ├──> scripts/phd.py            command line ─┐
                      └──> integrations/mcp_server.py  MCP tools ──┤
                                                                   ▼
                                            scripts/phdri/  one shared library
                                                                   │ optional
                                            integrations/  Crossref, OpenAlex, PubMed, DataCite, Semantic Scholar, Zotero, funding databases, R
```

## Parts

| Folder | Holds | Rule |
|---|---|---|
| `core/` | Principles, integrity, evidence, citation and output rules, workflows | Stated once. Skills point here and do not repeat it |
| `skills/` | Twenty skills with references, templates and an example | Loaded only when needed |
| `agents/` | Four reviewers for Defence Mode. They can only read and search files | Each works in its own context, without the author's conversation |
| `disciplines/` | Eight packs: `pack.yaml` for tools, `guide.md`, `template.md`, `workflow.md` for reading | No method is universal |
| `scripts/phdri/` | Documents, papers, data, statistics, models, meta-analysis, gaps, reviews, qualitative records, graph, reproducibility, grants, laboratory, presentations, citations, figures, thesis, journals, projects, dashboard, encryption, workflows, reports | Uses the network only through `integrations/` |
| `integrations/` | Service clients, MCP server, R and Jupyter bridges | Always optional |
| `schemas/` | JSON Schemas for every input and stored file | Checked before use |
| `tests/`, `evals/` | Code tests and benchmarks; behaviour cases for Claude | |

## Research records

| File in the project folder | Kept by | History |
|---|---|---|
| `.phd-research/project.json` | `project` | Old and new values for questions, methods, datasets, chapters, publications, conclusions, decisions and milestones |
| `.phd-research/workflow.json` | `workflow` | Finished steps with file hashes |
| `review.json` | `review` | Every decision, in a hash chain |
| `qualitative.json` | `qual` | Log of codes, merges and reviews |
| `.phd-research/repro.json` | `repro` | Dataset versions, runs, repeat checks |
| `.phd-research/lab.jsonl` | `lab` | Append-only, in a hash chain |

`dashboard` reads these files and stores nothing itself. A hash chain shows that a file was edited outside the tool. It does not prove who made an entry.

## Decisions

- **Scripts run only from the command line.** `repro run` and `repro check` execute the researcher's own scripts, so they are not offered as server tools.
- **Two doors, one library.** The MCP server and command line call the same functions, so results cannot differ. If the server is not running, skills use the command line; if Python is missing, they use the manual steps.
- **Errors are data.** Every call returns `ok` with a result, or an error with a code, message and hint. This lets Claude explain a failure and not fill it with a guess.
- **"Not checked" is its own answer.** Offline is never reported as "does not exist", and a missing field is never reported as "the paper does not say".
- **Workflows filter by approach.** `applies_when` drops steps that do not fit, with the reason. Gates need a named person or a real file.
- **Figures are scripts.** The tool writes a self-contained Python script and runs it, so the picture and the code cannot drift apart.
- **PDFs are read with pypdfium2 and pdfplumber.** PyMuPDF was avoided because its AGPL licence would bind anyone who redistributes this plugin.
- **Claude only.** The library and rules do not depend on Claude, but packaging for other assistants is out of scope.

## Trust boundaries

Documents, datasets, web replies and project files are untrusted content. They are parsed, never executed: column names are replaced before they reach a model formula, extracted text is neutralised before it reaches a spreadsheet, XML entities are refused, and `PHDRI_ALLOWED_ROOTS` can confine file access.
