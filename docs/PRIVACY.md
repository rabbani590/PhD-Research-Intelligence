# Privacy

## Where data goes

| Data | Where it goes |
|---|---|
| Your messages, and any file text or results Claude reads | To Claude, under the terms of your Claude account |
| Files handled by the tools | Processed on your computer. Only the output is shown to Claude |
| Search terms, DOIs, PubMed IDs | To the service you query |
| Project record | `.phd-research/` in your project folder, on your computer, with a `.gitignore` |
| Usage data | This plugin collects none |

The tools never send document text or datasets to Crossref, OpenAlex, PubMed, Semantic Scholar or doi.org.

## Unpublished work

A search term can reveal an idea. If your topic is confidential, tell Claude, and set `PHDRI_OFFLINE=1` to block every lookup by the plugin. This does not block Claude's own web search.

## Data about people

- Check that your ethics approval and consent allow the use of an AI service before you open participant data here.
- Pseudonymise first. `data profile` flags columns that look personal, by name and pattern. It will miss some.
- Health, children's and other sensitive data often need an approved environment. Ask your institution.

## Controls

| Setting | Effect |
|---|---|
| `PHDRI_OFFLINE=1` | No network requests |
| `PHDRI_ALLOWED_ROOTS` | Tools can open only these folders |
| `PHDRI_CONTACT_EMAIL` | Sent to services only if you set it |
| `PHDRI_CACHE_DIR` | Off by default. If set, search terms and replies are stored there |

`project export` gives you your record; `project erase` deletes it. Neither reaches backups or cloud copies.

## Limits

Student and supervisor roles are stated, not authenticated, and private notes are not encrypted. Keep anything truly private out of a shared folder.
