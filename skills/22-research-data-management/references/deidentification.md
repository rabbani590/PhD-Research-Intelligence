# Removing identifying details

## Three states

| State | Meaning | Usual consequence |
|---|---|---|
| Identifiable | Names, numbers or a face are there | Full protection |
| Coded, or pseudonymised | A key can restore the link | Still personal data in many laws |
| Anonymous | Nobody can reasonably link it, with any means likely to be used | Outside data protection law in many places, but hard to reach |

## Steps for `rdm deidentify`

| Step | Use for | Needs |
|---|---|---|
| `drop` | Names, email, free text that is not needed | |
| `code` | Identifiers needed to link waves | `--key` |
| `band` | Age, income | `width` |
| `year` | Dates | |
| `topcode`, `bottomcode` | Rare extremes | `at` |
| `group` | Rare jobs, villages | `map`, `other` |
| `round` | Amounts, coordinates | `to` |

```json
[{"column": "name", "do": "drop"}, {"column": "id", "do": "code"}, {"column": "age", "do": "band", "width": 10},
 {"column": "village", "do": "group", "map": {"A": "North", "B": "North"}, "other": "South"}]
```

## Reading the risk report

- **k** is the size of the smallest group that shares the same known traits. k of 1 means that at least one person is unique.
- **l** is the smallest number of different sensitive values in a group. If l is 1, knowing the group reveals the value, even with a large k.
- Common thresholds for k lie between 3 and 11, depending on the field and the release. Ask the data owner.
- More detail for research means more risk. If k cannot be reached without spoiling the data, restrict access and publish the metadata.

## What the numbers miss

Rare events in the news, dates of birth of twins, exact places, handwriting, quotations found by a search engine, file properties, and other datasets about the same people. A small group can be harmed even when nobody in it is identified.
