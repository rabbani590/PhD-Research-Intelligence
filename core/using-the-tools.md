# Using the tools

Every skill works by reasoning and templates alone. The tools add checked computation and extraction.

**Command line** (needs Python 3.10+ and `requirements.txt`):

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" <group> <command> [options]
```

Run `phd.py --help` or `phd.py <group> --help` for options. Every command prints JSON: `{"ok": true, "result": …}` or `{"ok": false, "error": {"code", "message", "hint"}}`.

| Group | Commands |
|---|---|
| `doc` | `extract`, `figures` |
| `paper` | `analyse`, `batch`, `compare` |
| `lit` | `strategy`, `dedupe`, `prisma`, `matrix`, `gaps`, `kappa` |
| `cite` | `doi`, `verify`, `format`, `check`, `dupes` |
| `search` | `papers` |
| `data` | `profile`, `clean`, `missing` |
| `stats` | `run`, `power`, `code`, `ml` |
| `viz` | `render` |
| `thesis` | `check` |
| `journal` | `match`, `assess` |
| `project` | `init`, `show`, `add`, `update`, `report`, `export`, `erase` |
| `workflow` | `list`, `plan`, `status`, `complete` |
| `discipline` | `list`, `show`, `fit` |
| `claims` | `check` |
| `report` | `build` |

**MCP server** `phd-research`: the same functions as tools, when connected.

Rules:

- If a tool fails, report the error's meaning and hint. Do not substitute a remembered or estimated value.
- If Python packages are missing, offer the install command and continue with the manual procedure in the skill.
- Network use is optional. Only search terms and identifiers are sent out, never document text or data. Set `PHDRI_OFFLINE=1` to block all network calls.
- Ask before sending an unpublished title or idea as a search term if the user has said the work is confidential.
