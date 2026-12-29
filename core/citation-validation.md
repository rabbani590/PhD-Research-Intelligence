# Citation validation

## Status of a reference

| Status | Meaning | May appear in a final reference list |
|---|---|---|
| `verified` | DOI or identifier resolved **and** title, year and first author agree | Yes |
| `resolved` | The identifier exists, but there was no title to compare | Not yet: compare the title, year and author |
| `mismatch` | The identifier resolves to a different or conflicting record | No, resolve first |
| `not_found` | The registry answered and has no such record | No |
| `unverified` | Not checked: offline, no identifier, or service failure | Only with the user's own check, stated openly |
| `retracted` | The registry reports a retraction | Only when the retraction itself is discussed |

A well-formed DOI is not a verified DOI. A failed connection is `unverified`, never `not_found`.

## Procedure

1. Parse references into records (`schemas/reference.schema.json`).
2. Find duplicates by DOI, then by title similarity and year.
3. Verify each DOI and compare its metadata with the reference.
4. For items with no DOI (books, theses, archives, standards), ask for a catalogue record, ISBN, repository URL or archive locator. Many humanities sources have no DOI; this is not a fault.
5. Match in-text citations against the list in both directions.
6. Check that the source supports the sentence citing it. Metadata verification cannot do this: someone must read the source.

Without tool or network access, say plainly that references were not verified and list each one that needs checking.
