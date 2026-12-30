---
name: 08-research-visualization
description: "Designs publication-ready research figures with reproducible scripts: statistical plots, heatmaps, forest plots, conceptual frameworks, experimental workflows, architecture diagrams and PRISMA diagrams. Use when the user says 'plot my results', 'make a figure for my paper', 'draw my conceptual framework', 'create an architecture diagram', 'visualise this dataset', 'improve this chart', or needs a figure to meet journal requirements."
---

# Research visualization

A research figure makes one comparison easy to see and hard to misread. Every plotted value comes from the researcher's data, and a script can regenerate the figure.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/choosing-a-figure.md` to pick the form. For diagrams also read `references/diagrams.md`.
3. Ask for the journal's or university's figure rules: width, resolution, file type, colour, font size.

## Inputs

- The data file, or the actual computed results. Never plot numbers invented to "show what it could look like" unless the figure itself says `ILLUSTRATIVE` (`"illustrative": true`). Results of a model that was run are marked `"simulated": true`.
- The one sentence that the reader should take from the figure.
- The unit of analysis, the n in each group, and what any error bar will mean.
- For diagrams: components, relations, and the source of each relation (theory, data or proposal).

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

**No tool?** Write a complete matplotlib or ggplot2 script for the user to run, or a Mermaid diagram for frameworks and workflows. Say that it has not been run.

### 5. Look at the result

Open the image. Check overlapping labels, clipped text, legend position, legibility at printed size, and whether the message in step 1 is what the eye sees first. Fix and render again.

### 6. Write the caption

Use `templates/figure-caption.md`. A reader should understand the figure without the text.

### 7. Researcher gate

For conceptual frameworks, list every arrow with its basis and ask the researcher to confirm each one. An arrow is a claim.

## Outputs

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
