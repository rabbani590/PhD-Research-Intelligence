# API and integration documentation

Every integration is optional. Without a network connection or keys, the skills still work; lookups report that they were not done.

**What has been tested.** The clients pass tests against simulated replies, and `scripts/live_check.py` makes real requests from GitHub Actions: see the latest *live services* run. [AUDIT.md](AUDIT.md) has the results at release. Service limits below were read on 29 December 2026 and can change.

## MCP server

`integrations/mcp_server.py` runs locally over stdio and is started by `.mcp.json` when the plugin is enabled. It needs `mcp>=2,<3`. Claude Code starts it with `python`; set `PHDRI_PYTHON` to another interpreter (for example `python3`, or the path to a virtual environment) if needed.

| Tool | Purpose | Network | Writes files |
|---|---|---|---|
| `search_academic_papers` | Search OpenAlex, Crossref, Semantic Scholar, PubMed or Zotero | yes | no |
| `get_paper_metadata` | Metadata for a DOI or `PMID:…` | yes | no |
| `verify_doi` | Check that a DOI exists and matches its reference | yes | no |
| `extract_research_paper` | Draft record of one paper file | no | no |
| `compare_research_papers` | Side-by-side draft records | no | no |
| `generate_literature_matrix` | Matrix from a folder or corrected records | no | yes |
| `analyse_research_dataset` | Dataset profile and missing data | no | no |
| `run_statistical_test` | One test with effect size and interval | no | no |
| `generate_research_report` | Report with labelled, sourced claims | no | yes |
| `check_thesis_consistency` | Numbering, citations, objectives, template | no | no |
| `manage_research_milestones` | Local project record and its history | no | yes |
| `run_advanced_model` | One of 14 advanced models, with R code | no | no |
| `run_meta_analysis` | Pooled effect and checks | no | no |
| `analyse_research_gaps` | Contradictions and gaps with evidence | no | no |
| `read_systematic_review` | Status, conflicts, agreement, PRISMA counts, history | no | no |
| `read_qualitative_project` | Codebook, traced themes, quotation check | no | no |
| `explore_knowledge_graph` | Questions to a graph file | no | no |
| `check_grant_application` | Eligibility, budget, documents | no | no |
| `verify_research_files` | Changed or missing research files | no | no |
| `project_dashboard` | Project status from the records | no | if asked |
| `research_ethics_check` | What a study plan needs, consent document check, approval status | no | no |
| `generate_consent_document` | Draft of an ethics or consent document with marked gaps | no | yes |
| `create_data_management_plan` | Data management plan | no | yes |
| `validate_dataset_metadata` | Dataset record, FAIR list, decision on release | no | no |
| `generate_questionnaire` | Questionnaire check, and the form | no | if asked |
| `review_academic_manuscript` | Rehearsed peer review: start, status, readiness, report | no | yes |
| `search_patent_prior_art` | Search strings, landscape, claim table, USPTO search | only for the USPTO search | no |
| `analyse_research_software` | Code review without running the code | no | no |
| `benchmark_research_algorithm` | Comparison of recorded run times | no | no |
| `run_simulation_workflow` | Solve, test, calibrate and validate a model | no | if asked |
| `perform_bibliometric_analysis` | Overview, laws, networks and themes of exported records | no | no |
| `analyse_geospatial_dataset` | Checks, measures, spatial statistics and maps | no | if asked |
| `evaluate_ai_model` | Leakage, cross-validation, scores, groups | no | no |
| `prepare_academic_cv` | Record check, letter check, CV | no | if asked |
| `assess_research_impact` | Evidence matrix, impact report | no | if asked |
| `discover_academic_conferences` | Shortlist and evidence for calls that were found on the web | no | no |
| `translate_academic_document` | Protects, compares and aligns text for a translation | no | if asked |
| `trace_research_evidence` | Keeps claims, sources, passages and versions in one record | no | yes |
| `prepare_supervisor_review` | Prepares a supervisor's review in 13 areas | no | yes |
| `evaluate_research_output` | Evaluates a text on eight dimensions | no | yes |

