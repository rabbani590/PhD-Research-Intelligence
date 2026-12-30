# Evidence record

One record for a project, used by all skills. It holds claims, their sources, the exact place in each source, who confirmed the reading, what speaks against a claim, and every earlier version. Use it when a text rests on more than a few sources, or when several skills work on the same project.

```
phd.py evidence start ./evidence --title "…"
phd.py evidence add ./evidence new.json
phd.py evidence check ./evidence --online
phd.py evidence status ./evidence
phd.py evidence trace ./evidence --id C3
```

`new.json` follows `schemas/evidence-input.schema.json`:

```json
{"sources": [{"key": "a", "kind": "paper", "citation": "…", "doi": "10.…", "file": "paper.pdf"}],
 "claims": [{"text": "…", "class": "evidence", "origin": "model",
             "evidence": [{"source": "a", "relation": "supports", "page": 4, "quote": "exact words"}],
             "opposing_search": {"where": "PubMed", "date": "2026-01-15", "result": "one trial found no effect"}}]}
```

## What each claim is called

| Label | Meaning |
|---|---|
| Directly supported | The words were found at the place named, **and a person confirmed** that they say this |
| Research interpretation | A reading of the evidence, marked as such |
| Model-generated hypothesis | Came from the assistant and has no confirmed support |
| Unverified | Not checked, or not confirmed yet |
| Contradicted | A source against it is recorded and not answered |

## Rules

- **You cannot confirm a claim.** `evidence judge` records the reading of a named person. Show them the passage and the claim, and ask. Never enter a name on their behalf without their answer.
- Finding the words shows that the quotation is real. It does not show that the claim follows from it. `check` lists where the claim is stronger than its source, or has numbers that the passage lacks.
- A changed claim loses its confirmation: `evidence revise`, with the reason.
- Look for evidence against important claims, and record where and when. "Not looked for" stays visible.
- Leave out nothing that contradicts. A contradiction ends when a person writes why it does not hold (`contradiction_answered`).
- `--online` sends DOIs only. The record stays on the user's computer.

`evidence coverage DIR draft.md` lists sentences of a draft without a claim. `evidence ledger` writes the ledger for `report build`. `evidence report` writes everything for a supervisor or examiner.
