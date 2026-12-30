# Systematic review records

The `review` commands keep a review in one folder, in one file: `review.json`. Skill 14 explains how to run the review. This page explains how the record works.

## Design

- **Events, not edits.** The file is a list of events: protocol, import, merge, judgement, resolution, extraction. Nothing is overwritten. The current state and every count are worked out from the list.
- **A visible history.** Each event carries a hash of the one before. If the file is edited elsewhere, `history_intact` becomes false and further writing is refused. This shows accidents and careless changes. It does not stop someone who rebuilds the whole file, and it does not prove who made an entry.
- **People decide.** Names that look like an AI system are refused as reviewers. AI output goes to a separate store and enters no count.
- **Blinding.** Until enough reviewers have judged a record, no command shows a judgement to anyone. The file itself is plain text, so this relies on good faith.

## Commands

| Command | Purpose |
|---|---|
| `init`, `amend` | Protocol, and later changes as deviations |
| `import`, `metadata` | Records with search details; look up DOI-only records |
| `dedupe`, `duplicate`, `link` | Duplicates, and several reports of one study |
| `queue`, `screen`, `suggest` | Work list, judgements, AI suggestions |
| `conflicts`, `resolve`, `agreement` | Disagreement and kappa |
| `fulltext` | Retrieved or not |
| `extract`, `compare`, `settle`, `table` | Evidence extraction |
| `prisma`, `status`, `history`, `export` | Reporting |

## How a judgement is formed

| Situation | Title and abstract | Full text |
|---|---|---|
| Fewer judgements than the protocol asks | Pending | Pending |
| All include | Include | Include |
| Include and unclear | Include | Conflict |
| Include and exclude | Conflict | Conflict |
| All exclude, same criterion | Exclude | Exclude |
| All exclude, different criteria | Exclude | Conflict about the reason |

## Import formats

| File | Read | Notes |
|---|---|---|
| `.ris` | Title, authors, year, journal, pages, DOI, abstract, keywords | Scopus, Web of Science, EndNote, Zotero |
| `.nbib` | The same, with PubMed ID | PubMed export |
| `.bib` | Citation fields and abstract | |
| `.csv`, `.tsv` | Columns recognised by common names, including those of Scopus and Embase | At least a title or DOI column |
| `.txt`, `.ciw` | Web of Science plain text and EndNote desktop files, and RIS or PubMed records saved as `.txt` | Recognised by their first lines |
| `.txt` | Otherwise a list of DOIs | Metadata come from Crossref or DataCite when online; otherwise marked as missing |

Entries without a title and DOI are kept, so that the counts match the database.

## Limits

- Duplicates are certain only with the same DOI and a similar title, or with the same title and year when at most one has a DOI and the authors do not contradict it. Everything else is listed for a person.
- The whole file is read and written with each command. With 5,000 generated records on the development machine, import took under a second, duplicate detection about 6 seconds and one judgement well under a second.
- Two people working on copies cannot merge them. Work on one shared file in turn, or send filled sheets to one person.
- Risk of bias is recorded as extraction fields; there is no built-in tool.
- The formats were checked with 22 real export files that open source projects publish for testing (ASReview, synthesisr, ASySD, Reflib, BiblioJSON, jacinda): 267 records, each with a title and year. Databases change their exports, so compare the count with the database after every import.

## Replay of a published review

`scripts/review_replay.py` repeats the record of Cheng and others (2019), a [systematic map on forests and poverty](https://doi.org/10.1186/s13750-019-0148-4). The search exports and the authors' lists come from the open source project CiteSource and are downloaded for the check.

| Step | This project | Published |
|---|---|---|
| Records in eight search files | 7,360, all read | Not stated |
| Unique records | 5,612, with 130 possible duplicates left for a person | 5,619 |
| Authors' final articles found in these files | 226 of 242 | Some came from other sources |
| Flow diagram after entering the authors' decisions | Adds up, 242 included | 242 included |

The number of included articles follows from the decisions that were entered. It shows that the record keeps and counts them correctly, not that the tool would choose the same articles.

The first run removed eight records wrongly: some exports held cut-off or wrong DOIs that several articles shared. Since version 2.1, a shared DOI with different titles is a question for a person.

## Tests

`tests/test_sysreview.py` runs a review from import to flow diagram. `tests/benchmarks/review.yaml` holds 22 command scenarios.
