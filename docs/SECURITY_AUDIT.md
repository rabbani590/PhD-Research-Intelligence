# Security audit of version 3.1

30 December 2026. **An internal check by the assistant that wrote the code. It is not an independent audit and no certification.**

Related pages: [threat model](THREAT_MODEL.md), [test report](SECURITY_TEST_REPORT.md), [privacy policy](PRIVACY_POLICY.md).

## Result by area

| Area | State |
|---|---|
| Dependencies | On Python 3.11 and later, a new installation has one known vulnerability, in a part of Pillow that is not used here (finding 10). **On Python 3.10, Pillow has known vulnerabilities and no fixed version exists. Use 3.11 or later for files from strangers.** Versions have lower limits and are not locked |
| API keys | Read from the environment only. None is in the repository, in a message or in the cache. New in 3.1: programs started from here do not receive them, except your own scripts |
| Uploaded files | Type and size are checked first: 100 MB, or `PHDRI_MAX_FILE_MB`. New in 3.1: the limit counts for datasets, JSON and YAML too |
| PDF and pictures | New in 3.1: a page is drawn with at most 40 million pixels |
| Office and ZIP files | Refused above 1 GB unpacked. New in 3.1: also for datasets. Unlocking a record refuses paths that lead outside |
| Path traversal | Paths and links are resolved before `PHDRI_ALLOWED_ROOTS` is checked. **The setting is off by default**, because the tools serve your own files |
| Command injection | Programs start from a list of arguments, without a shell |
| Code injection | No `eval` or `exec` of foreign text. Equations pass a checker with a short list of allowed words, and stop after 120 seconds |
| SQL | SQL dumps run in memory. Everything but tables and rows is refused |
| Deserialisation | No `pickle`. YAML is read in safe mode. New in 3.1: YAML that grows without limit and deeply nested JSON are refused with a clear message |
| XML | External and nested entities are refused |
| Network | Only a fixed list of scholarly, funding and patent services, over HTTPS (a Zotero on your own computer is asked locally); 5 seconds to connect and 20 to answer; replies above 20 MB are refused; redirects only for doi.org |
| Temporary files | Made in a private folder and removed after use |
| Logs | The server writes warnings to its error stream. The plugin keeps no log file |
| Your own code | `repro run`, `software test` and `software bench` run it with your rights and without isolation. The server cannot start them |

## Findings

| No. | Finding | Weight | State |
|---|---|---|---|
| 1 | Dataset reader accepted an Excel file of a few megabytes that unpacks to gigabytes | Medium | Closed |
| 2 | A PDF page with huge measures was drawn at full size and could fill the memory | Medium | Closed |
| 3 | R received all environment variables, keys included | Medium | Closed |
| 4 | A few lines of YAML could stand for billions of values | Low | Closed |
| 5 | Deeply nested JSON and a wrong size limit gave an unclear internal error | Low | Closed |
| 6 | A damaged pilot form gave an internal error (found by random damage, before release) | Low | Closed |
| 7 | Pillow on Python 3.10 | Medium | **Open**: needs a newer Python |
| 8 | Versions of packages are not locked, and the installer does not check their hashes | Low | **Open**: update regularly |
| 9 | An answer of a service is read before its size is checked | Low | **Open**: only fixed services are asked |
| 10 | CVE-2026-137940: a formula in Pillow's ImageMath can crash the program. No fixed version exists yet. Neither this plugin nor a package that it installs calls ImageMath | Low | **Open**: update Pillow when it is fixed. The check on GitHub makes an exception for this one number |
| 11 | An Excel file with an impossible ZIP version gave an internal error (found by random damage on GitHub) | Low | Closed |

Closed findings have tests in `tests/test_security.py`.

## Remaining risks

| Risk | Advice |
|---|---|
| Your own code runs without isolation | Run only code that you trust, or use a container |
| Names in free text, faces in pictures and rare combinations are not found by the checks | A person reads before sharing |
| Claude reads the files that you name | Use participant data only if your ethics approval allows it |
| Hidden instructions in new wording can pass the filter | Check actions that Claude proposes after reading a foreign document |
| A geographic mask can be weakened by other information | Choose the distance from the population density, and do not publish the seed |
| Encryption has not been reviewed by a specialist | Use an encrypted disk as well |

## Reporting a weakness

Open an [issue](https://github.com/rabbani590/phd-research-intelligence/issues) that says only that you found a security problem and in which part. Leave out the details and any research data. The maintainer will ask for them in private.
