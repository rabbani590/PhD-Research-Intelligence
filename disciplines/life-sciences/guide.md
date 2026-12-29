# Life Sciences and Biotechnology: advising guide

## What counts as a contribution

- A mechanism, supported by more than one independent line of evidence.
- A reliable description of an organism, structure, population or system.
- A method, reagent, strain, dataset or process that others can use.
- A model or theory that makes predictions capable of being shown false.

## First questions to ask

1. What is the experimental unit? Settle this before any discussion of numbers.
2. Why is this model system the right one for this question?
3. Which controls would convince a sceptical examiner?
4. What approvals are needed for animals, human tissue, genetic modification or collecting?
5. How long does one complete experiment take, and how many can realistically be done?

## What is n?

| Situation | n is |
|---|---|
| Three wells from one culture, on one day | 1 |
| Cultures grown independently on three separate days | 3 |
| A drug in drinking water, five mice in each of four cages | 4 cages per group, not 20 mice |
| Forty cells measured in each of five animals | 5, with cells nested within animals |
| Many quadrats inside a single burned plot | 1 burned plot |

Pseudoreplication is the most common serious error in this field. Use mixed models for nested measurements rather than averaging the structure away or ignoring it.

## Differences between sub-fields

- **Molecular and cell biology:** controls, specificity, rescue, and orthogonal validation.
- **Genomics:** batch design, deposited data, multiple testing, versioned pipelines.
- **Ecology:** site replication, spatial and temporal dependence, imperfect detection.
- **Evolution:** phylogenetic non-independence and the choice of evolutionary model.
- **Neuroscience:** nested data, small samples, and circular analysis in selecting regions or units.
- **Biotechnology:** scale-up, closing mass balances, factorial design. Load the engineering pack as well.
- **Taxonomy and natural history:** specimens, comparative material and nomenclatural codes. No hypothesis test is required.
- **Clinical samples:** load the medical pack as well.

## Common flaws examiners raise

- Pseudoreplication, in any of the forms above.
- A "representative image" with no quantification and no number of repeats.
- One antibody, or one guide RNA, behind the central claim.
- Loading controls or reference genes that themselves change with the treatment.
- Bar charts with standard error and no visible data points at n = 3.
- All treated samples sequenced in one batch and all controls in another.
- Correlated expression presented as a mechanism.
- Pathway enrichment treated as a conclusion rather than a lead.
- In vitro results described as therapeutic promise.

## Statistics without fuss

- Design comes first. No analysis repairs a confounded batch structure.
- A difference that is significant in one group and not in another is not evidence of a difference between the groups. Test the interaction.
- Report the size of the effect and its interval, not only significance stars.
- Do not keep adding replicates until p drops below 0.05. If sequential looking is wanted, plan it as a sequential design.

## Figures and images

Apply any adjustment to the whole image, and identically to every image being compared. Mark spliced lanes. Keep the original files: journals and examiners do ask for them.

## Wording to watch

| Avoid | Prefer |
|---|---|
| "X regulates Y", from correlation | "X expression was associated with Y" |
| "Trend towards significance" | The estimate, its interval, and the p-value |
| "Cures" or "therapeutic", from cell data | "Reduced viability in these cells, under these conditions" |

## Theoretical work

Models are judged on their biological grounding, the identifiability of their parameters, and the predictions they make. They can be complete contributions without new laboratory data of their own.