**Permissions.** Tools marked "no" under *Writes files* are declared read-only to Claude. The 17 tools of version 3 write only to the path that you give and refuse a path that exists. `PHDRI_ALLOWED_ROOTS` limits every tool to the folders you name. No tool publishes, submits, uploads or sends anything.

Decisions in a review, codes, laboratory entries, encryption and running scripts are available from the command line only. They need a named person, a passphrase or trust in a script.

Every tool returns `{"ok": true, "result": …}` or `{"ok": false, "error": {"code", "message", "hint"}}`.

### Error codes

| Code | Meaning | What to do |
|---|---|---|
| `offline` | `PHDRI_OFFLINE` is set | Unset it, or continue without lookups |
| `network_error` | No connection after four attempts | Check connection or proxy |
| `rate_limited` | The service asked for a pause | Wait, or add a key |
| `auth_failed` | Key refused, or client blocked | Check or remove the key |
| `file_exists`, `would_overwrite` | The file exists and was not changed | Choose another name |
| `not_finite`, `solver_failed` | A simulation gave no usable number or took too long | Check units, signs and starting values |
| `not_found` | The service answered: no such record | Check the identifier |
| `service_error` | The service failed or sent an unreadable reply | Try later |
| `missing_dependency` | A Python package is absent | Run the command in `hint` |
| `file_not_found`, `path_not_allowed`, `unsupported_type`, `corrupt_file`, `password_protected` | File problems | Follow `hint` |
| `invalid_input`, `unexpected_input` | Wrong or missing parameter, or a value of the wrong kind | Correct it |
| `history_changed`, `record_damaged`, `record_altered` | A record was edited outside the tool or is incomplete | Restore a backup |
| `passphrase_required`, `wrong_passphrase` | Encryption | Type the passphrase in your own terminal |

A failed lookup gives a reference the status `unverified`. Only a clear answer from the DOI system gives `not_found`.

## Settings

Set these as environment variables before starting Claude Code.

| Variable | Use |
|---|---|
| `PHDRI_OFFLINE=1` | Block all network calls (a local Zotero app is still allowed) |
| `PHDRI_CONTACT_EMAIL` | Shared with Crossref and NCBI only if you set it |
| `PHDRI_CACHE_DIR` | Keep replies for 7 days in this folder. Search terms and results are stored there, keys are not |
| `PHDRI_ALLOWED_ROOTS` | Limit file access to these folders (separate with `;` on Windows, `:` elsewhere) |
| `PHDRI_MAX_FILE_MB` | Largest document read, default 100 |
| `PHDRI_PASSPHRASE` | Passphrase for the `secure` commands, if you do not want to type it. Set it only in your own terminal |
| `PHDRI_DEBUG=1` | Show the full error trace of a command |
| `USPTO_API_KEY` | Free key for searching US patent applications |
| `OPENALEX_API_KEY`, `NCBI_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`, `ZOTERO_API_KEY`, `ZOTERO_LIBRARY` | See below |

`PHDRI_MAX_FILE_MB`, `PHDRI_PASSPHRASE` and `PHDRI_DEBUG` apply to the command line. For a larger file limit in the server, add `PHDRI_MAX_FILE_MB` to the `env` block of `.mcp.json`.

## Network behaviour

Requests to one service are spaced apart. Replies 429 and 5xx, and connection failures, are retried up to three times with growing waits, or the wait the service asks for if that is 20 seconds or less. Timeouts are 5 seconds to connect and 20 to read. Keys go in headers, except for NCBI, which requires a URL parameter; they are never written to error messages or the cache. Only search terms and identifiers are sent.

## Services

