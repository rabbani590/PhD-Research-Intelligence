# Audit of version 1.0.0

Date: 29 December 2026. **This audit was done by the same assistant that built the repository, so it is not independent.** A review by a methodologist and by a developer who did not write it is still needed.

**Overall maturity: 6.5 out of 10.** The tools are tested and work on clean Windows and Linux machines. The score is held down by three things: Claude's behaviour with the skills has not been measured, no doctoral researcher has used it yet, and paper extraction is pattern-based.

## Problems found and fixed

| # | Problem | File | Impact | Fix | Check |
|---|---|---|---|---|---|
| 1 | Journal assessment crashed on the input format that its skill documents | `scripts/phdri/journals.py` | Feature unusable from the skill | Accepts the documented list | Benchmarks JO01, JO02 |
| 2 | PubMed dates arrive without spaces, so publication years were lost | `integrations/pubmed.py` | References without years; found only with real requests | Reads the year field | `test_pubmed_year_in_compact_xml`, live check |
| 3 | Two discipline packs had invalid entries and could not load | `disciplines/arts-humanities`, `social-sciences` | No guidance in two fields | Corrected | `test_eight_packs_are_complete` |
| 4 | The documented `private` setting on notes was ignored (notes stayed private by default) | `scripts/phdri/project.py` | A note meant to be shared stayed hidden | Setting now works both ways | `test_private_flag_controls_what_the_supervisor_sees` |
| 5 | The permissions table promised more than the software allowed | `skills/12-supervisor-assistant` | Wrong expectations | Table matches the software | Read against the code |
| 6 | Missing-value codes such as -99 were not always reported | `scripts/phdri/datasets.py` | Wrong averages | New rule based on the remaining values | Benchmark DA01 |
| 7 | Titles on several lines were cut; interview counts and themes were missed | `scripts/phdri/papers.py` | Poor records for qualitative papers | Uses type size and more wording | `test_two_column_qualitative_paper` |
| 8 | A heading could merge with an author's name | `scripts/phdri/citations.py` | False "missing reference" | Headings removed first | `test_heading_does_not_join_the_next_author` |
| 9 | R and Jupyter tools existed but no skill could reach the notebook | `scripts/phd.py`, skill 05 | Promised support missing | Commands added | Commands parse; bridges tested |
| 10 | The status `resolved` was not explained | `core/citation-validation.md` | Unclear result | Defined | Read |
| 11 | Tests needed a package not listed | `requirements-dev.txt` | Failed on clean machines | Listed | GitHub Actions |

## Test execution

| Run | Result |
|---|---|
| Automated tests, development machine (Linux, Python 3.13, with Tesseract and R) | 267 passed, including 64 benchmark scenarios |
| Automated tests, GitHub Actions (Windows and Linux, Python 3.10 and 3.13) | All four combinations passed. Windows skips the tests that need R or Tesseract when they are absent |
| Live requests from GitHub Actions | 9 of 10 passed. Semantic Scholar refused the request because of its shared limit |
| `claude plugin validate --strict` | Passed for the plugin and marketplace |
| Install from the marketplace into a clean Claude configuration | Passed: 12 skills and 1 server found |
| Statement coverage | 73% as measured. The MCP server and figure code run in separate processes, which the measurement counts as 0% |
| Behaviour evaluations (18 cases) | **Not run.** The build environment has no Claude sign-in. All 18 stopped at authentication, so there is no result |
| SPSS syntax, Zotero, claude.ai upload | **Not run** |

## Technical assessment

| Area | Finding | Evidence |
|---|---|---|
| Architecture | One library behind two entry points; shared rules stated once | `docs/ARCHITECTURE.md` |
| Citation checks | Right on a real, mismatched, invented, retracted and DataCite DOI | Live run |
| Statistics | Matches published values (iris, R sleep data, Fisher's tea test) and R for 11 tests | `tests/test_stats.py` |
| Document processing | Text, two-column, scanned, encrypted and damaged files handled. Real publisher PDFs vary more than the generated test files | `tests/test_documents.py` |
| Claude packaging | Valid and installable. Whether Claude picks the right skill is unmeasured | Above |
| ChatGPT | Removed from scope by the owner | |
| Documentation | Every documented command is checked against the real parser | `tests/test_repository.py` |

## Academic assessment

- **Methods:** guidance separates approaches, and tests confirm that interpretive and theoretical work is not pushed into statistics. No subject expert has reviewed the eight packs. Reporting guideline names were written from the assistant's knowledge and were not looked up one by one.
- **Gap identification:** honest about search strength, but only as good as the coding of the studies. An empty cell is not a contribution.
- **Missing methods:** mixed models, survival, factor analysis, SEM, time series, Bayesian analysis, pooled meta-analysis.
- **Citation styles:** the common source types are covered. Legal, archival, standards and non-English conventions need hand checking. MLA and Harvard variants differ between universities.

## Security and privacy assessment

| Risk | Control | Remaining risk |
|---|---|---|
| Instructions hidden in papers | Flagged by pattern; Claude told to treat text as data | New wording will pass the filter |
| Malicious files | Size limits, entity attacks refused, formulas neutralised, optional folder limit | Flaws in third-party parsers. Keep packages updated |
| Leak of unpublished ideas | Only search terms leave; offline switch | A search term can itself reveal an idea |
| Personal data | Columns flagged | Names in free text are not found |
| Roles | Enforced by command, with a history | Not a login; the file is readable by anyone with access |
| Dependencies | Minimum versions only | Not locked to exact versions |

## Roadmap

1. **Run the 18 behaviour evaluations** and correct skill descriptions that do not trigger: `claude plugin eval . --runs 3`.
2. **Try it on real work:** 20 published PDFs from different publishers, scored field by field.
3. **Expert review** of each discipline pack.
4. Add pooled meta-analysis, mixed models and reliability analysis, each checked against R.
5. Lock dependency versions, and measure coverage across processes.
6. Test with a real Zotero library, a Semantic Scholar key and SPSS.
