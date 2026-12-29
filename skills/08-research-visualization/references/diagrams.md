# Diagrams

## Conceptual and theoretical frameworks

Settle these before drawing:

1. **Constructs:** each has a definition and a source.
2. **Relations:** each arrow has a basis. Label it `theory` (cite), `prior evidence` (cite) or `proposed here`.
3. **Type of arrow:** influence, association, sequence or part-of. Use one meaning per arrow style and give a key.
4. **Fit:** quantitative models show variables and hypotheses (H1, H2). An interpretive study shows sensitising concepts and usually no hypotheses.

A moderator points at an arrow, not at a box. If the tool cannot draw that, add a node labelled "moderates A to B" and explain it in the caption.

```json
{"kind": "framework", "name": "fig1", "width_mm": 170, "formats": ["svg", "png"],
 "nodes": [{"id": "sup", "label": "Supervisor support", "layer": 0},
           {"id": "eff", "label": "Self-efficacy", "layer": 1},
           {"id": "prog", "label": "Thesis progress", "layer": 2}],
 "edges": [{"from": "sup", "to": "eff", "label": "H1"},
           {"from": "eff", "to": "prog", "label": "H2"}]}
```

`layer` sets the column from left to right. Keep to about 12 nodes, and split a bigger model into panels.

## Experimental workflows and architecture diagrams

- One reading direction. Verb phrases for steps ("Filter reads"), nouns for components ("Feature store").
- Show n entering and leaving each stage where cases can be lost.
- Mark decision points, repeats and blinding.
- In architecture diagrams, separate data flow from control flow, and mark what is new against what is reused.
- The diagram must match the method that was actually carried out, not the original plan.

Use `"kind": "workflow"` with the same `nodes` and `edges`.

## PRISMA flow

Use counts from the screening log. Take them from `phd.py lit prisma`, which checks the arithmetic. Never adjust a number so that the boxes add up: find the missing records.

## Mermaid fallback

```mermaid
flowchart LR
  sup[Supervisor support] -->|H1| eff[Self-efficacy]
  eff -->|H2| prog[Thesis progress]
```

Use it for drafts. Export to vector format for submission.
