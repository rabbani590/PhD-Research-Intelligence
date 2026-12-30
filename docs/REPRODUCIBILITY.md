# Reproducibility

The `repro` commands keep a record of data, code and results in `.phd-research/repro.json` inside the project folder. Skill `17-reproducibility` explains when to use them.

| Command | What it does |
|---|---|
| `phd.py repro dataset DIR FILE` | Registers a version: SHA-256, rows, columns, note, `--parent`, optional `--snapshot` up to 100 MB |
| `phd.py repro diff DIR D1 D2 --key id` | Counts added, removed and changed rows. Values only with `--show-values` |
| `phd.py repro env DIR` | Records Python, platform, packages and R. `--compare E1`, `--lock FILE` |
| `phd.py repro run DIR --input a.csv --output b.csv --seed 1 -- python script.py` | Runs a script and records command, exit code, time, hashes, environment and git commit |
| `phd.py repro check DIR R1` | Repeats the run and compares its outputs. `--tolerance` for numbers in CSV, TSV and JSON |
| `phd.py repro log DIR --data @entry.json` | Stores an experiment run elsewhere, as stated |
| `phd.py repro trace DIR FILE` | Follows a result back to the registered data |
| `phd.py repro verify DIR` | Lists recorded files that changed or are missing |
| `phd.py repro show DIR` | Shows the record |
| `phd.py repro seeds PATH` | Finds Python, R and notebook code that uses random numbers without a seed |
| `phd.py repro notebook FILE` | Checks run order, errors, local paths and seeds. Runs nothing |
| `phd.py repro report DIR --out report.md` (or `.docx`) | Writes a report, with what it does not cover |

## How a repeat works

`check` first confirms that inputs and code still have their recorded hashes. It moves the outputs away, so an old file cannot pass as a new one, runs the command with the same seed, compares, and puts the originals back. A file from a repeat that did not match is kept in `.phd-research/rerun/`.

## Security

`run` and `check` execute a program that you name, with your rights. They use no shell, so special characters in file names are harmless, but the script itself can do anything that you can do. Read it first. These commands are not offered through the MCP server. A command line that seems to hold a password or key is refused, because it would be stored. Printed output is shown once and only its hash is stored.

## Limits

- Inputs and outputs that are not declared cannot be tracked.
- `python` in a command means the Python that runs this tool, so that the recorded environment is the right one. For another environment, start `phd.py` with that Python, or give the full path of the program; then the recorded packages describe the wrong one.
- Tolerance compares CSV, TSV and JSON. Images, PDF and Excel files must match byte by byte.
- The seed scan reads patterns. It misses random numbers inside packages.
- Containers, clusters and hardware are not recorded.
- A match shows that the computation repeats. It does not show that it is right.
