---
name: 08-research-visualization
description: "Research figures and diagrams with captions: plots, heatmaps, frameworks, workflows, PRISMA. Use when results or a concept need a figure. Maps: 29. Slides: 20."
---

# Research visualization

A research figure makes one comparison easy to see and hard to misread. Every plotted value comes from the researcher's data, and a script can regenerate the figure.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/choosing-a-figure.md` to pick the form. For diagrams also read `references/diagrams.md`.
3. The journal's or university's figure rules decide width, resolution, file type, colour and font size. Use them when they are known.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Where are the data or the computed results?
2. What should the reader take from the figure, in one sentence?
3. Where will it appear, and which size and file rules apply?

Also useful, but not worth a fourth question (look it up, or assume it and say so): unit of analysis, n of each group, meaning of the error bars, and for diagrams the source of each relation. Never plot invented numbers unless the figure says `ILLUSTRATIVE` (`"illustrative": true`). Results of a model that was run are marked `"simulated": true`.

## Workflow

### 1. State the message

Write it as a sentence: "Yield rises with temperature up to about 60 °C, then falls." If no sentence comes, a table may serve better.

### 2. Choose the form

| Purpose | Use | Avoid |
|---|---|---|
| Compare groups, small n | `scatter` of points by group, or `box` | Bar of means hiding the points |
| Compare groups, large n | `box`, `violin` | |
| Counts or proportions | `bar` starting at zero | Pie with many slices |
| Change over time or dose | `line` | Lines joining unordered categories |
| Relation of two variables | `scatter` | Two y-axes |
| Distribution | `histogram` | |
| Matrix or correlation | `heatmap` | Rainbow colours |
| Effects across studies or models | `forest` | |
| Classifier errors | `confusion` | Accuracy bar alone |
| Theory or variables | `framework` | |
| Procedure or system | `workflow` | |
| Review screening | `prisma` | |

### 3. Write the specification

```json
{"kind": "box", "data": "clean.csv", "x": "group", "y": "score",
 "title": "", "xlabel": "Teaching method", "ylabel": "Test score (0-100)",
 "error": "none", "width_mm": 85, "formats": ["png", "svg", "pdf"], "name": "fig2"}
```

- `width_mm`: 85 for one column, 170 for full width.
- `error`: `ci95`, `sd`, `se` or `none`. SD describes spread. A CI describes precision. The caption must say which.
- Leave `title` empty for journals; the caption does that work.
- `framework` and `workflow` use `nodes` and `edges`; `prisma` uses `counts`. See `references/diagrams.md`.

### 4. Render

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" viz render fig2.json --out figures/
```

The output folder holds the figure files and the script that made them. Keep both with the data.

### 5. Look at the result

Open the image. Check overlapping labels, clipped text, legend position, legibility at printed size, and whether the message in step 1 is what the eye sees first. Fix and render again.

### 6. Write the caption

Use `templates/figure-caption.md`. A reader should understand the figure without the text.

### 7. Researcher gate

For conceptual frameworks, list every arrow with its basis and ask the researcher to confirm each one. An arrow is a claim.

## If something is missing

- **Python:** Write a complete matplotlib or ggplot2 script for the user to run, or a Mermaid diagram. Say that it has not been run.
- **Internet:** Everything runs offline.
- **Files:** Without data, give the design and an empty specification. For a diagram, a list of parts and relations is enough.

## Outputs

**Main result:** One figure file with its caption, and the script that made it. Give this first. The rest supports it.

- Figure in PNG (300 dpi) and vector format (SVG, PDF)
- The script and specification that reproduce it
- Caption with n, error definition, test and source
- Alt text

## Quality checks

- [ ] Every value traces to a named data file or cited source
- [ ] Bars start at zero; any axis break or log scale is stated
- [ ] n and the meaning of error bars are in the caption
- [ ] The figure can be read in greyscale; colour is not the only cue
- [ ] Text is at least about 7 pt at final printed size
- [ ] Units appear on every axis
- [ ] Excluded points are disclosed
- [ ] The script runs from the data file to the same figure

## Boundaries

- Do not cut an axis, drop points, smooth or change bins to strengthen a result. Say plainly when a requested change would mislead, and offer an honest version.
- Do not edit scientific images (blots, microscopy, scans) beyond adjustments applied to the whole image and disclosed. Never remove, move or duplicate features.
- Redrawing a published figure still needs attribution, and often permission.
- Statistics come from skill 05. PRISMA counts come from skill 02. Thesis numbering is in skill 09.

## Hand over

Maps: `29-gis-geospatial`. Networks of literature: `28-bibliometric-analysis`. Calibration and error plots of models: `30-ai-model-evaluation`.
