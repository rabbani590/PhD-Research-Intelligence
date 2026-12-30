# Acceptance report: version 3.1.0

30 December 2026. Written by the assistant that wrote the plugin. **It is a self-assessment and not an independent review.**

**Version 3.1.1** of the same day repairs five small faults that a user's simulated study found ([changelog](CHANGELOG.md)). The values below were measured for 3.1.0; 1,344 tests pass now.

## Measured values

| Item | Value | How it was measured |
|---|---|---|
| Existing skills preserved | 34 of 34 | Same names, all loaded by Claude Code from a fresh installation |
| Existing server tools preserved | 37 of 37, and 3 new ones | Server started, all tools listed and called |
| Tests of version 3.0 run on version 3.1 | 1,001 of 1,003 passed | The other two expect exactly 37 server tools, and there are 40 now |
| New academic scenarios | 216 (200 asked for) | 8 fields, 9 kinds of work, 3 each |
| Tests collected | 1,340 (1,003 in version 3.0) | Linux, Python 3.13, with R, Tesseract, compilers and Claude Code installed |
| Passed | 1,340 | Also 1,340 on Python 3.10 |
| Failed | 0 | |
| Skipped | 0 | On a computer without R or the other programs, their tests are skipped with a reason |
| Coverage | 85% of statements (84% in version 3.0) | Library and server |
| Comparison with R | 180 random datasets, no difference left | Seven faults of version 3.0 found and repaired |
| Damaged files | More than 2,800, no internal error left | More than ten file types |
| Vulnerabilities in packages | 1 known on Python 3.13 with the newest versions | CVE-2026-137940 in a part of Pillow that is not used here; no fixed version yet, and the check on GitHub makes an exception for it. On Python 3.10, Pillow has known ones without a repaired version there |
| Findings of the security audit | 11 found, 7 closed, 4 open (1 medium, 3 low) | [Security audit](SECURITY_AUDIT.md). It is not a certification |
| Server tools validated | 40 of 40 called | Through the real protocol |
| Integration tests | 6 for installation, start, tools and removal, besides those for each service | `tests/test_installation.py`, `tests/test_integrations.py`; real services through the "live services" job |
| **Claude behaviour tests** | **0 of 277 run** | The runner is ready. It needs a computer that is signed in to Claude |
| **Academic pilot** | **0 participants** | Forms, guides and samples are ready |

ChatGPT was part of the request and was left out, because the owner of the project had decided on Claude only.

## Requirements

| Phase | State |
|---|---|
| 1 Audit of the repository | Done: [baseline audit](BASELINE_AUDIT_3.1.md) |
| 2 Academic scenarios | Done for the program. Not read by experts |
| 3 Behaviour of Claude | Built, not run |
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
| Production readiness | 5 | The program is ready. How Claude behaves with it has not been measured |

**Decision: ready for a pilot, and not yet Production Ready.** Of the three [release gates](TESTING.md#release-gates) that need people, none is met.

## What would raise the ratings

1. Run `python scripts/behaviour_benchmark.py --group selection` on a computer signed in to Claude, then the other groups.
2. Pilot with two or three scholars and one supervisor.
3. One expert for each field reads its scenarios and discipline pack.
4. A security review by somebody else.
