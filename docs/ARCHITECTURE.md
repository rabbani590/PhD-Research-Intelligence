# Architecture

```mermaid
flowchart TB
  R[Researcher] --> C[Claude]
  C -->|reads| S[00 start here and 34 skills]
  S -->|follow| K[core: rules and 11 workflows]
  S -->|adapt to| D[8 discipline packs]
  C -->|starts| A[Reviewer agents]
  C -->|runs| CLI[phd.py: 45 command groups]
  C -->|calls| MCP[MCP server: 40 tools]
  CLI --> L
  MCP --> L
  subgraph L[scripts/phdri: ten shared engines]
    direction LR
    E1[Evidence verification] ~~~ E2[Claim ledger] ~~~ E3[Knowledge graph] ~~~ E4[Workflow orchestrator] ~~~ E5[Provenance]
    E6[Document intelligence] ~~~ E7[Statistical validation] ~~~ E8[Academic integrity] ~~~ E9[Data governance] ~~~ E10[Project memory]
  end
  L --> F[(Project folder: records, data, outputs)]
  L -.->|optional| I[integrations: Crossref, OpenAlex, PubMed, DataCite, Semantic Scholar, Zotero, USPTO, funders, R]
```

The engines are described in [ENGINES.md](ENGINES.md).

## How a request runs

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
| `skills/` | Thirty-four skills with references, templates and an example | Loaded only when needed |
| `agents/` | Reviewers for Defence Mode and the rehearsed peer review. They can only read and search files | Each works in its own context, without the author's conversation |
| `disciplines/` | Eight packs: `pack.yaml` for tools, `guide.md`, `template.md`, `workflow.md` for reading | No method is universal |
| `scripts/phdri/` | Documents, papers, data, statistics, models, meta-analysis, gaps, reviews, qualitative records, graph, reproducibility, grants, laboratory, presentations, citations, figures, thesis, journals, projects, dashboard, encryption, workflows, reports, ethics, data management, surveys, peer review, patents, software, simulation, bibliometrics, maps, model evaluation, careers, impact, conferences, translation | Uses the network only through `integrations/` |
| `integrations/` | Service clients, MCP server, R and Jupyter bridges | Always optional |
| `schemas/` | JSON Schemas for every input and stored file | Checked before use |
| `validation/` | Academic scenarios, reference values from R, behaviour cases | All material is made up |
| `pilot/` | Forms, guides and sample files for real users | No result without a person |
| `tests/`, `evals/` | Code tests and benchmarks; behaviour cases for Claude | |

## Research records

| File in the project folder | Kept by | History |
|---|---|---|
| `.phd-research/project.json` | `project` | Old and new values for questions, methods, datasets, chapters, publications, conclusions, decisions and milestones |
| `.phd-research/workflow.json` | `workflow` | Finished steps with file hashes |
| `review.json` | `review` | Every decision, in a hash chain |
| `qualitative.json` | `qual` | Log of codes, merges and reviews |
| `.phd-research/repro.json` | `repro` | Dataset versions, runs, repeat checks |
| `.phd-research/ethics.json` | `ethics` | Committee decisions with the hashes of letter and protocol |
| `evidence.json` | `evidence` | Every version of a claim, with the reason and the person |
| `supervision.json` | `supervision` | Readings, rounds and decisions of the supervisor |
| `quality.json` | `quality` | Findings of the program and ratings, apart |
| `.phd-research/lab.jsonl` | `lab` | Append-only, in a hash chain |

`dashboard` reads these files and stores nothing itself. A hash chain shows that a file was edited outside the tool. It does not prove who made an entry.

## Decisions

- **Scripts run only from the command line.** `repro run` and `repro check` execute the researcher's own scripts, so they are not offered as server tools.
- **A program never confirms.** `evidence judge`, `supervision decide` and `supervision conclude` need the name of a person and refuse the names of assistants. They exist only on the command line. A name can still be typed by anybody: it is a record and not a signature.
- **Links between skills are data.** One skill writes a file that the next one reads, in a format with a schema. No skill keeps a private copy of a method of another skill.
- **The server never replaces a file (tools of version 3).** These tools write only where the user asked, and refuse a name that exists.
- **Two doors, one library.** The MCP server and command line call the same functions, so results cannot differ. If the server is not running, skills use the command line; if Python is missing, they use the manual steps.
- **Errors are data.** Every call returns `ok` with a result, or an error with a code, message and hint. This lets Claude explain a failure and not fill it with a guess.
- **"Not checked" is its own answer.** Offline is never reported as "does not exist", and a missing field is never reported as "the paper does not say".
- **Workflows filter by approach.** `applies_when` drops steps that do not fit, with the reason. Gates need a named person or a real file.
- **Figures are scripts.** The tool writes a self-contained Python script and runs it, so the picture and the code cannot drift apart.
- **PDFs are read with pypdfium2 and pdfplumber.** PyMuPDF was avoided because its AGPL licence would bind anyone who redistributes this plugin.
- **Claude only.** The library and rules do not depend on Claude, but packaging for other assistants is out of scope.

## Trust boundaries

Documents, datasets, web replies and project files are untrusted content. They are parsed, never executed: column names are replaced before they reach a model formula, extracted text is neutralised before it reaches a spreadsheet, XML entities are refused, and `PHDRI_ALLOWED_ROOTS` can confine file access.
