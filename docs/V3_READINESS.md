# Version 3.0 readiness report

For the present version see the [acceptance report](ACCEPTANCE_REPORT.md). This page stays as it was at the release of 3.0.

30 December 2026. Written by the assistant that built the version, so it is not an independent judgement.

**Verdict: the software part is ready for release. No skill is called Production Ready**, because Claude's behaviour with the skills has not been measured, no subject expert has reviewed them, and nobody has used them on a real doctorate yet.

## Labels

| Label | Meaning here |
|---|---|
| Implemented | Instructions, references, templates, example, commands and settings for all fields exist |
| Partially Implemented | A part that was asked for is missing |
| Tested | Automated tests with known answers ran and passed |
| Not Tested | Nobody has checked it |
| Blocked | It could not be checked here, with the reason |
| Production Ready | Tested, measured with Claude, reviewed by an expert and used in real work |

## Skills 21 to 34

| Skill | Built | Commands and calculations | Claude's behaviour | Open point |
|---|---|---|---|---|
| 21 Research ethics | Implemented | Tested | Not Tested | Drafts have not been seen by a committee |
| 22 Data management | Implemented | Tested | Not Tested | No deposit in a real repository was made |
| 23 Questionnaires | Implemented | Tested | Not Tested | No real pilot |
| 24 Peer review | Implemented | Tested | Not Tested | The record and its rules are tested. The reviewers were tried in Defence Mode only |
| 25 Patents | Implemented | Tested | Not Tested | USPTO search Blocked: needs a key |
| 26 Research software | Implemented | Tested | Not Tested | Java and MATLAB starter projects Not Tested: tools absent |
| 27 Simulation | Implemented | Tested | Not Tested | MATLAB scripts Not Tested; R scripts parsed only |
| 28 Bibliometrics | Implemented | Tested | Not Tested | OpenAlex fetch Tested live on GitHub |
| 29 Maps | Implemented | Tested | Not Tested | Steps for QGIS, ArcGIS and Earth Engine Not Tested |
| 30 AI model evaluation | Implemented | Tested | Not Tested | SHAP ran in a separate environment, not in the test suite |
| 31 Career | Implemented | Tested | Not Tested | No real application |
| 32 Impact | Implemented | Tested | Not Tested | No real impact case |
| 33 Conferences | Implemented | Tested | Not Tested | Depends on web search by Claude |
| 34 Translation | Implemented | Tested | Not Tested | One German and one Hindi text were checked; no native reader has judged a translation |

Skills 1 to 20: Implemented and Tested as in version 2.1, with all their earlier tests passing. Claude's behaviour: Not Tested.

## Other parts

| Part | Status | Evidence |
|---|---|---|
| Ten shared engines | Implemented, Tested | [ENGINES.md](ENGINES.md) names the tests |
| 37 server tools | Implemented, Tested | Listed over a real connection; every one of the 17 new tools was called and gave results |
| Eight discipline packs | Implemented; format Tested; content Not Tested by experts | 112 settings, none a copy of another |
| 11 workflows | Implemented, Tested | Ten are walked through to the end by a test. The lifecycle is planned in several variants |
| Links between skills | Implemented, Tested | `tests/test_cross_skill.py` |
| Six reviewer agents | Implemented; four Tested in one trial; two Not Tested | [Audit](AUDIT.md) |
| 52 behaviour cases | Implemented, **Blocked** | They need a Claude sign-in: `claude plugin eval . --runs 3` |
| FEA and CFD | Partially Implemented by design | Planning, checks and grid convergence. The solver is your own program |
| Security and privacy review | Done, not independent | [Review](SECURITY_AUDIT.md) |

## Test results

| Run | Result |
|---|---|
| Python 3.13 and 3.10, Linux | 1,003 passed, 0 failed on each, 363 benchmark scenarios included (135 new) |
| Windows and Linux on GitHub, both versions | On every push: [Actions](https://github.com/rabbani590/phd-research-intelligence/actions/workflows/tests.yml) |
| The unchanged tests of version 2.1.0 against version 3.0 | 679 passed. 38 failed, and all of these compare fixed lists of skills, tools or workflows, which are longer now |
| Statement coverage | 84% as measured |
| Real requests to public services | 15 of 16 passed. Semantic Scholar refused because of its shared limit |
| `claude plugin validate --strict` | Passed |
| Installation of this version into a clean Claude Code | Passed: 34 skills, 6 agents and 1 server found. The descriptions add about 5,100 tokens to each session |

## Acceptance list

| Criterion | State |
|---|---|
| All 34 skills have real content | Met |
| The 20 earlier skills still work | Met: their tests pass. Two tests that counted workflows were adapted to the new number |
| Each new skill has its own tests | Met: 4 to 15 scenarios each, and unit tests |
| Skills work together | Met |
| Schemas and syntax are valid | Met |
| Test reports are real | Met: numbers on this page come from the runs named |
| No known critical security problem | Met on Python 3.11 and later. On 3.10 the image library has known problems without a fix |
| Documents match the code | Met: a test compares commands, tools and skill pages with the code |
| Limits are stated | Met: this page, the [feature matrix](FEATURE_MATRIX.md) and each skill page |

## Before calling it Production Ready

1. Run the 52 behaviour cases and record the result.
2. One expert each for ethics, data protection, patents, spatial statistics, machine learning and two languages reads the skills and sample outputs.
3. Use on at least one real project for each group of skills, with the differences written down.
