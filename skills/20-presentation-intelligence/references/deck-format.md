# Deck specification

A JSON file checked against `schemas/deck.schema.json`. Paths of figures are relative to the JSON file.

## Top level

| Field | Meaning |
|---|---|
| `type` | `seminar`, `conference`, `defence` or `poster` |
| `title`, `subtitle`, `author`, `affiliation`, `event`, `date` | Title slide or poster band |
| `minutes` | Speaking time, without questions |
| `accent` | One dark colour such as `#1b64be`; white text must be readable on it |
| `slides` | For talks |
| `sections`, `size`, `columns`, `contact` | For posters, see `references/posters.md` |
| `references` | List of finished entries; they fill as many slides as needed |

## A slide

`title` is required. Then choose **one** kind of content:

| Content | Fields |
|---|---|
| Part divider | `"section": true`, optional `text` |
| One statement | `text` |
| Points | `bullets`, optional `text` above |
| Two columns | `left` and `right`, each `{"heading": "", "bullets": []}`, optional `text` above |
| Figure | `figure`, optional `bullets` or `text` beside it |
| Table | `table`, optional `bullets` or `text` above |

Also: `source`, `notes`, `minutes`, `backup`.

```json
{"title": "Recall was higher after extended sleep",
 "bullets": ["Same direction in both age groups"],
 "figure": {"path": "recall.png", "alt": "Bar chart: the extended group recalled more words than the control group", "caption": "Words recalled by group", "source": "Own data, thesis Table 4.2"},
 "notes": "Start with the axes. ...", "minutes": 2}
```

`table` is `{"columns": [], "rows": [[]], "caption": "", "source": ""}` with at most 8 columns.

## What the builder decides

Text size is chosen from a fixed range (18 to 32 points for main text), and text that does not fit is refused. Fonts are Calibri. Slide numbers are live fields. Tables keep to one accent colour, with numbers aligned to the right.

## Refusals

| Code | Reason | Do this |
|---|---|---|
| `unsourced_number` | A result such as `12.5%` or `p = .03` has no `source` | Add the source, or mark the slide ILLUSTRATIVE if the number is invented as an example (SIMULATED does not replace the source) |
| `too_much_text` | Does not fit at a readable size | Shorten, split, or move to notes |
| `low_contrast` | Accent colour too light | Choose a darker one |
| `bad_format` | SVG, PDF or a damaged picture | Export as PNG at 300 dpi |
| `would_overwrite` | The file exists | Choose a new name |
