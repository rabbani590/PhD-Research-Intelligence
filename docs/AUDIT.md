# Audit

The present state is in the [acceptance report](ACCEPTANCE_REPORT.md), and that of version 3.0 in the [readiness report](V3_READINESS.md) and the [security review](SECURITY_AUDIT.md). The checks below were made for version 2.1.0 on the first 20 skills. Their tests still run on every push.

## Checks for the skills of version 3.0

| Check | Result |
|---|---|
| Moran's I, hot spots and zonal means against PySAL, esda and rasterio | Same values |
| Map accuracy example of Olofsson and others (2014) | Reproduced: 235,086 ± 68,418 ha, overall accuracy 0.95 |
| Grid convergence example with a known answer | Reproduced |
| Sobol indices of the Ishigami function | Close to theory |
| AUC standard error (DeLong) against a bootstrap | 0.0338 and 0.0344 |
| Public Scopus export of 255 records on gambling harms | Read in full. This check showed that citation counts in RIS notes were ignored; now 209 records have one |
| OpenAlex collection for bibliometrics | Real request on GitHub: passed |
| Starter projects in Python, C, C++ and R | Built, tests passed. Java and MATLAB: tools not available here |
| Translation checks | Five kinds of planted error found in a German text. Correct German and Hindi texts gave no false alarm |
| US patent search | **Not run**: it needs a key |
| Claude's behaviour with the new skills, expert review, real projects | **Not done** |

# Audit of version 2.1.0

Date: 30 December 2026. **This audit was done by the same assistant that built the repository, so it is not independent.** The audit of version 1.0 is in the git history of this file.

**Overall maturity: 7 out of 10.** The calculations and records are tested well. The score is held down by what tests cannot show: Claude's behaviour with the twenty skills has not been measured, no researcher has used it on real work, no subject expert has reviewed it, and paper extraction misses about one abstract in five on published PDFs.

## Test execution

