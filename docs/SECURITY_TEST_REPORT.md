# Security test report

Version 3.1, 30 December 2026. Tests written and run by the assistant that wrote the code.

| Test | How | Result |
|---|---|---|
| Static scan | Bandit 1 over `scripts/` and `integrations/` | 0 high, 5 medium, each read and found harmless: two downloads from fixed addresses in developer scripts, two quoted table names in read-only databases, one false alarm |
| Code check | Ruff, rules F and E9 | No finding |
| Known vulnerabilities | pip-audit over an installed environment | Python 3.13, newest versions: one, CVE-2026-137940 in Pillow's ImageMath, which is not used here and has no fixed version yet. Python 3.10: Pillow 12.3 has 43 |
| Hostile files, settings and names | `tests/test_security.py` | All refused with a clear message |
| Damaged files | 1,650 changed copies of 11 file types: Word, Excel, PDF, CSV, JSON, XML, SQL, VTT, BibTeX, YAML and pilot forms | Two faults (pilot form, Excel file with an impossible ZIP version), repaired. No file took longer than 10 seconds |
| Damaged files, part two | 1,200 changed copies of GeoJSON, KML, GeoPackage, Shapefile, RIS, patent table, Word, GeoTIFF, Python and Markdown | No internal error |
| Hostile equations | Ten equations that try to run code or to use endless time | Refused |
| Server tools | Every tool that takes a path, against `PHDRI_ALLOWED_ROOTS`; every writing tool, against an existing file | Refused |
| Keys | Search of the repository; a failed request with a key in it; environment of started programs | No key found, shown or passed on |

## Repeat it

```
python -m pytest -q tests/test_security.py
PHDRI_FUZZ=150 python -m pytest -q tests/test_security.py -k damaged
python -m pip install bandit pip-audit ruff
bandit -q -r scripts integrations --severity-level high
ruff check scripts integrations tests --select F,E9
pip-audit -r requirements.txt
```

GitHub repeats the scan, the code check and the check for known vulnerabilities on every push.

## What was not done

No outside penetration test, no review of the encryption by a specialist, no test of the packages that this project uses, and no test of Claude itself.
