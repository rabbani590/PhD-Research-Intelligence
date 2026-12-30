# Installation

## 1. Add the plugin

**Claude Code, version 2.1.275 or later** (terminal):

```
/plugin install phd-research-intelligence --marketplace rabbani590/phd-research-intelligence
```

**Older versions**, in two steps:

```
/plugin marketplace add rabbani590/phd-research-intelligence
/plugin install phd-research-intelligence@phd-research
```

**Claude Code in the desktop app or VS Code:** a plugin installed in the terminal for your user also appears there.

**Claude app and Cowork:** open [claude.ai/customize/plugins](https://claude.ai/customize/plugins) and add this repository as a marketplace, or upload the plugin. What is offered depends on your plan and organisation.

**One skill only:** clone the repository and run `python scripts/build_skills.py`. It writes one ZIP per skill to `dist/`, each complete on its own, to upload as a custom skill in the Claude app. The plugin is simpler to keep up to date.

## 2. Install the Python tools (recommended)

You need Python 3.10 or later. Python 3.11 or later is better, because the current security fixes of the image library Pillow need it. Without this step the skills still guide Claude, but tests, extraction, figures and citation checks cannot run.

```
python -m pip install -r https://raw.githubusercontent.com/rabbani590/phd-research-intelligence/main/requirements.txt
```

The plugin's server starts with the command `python`. If your computer only has `python3`, or you use a virtual environment, set `PHDRI_PYTHON` before you start Claude:

| System | Command |
|---|---|
| Mac, Linux | `export PHDRI_PYTHON=python3` |
| Windows PowerShell | `$env:PHDRI_PYTHON = "C:\path\to\venv\Scripts\python.exe"` |

## 3. Optional extras

| Extra | For | How |
|---|---|---|
| Tesseract | Scanned papers and images | Windows: `winget install UB-Mannheim.TesseractOCR`, then add its folder to PATH. Mac: `brew install tesseract`. Ubuntu: `sudo apt install tesseract-ocr`. Other languages need their own data files |
| R | Repeating a test or model independently. Models and meta-analysis need the R packages `lavaan`, `lme4`, `survival`, `metafor`, `psych` or `BayesFactor` | [r-project.org](https://www.r-project.org/); `Rscript` must be on PATH |
| Map packages | Reading GeoTIFF files, reprojection and map statistics. `requirements.txt` installs `pyproj`, `shapely` and `rasterio`. If one cannot be installed on your computer, leave it out: only the map commands that need it stop, with a clear message | Part of step 2 |
| `shap` | SHAP values in the model evaluation | `python -m pip install shap` |
| MATLAB, C, C++ or Java tools | Running tests of your own code in these languages | From their makers |
| API keys | Higher limits | Environment variables listed in [API documentation](API_DOCUMENTATION.md) |
| Zotero | Searching your own library | Allow other applications in Zotero's advanced settings |

### Settings

All are optional environment variables. Never write a key into a file of your project.

| Variable | Effect |
|---|---|
| `PHDRI_OFFLINE=1` | No request to any service |
| `PHDRI_ALLOWED_ROOTS` | The server opens files in these folders only |
| `PHDRI_MAX_FILE_MB` | Largest file that is read. Normal: 100 |

Keys for services are listed in the [API page](API_DOCUMENTATION.md).

## 4. Check it

1. Type `/` in Claude Code: `00-start-here` and the 34 research skills appear under `phd-research-intelligence`.
2. Run `/mcp`: `phd-research` should be connected.
3. Ask: "Verify DOI 10.1038/171737a0". The answer should name Watson and Crick, 1953.

## Problems

| What you see | What to do |
|---|---|
| `phd-research` failed to start | Python or the `mcp` package is missing, or the command should be `python3`. Repeat step 2 |
| `missing_dependency` | Run the command in the hint |
| `ocr_unavailable` | Install Tesseract, or use a PDF with real text |
| `passphrase_required` | Run the `secure` command in your own terminal, not through Claude |
| `offline` | Unset `PHDRI_OFFLINE` |
| A skill is not used | Call it by name, such as `/phd-research-intelligence:05-statistical-analysis` |

## Update or remove

```
/plugin marketplace update phd-research
claude plugin update phd-research-intelligence@phd-research
claude plugin uninstall phd-research-intelligence@phd-research
```

Removing the plugin does not delete `.phd-research` folders in your own projects.