| Run | Result |
|---|---|
| Automated tests, Linux, Python 3.10 and 3.13, with Tesseract and R | 689 passed, 0 failed, including 228 benchmark scenarios (164 new) |
| Automated tests on Windows and Linux | Run on every push: [Actions](https://github.com/rabbani590/phd-research-intelligence/actions/workflows/tests.yml). Tests that need R or Tesseract are skipped where these are absent |
| Real requests to public services | 13 of 14 passed. Semantic Scholar refused because of its shared limit |
| Comparison with R | SEM against lavaan on two published datasets; mixed models, survival, factor analysis, reliability, Bayes factor, ARIMA and meta-analysis against their usual packages. All agreed within the tolerances in the tests |
| Damaged input | 1,386 calls with empty, wrong or binary files, and about 8,000 calls with one value removed or replaced. Each crash found was turned into a clear error. Successful answers in these runs were not reviewed one by one |
| Statement coverage | 84% as measured. Code that runs in separate processes counts as 0% |
| `claude plugin validate --strict` | Passed |
| Behaviour evaluations (34 cases) | **Not run.** They need a Claude sign-in |
| Paper extraction on 29 published articles that were not used to improve it | Title right in 29 of 29, DOI in 27, abstract in 23 (at least 90% of the same words). On the 30 used for improvement: 30, 30, and 26 of 28. After the first look at the 29, one rule was added that rejects cut-off DOIs; before it, 26 |
| Import of 22 real export files (Scopus, Web of Science, PubMed, Embase, Ovid, ProQuest, EndNote, Zotero) | All 267 records read, each with a title and year. One table without a title column was refused, as intended. This check led to four corrections |
| Replay of a published review with 7,360 search records | 5,612 unique records; the authors report 5,619. See [Systematic review](SYSTEMATIC_REVIEW.md) |
| Data of 13 published meta-analyses | 96 analyses agree with metafor to at least six digits; two published results reproduced |
| Defence Mode on one made-up study with 14 planted problems | One run with four separate Claude reviewers: 34 challenges on 14 points. All 14 problems were raised, no proper part was attacked, and no quotation was refused. The study was written for this test and its problems are fairly plain, so this says little about a real thesis |
| SPSS syntax in GNU PSPP | See [Statistical methods](STATISTICAL_METHODS.md) |
| Documented commands | Every command in the 20 skills was started with example files. No wrong command was found. Those that need the network are covered by the live checks |
| IBM SPSS, a private Zotero library, upload to claude.ai | **Not run** |
| Expert review in any discipline | **Not done** |

## Problems found and fixed in this version

| Problem | Impact | Check |
|---|---|---|
| Eight of 1,755 records removed as duplicates in the replayed review were different articles that shared a wrong or cut-off DOI | Studies could be lost from a review | `test_a_wrong_doi_does_not_join_two_studies` |
| Abstracts were missed in 18 of 28 published papers, and 12 of 30 DOIs | Weak drafts from real PDFs | `scripts/extraction_check.py` |
| Year lost in EndNote and Web of Science exports that give a month first | Wrong duplicate checks | `test_tagged_text_exports` |
| Meta-analysis did not start on Python 3.10 | Feature unusable on the oldest supported version; tests on GitHub failed for one commit | Tests on 3.10 |
| Automatic separator guess split one-column CSV files at a letter (also in 1.0) | Wrong columns | `tests/test_stats.py` |
| Mixed models warned of a singular fit without cause, and failed when groups did not differ | Misleading output | `tests/test_models.py` |
| Factor rotation differed from R | Slightly different loadings | Compared with `factanal` |
| Time-series standard errors differed from R | Different intervals | Compared with `arima` |
| Quotation check failed for files without page numbers | Word files could not be verified | `tests/test_gapengine.py` |
| An emptied laboratory record crashed the check | Loss of the record was not explained | `test_damaged_records_give_a_clear_error` |
| Quotation marks in a file name were not escaped in the R code for meta-analysis | Broken or altered R code | Read and run |
| `repro check` could wait for keyboard input that never came | Command hung | Input is closed |
| Input of the wrong shape was reported as a bug | Confusing message | Same damaged-input runs |

## Assessment

| Area | Finding |
|---|---|
| Architecture | One library behind the command line and server. New command groups are found by themselves |
| Compatibility | Version 1 tests still pass, and version 1 project files open unchanged |
| Statistics | Strongest part. Agreement on test data is not proof for every dataset |
| Research gaps | Cannot call an empty search a gap: confidence stays weak without a targeted search. Quality still depends on the coding of the papers |
| Records | Edits outside the tool are detected in reviews and laboratory records, not in the project file |
| Skills | Complete and valid. Whether Claude picks the right one among twenty is unmeasured, and similar skills (02 and 14, 05 and 15) are the likeliest to be confused |
| Gap grades | The points and ceilings are this project's own design. They have not been compared with experts' judgement |
| Defence Mode | The program can check that a challenge rests on the text, not that it is right. Four reviewers of one model can share a blind spot |
| Domain guidance | Written from general knowledge. Laboratory, grant and discipline guidance needs an expert most |

## Security and privacy

| Risk | Control | Remaining risk |
|---|---|---|
| Instructions hidden in papers | Flagged by pattern; Claude told to treat text as data | New wording will pass the filter |
| Private notes reaching the supervisor | Hidden by role; not present in the shared copy or in histories | An unlocked record is readable by anyone with the folder |
| Encryption | scrypt and Fernet from a maintained library; the result is read back before the original is removed | Not reviewed by a specialist. A forgotten passphrase means loss. Deletion is not secure erasure |
| Running scripts | Only from the command line and only the researcher's own | `repro` does not isolate a script |
| Participants' data | Pseudonym map, warnings for likely identifiers | Names in free text can be missed |
| Dependencies | Minimum versions | Not locked |

What comes next is in the [roadmap](V2_ROADMAP.md).
