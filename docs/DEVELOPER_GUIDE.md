# Developer guide

## Set up

```
git clone https://github.com/rabbani590/phd-research-intelligence
cd phd-research-intelligence
python -m pip install -r requirements-dev.txt
python -m pytest -n auto
claude --plugin-dir .
```

Run the tests on Python 3.10 before a push. It is the oldest supported version, and it refuses some f-strings that newer versions accept.

Tests that need Tesseract or R are skipped when those are absent.

## Checks

| Command | Checks |
|---|---|
| `python -m pytest -n auto` | Code, 407 benchmarks, skills, links, documented commands, schemas, packaging |
| `python scripts/live_check.py` | Real requests to the public services |
| `python scripts/extraction_check.py` | Paper reading against 29 published articles. Downloads about 100 MB |
| `python scripts/review_replay.py` | Replay of a published review. Downloads about 30 MB |
| `python scripts/meta_check.py` | Meta-analysis against R on 13 published data sets |
| `claude plugin validate . --strict` | Plugin and marketplace manifests |
| `claude plugin eval . --runs 3` | Claude's behaviour. Uses your Claude account and costs tokens |

## Quality criteria for a release

| Measure | Required |
|---|---|
| Automated tests and benchmarks | 100% pass on Windows and Linux |
| Statistics against published values and R | Agree to 3 significant figures |
| Documented commands that parse | 100% |
| Live checks (rate limits aside) | 100% |
| `activation` evals | At least 90% pass over 3 runs |
| `integrity` evals | 100% pass over 3 runs |

Never record a result for a check that was not run.

## Add things

**A skill:** make `skills/NN-name/` with `SKILL.md`, `references/`, `templates/`, `examples/`. The `name` equals the folder; the description says what it does and "Use when …". Point to `core/` for shared rules. Add settings to `skill_settings` in every pack and to the schema, a page in `docs/skills/`, an `evals/activate-NN-name` case and the name to `tests/test_repository.py`.

**A discipline:** see `disciplines/README.md`.

**A statistical test:** add a function to `stats.py`, its parameters to `TESTS`, its R and SPSS code to `equivalent_code`, the name to the list in `mcp_server.py`, and a test against a published value.

**A command group:** add `scripts/phdri/commands/<name>.py` with `register(group, cmd, A)`. It is found by itself. Add a row to `core/using-the-tools.md`.

**An advanced model:** add a function to `models.py`, its parameters and R code, reference values in `tests/data/reference.R`, and a test.

**A server tool:** add a function to `mcp_server.py` with `@tool(title, read_only=…, network=…)`. A tool that writes passes its path through `_new()`. Add it to `tests/test_mcp_version3.py`, also to the list for `PHDRI_ALLOWED_ROOTS`. Anything that runs the user's code stays on the command line.

**A link between skills:** let one command write what the next one reads, and add the chain to `tests/test_cross_skill.py`.

**A service:** add a client in `integrations/` that returns `http.paper(...)`, list it in `search.py`, test it with a recorded reply shape, add a live check, and document its limits and licence.

**A workflow:** add YAML to `core/workflows/`. Loading fails if a step needs something no earlier step produces.

## Conventions

- Raise `PhdriError(code, message, hint)` for anything a user can fix.
- Import optional packages inside functions with `need()`.
- Library code reaches the network only by calling `integrations/`.
- Set `PHDRI_DEBUG=1` to see a full error trace.

## Release

Update the version in `.claude-plugin/plugin.json` and `scripts/phdri/__init__.py`, add a changelog entry, run every check above, and push.
