# Privacy

## Where data goes

| Data | Where it goes |
|---|---|
| Your messages, and any file text or results Claude reads | To Claude, under the terms of your Claude account |
| Files handled by the tools | Processed on your computer. Only the output is shown to Claude |
| Search terms, DOIs, PubMed IDs | To the service you query |
| DOIs of the papers in a knowledge graph | To OpenAlex, only with `graph cite` |
| Keywords for funding searches | To Grants.gov, NIH RePORTER or OpenAlex, when you ask for one |
| Transcripts, review records, laboratory entries | On your computer, in the project folder, as plain files |
| Project record | `.phd-research/` in your project folder, on your computer, with a `.gitignore` |
| Defence Mode record | In the folder you name: the full text of your manuscript, the challenges and your answers. Not shown in the supervisor's dashboard |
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

## Encryption

| Command | Effect |
|---|---|
| `secure lock DIR` | Encrypts the project record in `.phd-research` and removes the readable copy; `secure unlock` restores it |
| `secure encrypt FILE` | Writes an encrypted copy of one file, such as a transcript. The original stays until you delete it |
| `project share DIR` | Writes an encrypted copy of what the supervisor may see. Private notes are not in it |

The key is derived from your passphrase with scrypt, and files are encrypted with Fernet (AES-128 and HMAC-SHA256) from the Python package `cryptography`. Type the passphrase in your own terminal, never in a chat. Nobody can recover it.

## Limits

- Student and supervisor roles are stated, not authenticated. While a record is unlocked, anyone who can open the folder can read it.
- `review.json`, `qualitative.json` and files outside `.phd-research` are not covered by `secure lock`. Use `secure encrypt` or an encrypted disk.
- Deleted files can sometimes be recovered from a disk, and older copies can stay in backups or cloud folders.
