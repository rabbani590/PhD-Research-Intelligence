# Commands for later steps

## What goes in and what comes out

| Step | Input | Output |
|---|---|---|
| Protocol | JSON: question, criteria, reviewers | `review.json`, an append-only log |
| Import | Export file with search details | Record ids, file hash, warnings, flags for text aimed at an AI |
| Screening | Decision, criterion, reviewer | Queue, conflicts, agreement |
| Extraction | Value, page, reviewer | Evidence table with pages and unsettled values marked |
| Report | None | Flow counts, figure file, exports |

## Full texts

```
phd.py review fulltext my-review --record R0001 --status retrieved --file papers/smith.pdf --by "Ana Diaz"
phd.py review fulltext my-review --record R0012 --status not_retrieved --note "Library loan refused, author did not reply" --by "Ana Diaz"
phd.py review screen my-review --stage fulltext --reviewer "Ana Diaz" --record R0001 --decision exclude --criterion E1
```

## Changing a criterion

```
phd.py review amend my-review --action change --id I1 --text "doctoral or master's students" --reason "Studies rarely separate the two" --by "Ana Diaz"
```

## Extraction

```
phd.py review extract my-review --record R0001 --reviewer "Ana Diaz" --data smith.json
phd.py review compare my-review
phd.py review settle my-review --record R0001 --field "sample size" --value 300 --page 4 --reason "310 is before exclusions" --by "Chair Person"
phd.py review table my-review --out evidence.xlsx
```
