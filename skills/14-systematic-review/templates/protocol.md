# Review protocol for `review init`

Agree each line with the researcher. The JSON below is a pattern: replace every value.

```json
{
  "title": "[title]",
  "question": "[one answerable question]",
  "registration": "[registry and number, or 'not registered' with the reason]",
  "reviewers": ["[first reviewer]", "[second reviewer]"],
  "screeners": 2,
  "criteria": [
    {"id": "I1", "kind": "include", "text": "[population]"},
    {"id": "I2", "kind": "include", "text": "[exposure, intervention or phenomenon]"},
    {"id": "I3", "kind": "include", "text": "[design or type of evidence]"},
    {"id": "E1", "kind": "exclude", "text": "[reason]"}
  ],
  "extraction_fields": ["design", "sample size", "measure", "main result"]
}
```

An exclusion may name an include criterion that is not met (`I1`) or an exclude criterion that is met (`E1`). Leave out `extraction_fields` to allow any field.

## Outside the tool, also fix

- Databases, languages, dates and who runs each search
- Order of the criteria when several apply
- Who settles disagreements
- Appraisal tool and how its result is used
- Synthesis plan, including what will make pooling unsuitable
