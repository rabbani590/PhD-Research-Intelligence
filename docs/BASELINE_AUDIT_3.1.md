# Baseline audit before version 3.1

30 December 2026, version 3.0.0 (commit 7938d81), before any change for 3.1. Made by the assistant that wrote the plugin, so it is not independent. Every figure comes from a run or a probe on that day, not from the documents.

## What is there

| Part | Found | How it was checked |
|---|---|---|
| Skills | 34, each with instructions, references, templates and an example. No paragraph is repeated between skills | Script over all files |
| Discipline packs | 8, each with settings for skills 21 to 34 | Schema and test |
| Commands | 41 groups, 263 commands | Counted from the real parser |
| MCP server | 37 tools | Listed over a real connection |
| Library | 17,000 lines of Python in one package used by the commands and the server | Counted |
| Workflows, schemas, reviewer agents | 11, 28, 6 | Counted, schemas checked |
| Unused modules, `TODO` marks, broken links between pages | None | Search |

Architecture: skills hold the instructions, one Python library holds the calculations and rules, and the command line and the MCP server are thin layers over it. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Tests as run

| Run | Result |
|---|---|
| All tests, Python 3.13 | 1,003 passed, 0 failed, 0 skipped, 66 seconds |
| Statement coverage | 84% (14,705 statements). Lowest: `software.py` 71%, `simulate.py` 72%, `geo.py` 73%. `figure_template.py` shows 0% because it runs in a separate process |
| Benchmark scenarios | 363 |
| Behaviour cases for Claude | 52 written, 0 ever run: no Claude sign-in in the build container |
| Bandit | 0 high, 5 medium, each read and harmless |

## Gaps

| # | Gap | Evidence | Weight |
|---|---|---|---|
| 1 | Claude's behaviour with the skills has never been measured, and no program collects the results | `evals/results` does not exist | High |
| 2 | Scenarios are not tied to disciplines or to research objectives, and have no integrity requirement or failure condition | Only 8 of 363 name a discipline | High |
| 3 | The claim ledger has no verification status, no sources of its own, no contradictions and no history. A quotation is not compared with the source | `claim-ledger.schema.json` | High |
| 4 | No supervisor review of a whole thesis with weights and a report. Skill 12 reviews chapters by instructions only | Skill 12 | High |
| 5 | t-tests, chi-square, Kruskal-Wallis, Friedman, Spearman, logistic regression, factorial ANOVA and others are compared with R only on small or single data sets | `test_stats.py` | Medium |
| 6 | No feedback route for scholars and supervisors | Nothing found | Medium |
| 7 | GitHub checks run tests only: no dependency scan, no static analysis, no coverage limit, no release gate | `tests.yml` | Medium |
| 8 | No threat model, no test report for security, no page on keeping and deleting data | `docs/` | Medium |

## Security probes

Twenty hostile inputs were given to the real program.

| Probe | Result |
|---|---|
| Word file that asks for `/etc/passwd` (XXE), entity bomb, archive with `../` paths | Refused or read safely. Nothing was written outside |
| PNG bomb, file over the limit, wrong type, `/proc` and `/dev` paths, path outside the allowed folders | Refused |
| Text of 400,000 words with endless brackets | Read in under one second |
| **Excel file as a dataset** | **Weakness:** `data profile` and `stats` do not use the size and expansion limits that `doc extract` uses |
| **PDF with a page 5 metres wide** | **Weakness:** the page is drawn at full size for OCR and can use all memory |
| **JSON nested 200,000 deep** | **Weakness:** reported as a bug in the plugin instead of a bad file |
| **YAML that expands without end** | **Weakness:** accepted by the reader and stopped only later, by the schema |
| **R bridge** | **Weakness:** API keys in the environment are passed to R, which does not need them |

## Integration limits

- Semantic Scholar often refuses requests without a key. The USPTO search has never been run live: it needs a key.
- MATLAB and Java outputs cannot be run here.
- The container cannot reach the scholarly services; a GitHub job makes the real requests.

## Recommendations, in order

1. Extend the claim ledger into a full evidence record with sources, quotations checked against the page, status and history (gap 3).
2. Write scenarios for all eight disciplines and nine research objectives, with integrity requirements (gap 2).
3. Add a runner that records which skill and tools Claude used, kept apart from the exact tests (gap 1).
4. Add Supervisor Review Mode to skill 12 (gap 4).
5. Compare every statistical test with R on random data (gap 5).
6. Close the five weaknesses and test each (security probes).
7. Add release gates to GitHub (gap 7), a pilot kit (gap 6) and the missing pages (gap 8).

Nothing has to be rebuilt.
