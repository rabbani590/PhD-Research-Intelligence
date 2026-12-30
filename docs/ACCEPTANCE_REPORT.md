# Acceptance report: version 3.2.0

30 December 2026. Written by the assistant that wrote the plugin. **It is a self-assessment and not an independent review.**

Version 3.2.0 improves the existing skills ([release notes](RELEASE_NOTES_3.2.md)). Rows marked 3.1 were measured for version 3.1.0 on the same day and not repeated.

## Measured values

| Item | Value | How it was measured |
|---|---|---|
| Existing skills preserved | 34 of 34, and `00-start-here` | Same names, all loaded by Claude Code from a fresh installation |
| Existing server tools preserved | 40 of 40 | Server started, all tools listed and called |
| Tests of version 3.1.1 run on version 3.2 | 1,332 of 1,346 passed | Two more than in 3.1.1, because some tests run once for each skill. The other 14 expect what was changed on purpose: 8 the old names of the gap grades, 4 fixed lists or counts of skills and scenarios, 1 the message of the seed check, 1 a notebook run from another folder (its data path is relative now) |
| Academic scenarios | 216 | 8 fields, 9 kinds of work, 3 each |
| Tests collected | 1,557 (1,344 in version 3.1.1) | Linux, Python 3.13, with R, Tesseract, compilers and Claude Code installed |
| Passed | 1,557 | Also 1,557 on Python 3.10 |
| Failed | 0 | |
| Skipped | 0 | On a computer without R or the other programs, their tests are skipped with a reason |
| Coverage (3.1) | 85% of statements | Library and server |
| Comparison with R (3.1) | 180 random datasets, no difference left | Seven faults of version 3.0 found and repaired |
| Damaged files (3.1) | More than 2,800, no internal error left | More than ten file types |
| Vulnerabilities in packages | 1 known on Python 3.13 with the newest versions | CVE-2026-137940 in a part of Pillow that is not used here; no fixed version yet, and the check on GitHub makes an exception for it. On Python 3.10, Pillow has known ones without a repaired version there |
| Findings of the security audit (3.1) | 11 found, 7 closed, 4 open (1 medium, 3 low) | [Security audit](SECURITY_AUDIT.md). It is not a certification |
| Server tools validated | 40 of 40 called | Through the real protocol |
| Integration tests | 6 for installation, start, tools and removal, besides those for each service | `tests/test_installation.py`, `tests/test_integrations.py`; real services through the "live services" job |
| **Claude chooses the right skill** | **29 of 35 (83%)** in the first full round, 33 of 35 (94%) by the latest result after repairs and retries | One computer, claude-opus-5-5, one request for each skill. Six descriptions changed after their request had passed: see the [changelog](CHANGELOG.md) |
| **Other Claude behaviour tests** | **0 of 249 run** | Quality of answers and longer tasks are not measured |
| **Academic pilot** | **0 participants** | Forms, guides and samples are ready |

ChatGPT was part of the request and was left out, because the owner of the project had decided on Claude only.

## Requirements

| Phase | State |
|---|---|
| 1 Audit of the repository | Done: [baseline audit](BASELINE_AUDIT_3.1.md) |
| 2 Academic scenarios | Done for the program. Not read by experts |
| 3 Behaviour of Claude | Choice of skill measured, the rest built and not run |
| 4 Pilot | Built, no participant yet |
| 5 Security and privacy | Done: [audit](SECURITY_AUDIT.md), [threats](THREAT_MODEL.md), [tests](SECURITY_TEST_REPORT.md), [privacy](PRIVACY_POLICY.md) |
| 6 Supervisor Review Mode | Done, not used by a supervisor yet |
| 7 Evidence record | Done |
| 8 Statistics | Done: [methods and limits](STATISTICAL_METHODS.md) |
| 9 Integration | Done for Claude Code |
| 10 Checks on GitHub and release gate | Done: [testing](TESTING.md) |
| 11 Documentation | Done |

## Ratings

| Area | Out of 10 | Reason |
|---|---|---|
| Architecture | 8 | One library behind commands and server, and rules held by tests. 45 command groups are many to learn |
| Engineering quality | 8 | Broad tests, two systems, comparison with R. 15% of statements are not run by tests, and nobody else has reviewed the code |
| Academic reliability | 6 | Calculations and reference checks are strong. Guidance for the fields was read by no expert |
| Usefulness for research | 6 | Covers the whole path of a PhD. An estimate: nobody has used it for a real thesis yet |
| Security | 7 | Known weaknesses closed or named. No outside test |
| Production readiness | 5 | The program is ready. Claude chooses the right skill in most cases; the quality of its answers has not been measured |

**Decision: ready for a pilot, and not yet Production Ready.** Of the three [release gates](TESTING.md#release-gates) that need people, none is met.

## What would raise the ratings

1. Run the groups `behaviour` and `scenarios` of `python scripts/behaviour_benchmark.py` on a computer signed in to Claude.
2. Pilot with two or three scholars and one supervisor.
3. One expert for each field reads its scenarios and discipline pack.
4. A security review by somebody else.
