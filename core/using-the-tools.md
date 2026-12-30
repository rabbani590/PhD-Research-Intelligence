# Using the tools

Every skill works by reasoning and templates alone. The tools add checked computation and extraction.

**Command line** (needs Python 3.10+ and `requirements.txt`):

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" <group> <command> [options]
```

Run `phd.py --help` or `phd.py <group> --help` for options. Every command prints JSON: `{"ok": true, "result": …}` or `{"ok": false, "error": {"code", "message", "hint"}}`.

Paths on this page such as `schemas/…` and `templates/…` start at the plugin folder, `${CLAUDE_PLUGIN_ROOT}`.

| Group | Commands |
|---|---|
| `doc` | `extract`, `figures` |
| `paper` | `analyse`, `batch`, `compare` |
| `lit` | `strategy`, `dedupe`, `prisma`, `matrix`, `gaps`, `kappa` |
| `gap` | `extract`, `contradictions`, `analyse`, `verify`, `report` |
| `cite` | `doi`, `verify`, `format`, `check`, `dupes` |
| `search` | `papers` |
| `data` | `profile`, `clean`, `missing` |
| `stats` | `run`, `reported`, `power`, `code`, `verify-r`, `notebook`, `ml`, `model`, `model-list`, `model-code` |
| `meta` | `measures`, `run`, `figures`, `code`, `verify-r` |
| `viz` | `render` |
| `thesis` | `check` |
| `journal` | `match`, `assess` |
| `project` | `init`, `show`, `add`, `update`, `history`, `report`, `share`, `export`, `erase` |
| `dashboard` | `data`, `build` |
| `secure` | `encrypt`, `decrypt`, `lock`, `unlock` (the user types the passphrase in their own terminal) |
| `workflow` | `list`, `plan`, `status`, `complete` |
| `discipline` | `list`, `show`, `fit`, `setting` |
| `review` | Systematic review record: import, screen, resolve, extract, counts (`review --help`) |
| `qual` | Qualitative record: transcripts, codebook, coding, themes, quotations (`qual --help`) |
| `graph` | Research map: build, query, export (`graph --help`) |
| `repro` | Dataset versions, run log, re-run check (`repro --help`) |
| `grant` | Opportunities, eligibility, budget, requirements (`grant --help`) |
| `lab` | Notebook, protocols, equipment, samples (`lab --help`) |
| `present` | Decks, posters, slide review (`present --help`) |
| `defence` | Challenge a manuscript before submission (`defence --help`) |
| `ethics` | `check`, `draft`, `consent`, `record`, `status` |
| `rdm` | `dictionary`, `quality`, `risk`, `deidentify`, `metadata`, `fair`, `plan`, `release` |
| `survey` | `check`, `codebook`, `form`, `validity`, `pilot`, `score`, `sample` |
| `peer` | `start`, `add`, `answer`, `judge`, `revise`, `status`, `assess`, `report` |
| `patent` | `plan`, `search`, `landscape`, `records`, `families`, `claims`, `compare`, `disclosure` |
| `software` | `inspect`, `test`, `bench`, `times`, `new` |
| `sim` | `plan`, `run`, `sensitivity`, `uncertainty`, `calibrate`, `validate`, `compare`, `grid`, `code` |
| `biblio` | `fetch`, `overview`, `laws`, `network`, `evolution` |
| `geo` | `check`, `convert`, `mask`, `measure`, `join`, `moran`, `pattern`, `blocks`, `surface`, `index`, `zones`, `accuracy`, `map` |
| `ai` | `check`, `split`, `cv`, `test`, `scores`, `groups`, `runs`, `explain`, `report` |
| `career` | `start`, `check`, `cv`, `support`, `match`, `interview` |
| `impact` | `matrix`, `indicators`, `report`, `plan` |
| `conference` | `assess`, `shortlist`, `checklist`, `partners`, `proposal` |
| `translate` | `protect`, `restore`, `terms`, `pull`, `push`, `check`, `bilingual` |
| `evidence` | `start`, `add`, `check`, `judge`, `revise`, `status`, `trace`, `coverage`, `ledger`, `report` |
| `supervision` | `start`, `add`, `decide`, `revise`, `conclude`, `status`, `report` |
| `quality` | `start`, `rate`, `show`, `report` |
| `pilot` | `form`, `collect`, `summary`, `issue`, `withdraw`, `report` |
| `claims` | `check` |
| `report` | `build` |

**MCP server** `phd-research`: the same functions as tools, when connected.

`phd.py` in the skills is short for the full command above. On Mac and Linux use `python3` if `python` is missing. On Windows, put JSON in a file and pass `@file.json`, for example `--params @params.json`.

**Input files** (UTF-8 JSON):

| Command | Shape |
|---|---|
| `lit dedupe`, `lit matrix` | List of records: `[{"title": "", "year": 2024, "doi": "", "authors": "", "design": "", "sample": "", "findings": ""}]`. `matrix` also accepts the `records` from `paper batch`. Any extra field becomes a column |
| `lit gaps` | `{"studies": [{"id": "", "population": "", "method": ""}], "dimensions": ["population", "method"], "expected": {}, "search_log": [{"database": "", "query": "", "date": "YYYY-MM-DD", "hits": 0}]}` |
| `gap analyse`, `gap contradictions`, `gap verify` | `schemas/gap-evidence.schema.json`; start from `gap extract` or `templates/project/gap-evidence.json` |
| `cite verify`, `cite format`, `cite check` | `.bib`, or JSON that follows `schemas/reference.schema.json` |
| `claims check` | `schemas/claim-ledger.schema.json` |
| `evidence add`, `supervision add`, `quality rate` | `schemas/evidence-input`, `supervision`, `quality-rating` (`.schema.json`) |
| `report build` | `schemas/report.schema.json`; start from `templates/report/report-spec.json`. A paragraph with a numeric result is refused unless the number is in the claim ledger or the paragraph is marked `ILLUSTRATIVE` (an invented example). `SIMULATED` marks results of a model that was run, and these need their source |
| `journal assess` | `{"journal": "", "issn": "", "checks": [{"id": "", "answer": "yes", "source": "https://…", "checked_on": "YYYY-MM-DD"}]}` |
| `viz render` | `schemas/viz.schema.json` |
| `ethics check`, `ethics draft` | `schemas/ethics-plan.schema.json` |
| `rdm quality`; `rdm metadata`, `rdm fair`, `rdm release`; `rdm plan` | `schemas/data-dictionary`, `dataset-metadata`, `dmp` (`.schema.json`) |
| `survey` commands | `schemas/questionnaire.schema.json` |
| `patent plan`, `patent compare`, `patent disclosure` | `schemas/invention.schema.json` |
| `sim` commands | `schemas/simulation.schema.json` |
| `career`, `impact`, `conference` commands | `schemas/career`, `impact`, `conference` (`.schema.json`) |

Output of one skill is input for the next: scores from `survey score` go into `stats run`; exports read by `biblio` also serve `conference partners` and `impact indicators`; `patent records` goes into `graph build`; `rdm release` reads the ethics record and the dataset versions of `repro`.

`workflow plan … --save DIR` stores a plan; `workflow status` and `workflow complete` need a stored plan. Add `--human` or `--no-human` to settle whether the ethics step applies.

Rules:

- If a tool fails, report the error's meaning and hint. Do not substitute a remembered or estimated value.
- If Python packages are missing, offer the install command and continue with the manual procedure in the skill.
- Network use is optional. Only search terms and identifiers are sent out, never document text or data. Set `PHDRI_OFFLINE=1` to block all network calls.
- Ask before sending an unpublished title or idea as a search term if the user has said the work is confidential.
