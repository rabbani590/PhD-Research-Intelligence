# Release notes: version 3.0.0

30 December 2026

Version 3 covers the parts of a doctorate that version 2 left open: ethics, data, questionnaires, software, models, maps, patents, peer review, translation, conferences, impact and the next job. The 20 earlier skills, their commands, their tools and your project files keep working.

## What is new

- **14 skills (21 to 34)**, each with instructions, references, templates, a worked example, commands, tests and [its own page](skills/README.md).
- **17 server tools.** Eight only read. The others write only the new file that you ask for.
- **Seven workflows** that lead from the first step to the last and wait for documents and decisions where these are needed.
- **Settings for your field.** Each new skill is set up for eight groups of disciplines.
- **[Ten shared engines](ENGINES.md)**, now described with inputs, outputs, errors and tests.

## Update

```
/plugin marketplace update phd-research
claude plugin update phd-research-intelligence@phd-research
python -m pip install -U -r https://raw.githubusercontent.com/rabbani590/phd-research-intelligence/main/requirements.txt
```

The new packages `pyproj`, `shapely`, `rasterio` and `pyarrow` serve maps and Parquet files. The other skills work without them.

## Good to know

- A saved lifecycle plan from version 2 stays as it is. A new plan has more steps and waits for the ethics document before data collection.
- Python 3.10 still works. Use 3.11 or later if you open pictures from others, because the image library has its current security fixes only there.
- The new skills prepare and check. Approval, legal advice, peer review and certified translation come from people.

What was tested and what is open: [readiness report](V3_READINESS.md).