### Crossref
- **Use:** metadata and DOI verification. No account needed.
- **Limits:** public pool 5 requests/second, 1 at a time. With a contact email ("polite" pool) 10/second, 3 at a time. This client sends at most 4/second, one at a time.
- **Failures:** 429 too fast, 403 blocked. Crossref asks clients to include a contact email.
- **Retractions:** taken from `updated-by` notices and title prefixes. No flag does not prove that a paper stands.
- **Licence:** most metadata is described by Crossref as free to reuse; abstracts can carry publisher copyright.
- [Access and authentication](https://crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)

### OpenAlex
- **Use:** default search. Works without a key; a free key raises the daily budget tenfold.
- **Limits:** 10 requests/second without a key (1/second for simple searches), 30 with a free key, plus a daily budget. A search costs $0.001 of budget, a single lookup nothing.
- **Failures:** 429 when the budget or rate is used up; 403 `key_not_activated` before the key's email is confirmed.
- **Licence:** CC0.
- [Authentication](https://help.openalex.org/api/authentication/), [overview](https://help.openalex.org/api/)

### PubMed (NCBI E-utilities)
- **Use:** biomedical search and abstracts.
- **Limits:** 3 requests/second per IP address without a key, 10 with one. This client sends at most 2.5/second.
- **Licence:** abstracts can be under publisher copyright; follow NCBI's policies. The main NCBI usage page could not be opened during the build, so the limits come from NCBI's announcement below.
- [New API keys for the E-utilities](https://ncbiinsights.ncbi.nlm.nih.gov/2017/11/02/new-api-keys-for-the-e-utilities), [usage guidelines (not read)](https://www.ncbi.nlm.nih.gov/books/NBK25497/)

### Semantic Scholar
- **Use:** fallback search. Without a key, all anonymous users share one pool and refusals are common. A new key allows 1 request/second and is sent as `x-api-key`.
- **Licence:** non-commercial research and education. Public use must link to semanticscholar.org with `utm_source=api`, and public displays must show the name and logo. Data may not be resold or redistributed. Read the licence before building a public product on this data.
- [Overview](https://semanticscholar.org/product/api), [licence](https://api.semanticscholar.org/license), [tutorial](https://webflow.semanticscholar.org/product/api/tutorial)

### DOI system (doi.org)
- **Use:** finds the registration agency when Crossref has no record, then reads metadata from it. This keeps DataCite DOIs (datasets, theses, preprints) from being reported as false.
- **Limits:** none found in the page read; the client waits 0.3 seconds between calls.
- [Resolution documentation](https://www.doi.org/the-identifier/resources/factsheets/doi-resolution-documentation)

### Grants.gov, NIH RePORTER, OpenAlex awards
- **Use:** open calls in the United States, funded NIH projects, and awards named in publications. No key is needed.
- **Limits:** they do not cover most countries' funders. A search result is a lead; read the call itself.

### USPTO Open Data Portal
- **Use:** US patent applications, with `patent search`. A free key is needed (`USPTO_API_KEY`).
- **Limits:** only the United States. For other offices, use the search strings from `patent plan` and import the export.
- [Open Data Portal](https://data.uspto.gov)

### Zotero
- **Use:** read-only search of your own library.
- **Desktop app:** in Zotero, open Settings, Advanced, and allow other applications to communicate with Zotero. No key is needed.
- **Web library:** set `ZOTERO_API_KEY` (create a read-only key) and `ZOTERO_LIBRARY` as `users/<id>` or `groups/<id>`.
- **Limits:** the service sends `Backoff` or `Retry-After` when it wants a pause.
- [Web API](https://www.zotero.org/support/dev/web_api/v3/basics), [local API](https://www.zotero.org/support/dev/web_api/v3/local_api)

### R
`confirm_in_r` on `run_statistical_test` repeats a test in R when `Rscript` is on the PATH. `--r-check`, `stats verify-r` and `meta verify-r` do the same from the command line. They run only code generated by this project, on CSV files. Your own R scripts run only if you name them in `repro run`.

### Jupyter
`integrations.jupyter.write_notebook(dataset, analyses, out)` writes a notebook that repeats an analysis. It contains no results until you run it and stops if the dataset has changed.

## Check after installation

Ask Claude: "Verify DOI 10.1038/nature14539" and "Search PubMed for vitamin D and falls, five results". Each should name the service that answered. If a service fails, the error code above says why.
