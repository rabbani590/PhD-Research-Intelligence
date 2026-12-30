# Record types

Use them with `project add --type` and `project update --data '{"status": "…"}'`.

| Type | Statuses |
|---|---|
| `milestone` | `planned`, `in_progress`, `submitted`, `approved`, `revisions_requested` |
| `chapter` | `not_started`, `drafting`, `with_supervisor`, `revising`, `complete` |
| `dataset` | `planned`, `collecting`, `cleaning`, `ready`, `archived` |
| `publication` | `planned`, `drafting`, `submitted`, `under_review`, `revisions`, `accepted`, `published`, `rejected` |
| `question` | `open`, `needs_evidence`, `answered`, `dropped` |
| `method` | `proposed`, `agreed`, `in_use`, `replaced` |
| `conclusion` | `draft`, `supported`, `withdrawn` |
| `issue` | `open`, `fixed`, `accepted`; needs a `category`: `false_citation`, `unsupported_claim`, `calculation_error`, `failed_workflow`, `other` |

`action`, `decision`, `note`, `meeting`, `feedback` and `document` have no fixed list of statuses. A note is private unless `"private": false` is given.

New wording for a `question`, `method` or `conclusion` needs `why`, and the old wording is kept. `project history` shows it.

## More examples

```
phd.py project add ./my-phd --role student --type action --data '{"title": "…", "owner": "student", "due": "YYYY-MM-DD"}'
phd.py project add ./my-phd --role student --type note --data '{"text": "…", "private": true}'
phd.py project add ./my-phd --role supervisor --type feedback --data '{"text": "…", "about": "Chapter 2"}'
phd.py project update ./my-phd --role student --id ID --data '{"text": "…", "why": "Pilot interviews showed …"}'
phd.py project history ./my-phd --role student
```
