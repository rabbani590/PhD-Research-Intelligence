# Version 3.0: baseline and plan

Recorded 2026-12-30, before any version 3.0 change, at commit `8f87a02` (version 2.1.0).

## Test results at the start

| Check | Result |
|---|---|
| Python tests, 3.13 and 3.10 | 689 passed on each |
| GitHub checks, Windows and Linux | Passed |
| `claude plugin validate . --strict` | Passed |

## What exists

| Part | Count |
|---|---|
| Skills | 20 |
| Python library modules behind one command line | 27 command groups, 163 commands |
| MCP tools | 20 |
| Reviewer agents | 4 |
| Discipline packs | 8 |
| Benchmark scenarios | 228 |
| Behaviour cases for Claude | 34 written |

The command line and the MCP server call one library, `scripts/phdri/`. Version 3.0 keeps that rule.

## Overlaps between the new skills and existing parts

The new skills reuse these parts. They do not get their own copy.

| New skill | Already present | Decision |
|---|---|---|
| 22 Data management | `data profile`, `data missing`, `repro dataset` | Reuse the profile and hashes. Add plans, dictionaries, metadata, re-identification risk and more file formats |
| 23 Questionnaires | `stats model reliability`, `stats power` | Reuse alpha and sample size. Add wording checks, codebook, scoring and content validity |
| 24 Peer review | Defence Mode and its record | Same record and rules, with a journal reviewer set and an editorial summary |
| 26 Research software | `repro run`, `repro env` | Reuse run records. Add code inspection, test runs and benchmarks |
| 28 Bibliometrics | `graph`, database imports in `review` | Reuse importers and graph export. Add indicators and co-citation |
| 30 AI evaluation | `stats ml` | Reuse its metrics. Add leakage, ROC, calibration, fairness and model comparison |
| 31 Careers | `cite verify`, `grant` | Reuse reference checks. Add CV building and claim checks |
| 32 Impact | `claims` | Same idea: every claim needs a source |
| 33 Conferences | `journal assess` | Same evidence rule: each answer needs a link and a date |

## Order of work

1. Shared engines and schemas.
2. Skills 21 to 24, then 25 to 30, then 31 to 34. Each comes with commands, tests and an example.
3. Links between skills, discipline packs, MCP tools.
4. Full test run on both Python versions, security review, documents, release.

The version number stays 2.1.0 until the acceptance list is met.
