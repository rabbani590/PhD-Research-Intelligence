# 22 Research data management

Plan, document, check, protect and share research data.

| | |
|---|---|
| You give | A dataset (CSV, Excel, JSON, XML, Parquet, SQLite, SQL dump), a dataset record or the answers for a plan. |
| You get | A data dictionary, a quality report by row, a re-identification report (k-anonymity, l-diversity), a protected copy, metadata with README, a FAIR checklist, a data management plan, and a decision on release. |
| Built-in checks | `rdm release` looks at the files themselves for columns that look personal, reads the ethics record and compares the file with the registered dataset versions. It never uploads anything. |
| Limits | Column checks go by name and pattern. A low measured risk is not proof of anonymity. Laws differ by country. |

## Commands

| Command | Does |
|---|---|
| `phd.py rdm dictionary` | Draft a data dictionary |
| `phd.py rdm quality` | Check data against the dictionary |
| `phd.py rdm risk` | Measure the risk that a person can be recognised |
| `phd.py rdm deidentify` | Write a copy with fewer identifying details |
| `phd.py rdm metadata` | Check a dataset record and write its README |
| `phd.py rdm fair` | Go through the FAIR principles |
| `phd.py rdm plan` | Write a data management plan |
| `phd.py rdm release` | Decide whether a dataset may be shared |

Options: `python scripts/phd.py rdm COMMAND --help`. Server tools: `create_data_management_plan`, `validate_dataset_metadata`.

## Files

- [Instructions](../../skills/22-research-data-management/SKILL.md)
- [Deidentification](../../skills/22-research-data-management/references/deidentification.md)
- [Fair and repositories](../../skills/22-research-data-management/references/fair-and-repositories.md)
- Template: [data-handover.md](../../skills/22-research-data-management/templates/data-handover.md)
- Template: [dataset-record.json](../../skills/22-research-data-management/templates/dataset-record.json)
- Template: [dmp.json](../../skills/22-research-data-management/templates/dmp.json)
- [Worked example](../../skills/22-research-data-management/examples/worked-example.md)

## Tests

[datamanagement.yaml](../../tests/benchmarks/datamanagement.yaml), [test_ethics_data_survey.py](../../tests/test_ethics_data_survey.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
