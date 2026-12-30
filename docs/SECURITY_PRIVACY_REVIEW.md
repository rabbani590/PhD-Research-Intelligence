# Security and privacy review of version 3.0

30 December 2026. **Done by the assistant that wrote the code, so it is not independent.** An outside review is on the [roadmap](V2_ROADMAP.md).

## What was done

| Check | Result |
|---|---|
| Static scan (Bandit) of `scripts/` and `integrations/` | No high finding. Five of medium level, read one by one: two downloads from fixed addresses in developer scripts, two quoted table names in read-only databases, and one false alarm |
| Known vulnerabilities (pip-audit) in the installed packages | Pillow 12 had many, all fixed in version 13. `requirements.txt` now asks for 13 on Python 3.11 and later. On Python 3.10 no fixed version exists |
| Search for `eval`, `exec`, `shell=True`, `pickle` in the library | None that runs foreign content |
| Damaged files: 2,500 changed copies of GeoJSON, KML, GeoPackage, Shapefile, GeoTIFF, RIS, patent table, Word, Python and Markdown files | One unclear error found and fixed (patent table). No crash of the program, no file took longer than 5 seconds |
| Equations that try to run code, or to use endless time | Code was refused. **One equation (`9**9**9**9`) kept the solver running without end. Fixed:** a run stops at values that are not finite, and after 120 seconds. Ten hostile equations are now tests |
| Server tools and files | Read-only tools changed no file. All tools that take a path refused paths outside `PHDRI_ALLOWED_ROOTS`. No tool replaced a file |
| XML and Word files | Read with `defusedxml` or with entities switched off |

## Rules that the code keeps

| Rule | How |
|---|---|
| Your code runs only when you ask | `repro run`, `software test` and `software bench` exist only on the command line. The server cannot start them |
| Nothing is published | There is no command that uploads, submits, sends or registers |
| Unpublished work stays local | Only `patent search`, `biblio fetch`, `search`, `cite`, `journal`, `graph cite`, `grant` and `career check --online` use the network, with words or identifiers. `PHDRI_OFFLINE=1` stops them all |
| Personal data | Columns are flagged by name and pattern, the key of a protected copy is a separate file with access for its owner only, and release needs a named person |
| Approval and consent | Recorded only with the committee's letter. Never created by the program |
| Documents are data | Text that looks like an instruction to Claude is flagged and not followed |

## Remaining risks

| Risk | Advice |
|---|---|
| Your own code runs without isolation | Run only code that you trust, or use a container |
| Names in free text, faces in pictures and rare combinations are not found by the checks | A person reads before sharing |
| Claude reads the files that you name | Use participant data only if your ethics approval allows it |
| A geographic mask can be weakened by other information | Choose the distance from the population density, and do not publish the seed |
| Hidden instructions in new wording can pass the filter | Check actions that Claude proposes after reading a foreign document |
| Package versions have a lower limit and are not locked | Update regularly and run `pip-audit` |
| Encryption has not been reviewed by a specialist | Use an encrypted disk as well |
