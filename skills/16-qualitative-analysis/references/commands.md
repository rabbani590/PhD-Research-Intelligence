# Commands for later steps

## What goes in and what comes out

| Step | Input | Output |
|---|---|---|
| Import | Transcript file | Numbered segments, speakers, possible identifiers, file hash |
| Coding | Code, segment, exact words, coder | Coding id with position in the source |
| Codebook | JSON definition, reason for changes | Versions and passages to recheck |
| Themes | Claim, supporting and contrary coding ids | Trace report with warnings |
| Checks | Chapter, coder names | Quotations found or not, agreement by code |

## Codebook

```
phd.py qual define study --file code.json --reason "Now separate from ethics approval" --by "Mia Roy"
phd.py qual merge study --source "asking first" --target "waiting for permission" --reason "Same behaviour" --by "Mia Roy"
phd.py qual codebook study --out codebook.xlsx
```

## Relations, content and stories

```
phd.py qual relate study --source "rare meetings" --relation causal_condition --target "waiting for permission" --memo "P1 and P4 connect them in their own words" --by "Mia Roy"
phd.py qual core study --code "waiting for permission" --memo "Storyline: …" --by "Mia Roy"
phd.py qual content study --dictionary words.json --unit speaker --leave-out Interviewer
phd.py qual narrative study --element evaluation --document D1 --segment 7 --quote "that was the worst part" --by "Mia Roy"
phd.py qual stories study
```
