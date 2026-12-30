# Guide for supervisors

You keep the judgement. The plugin does the part that takes hours: reading for contradictions, recalculating numbers, checking references, and keeping track of what was agreed.

## Install

See [Installation](INSTALLATION.md). In Claude Code, type `/` to see the skills.

## Review a thesis or a paper

Ask: *"Prepare a supervisor review of thesis.docx. The references are in refs.bib."*

Claude reads the text in 13 areas and writes a draft in ten parts: overview, strengths, critical concerns, methodological problems, evidence gaps, statistical issues, citation issues, revisions needed, readiness, next steps. Each point is Critical, Major, Moderate or Minor, quotes the text, and says what would solve it.

**Every point is a draft until you decide.** Tell Claude, or use the commands:

```
python scripts/phd.py supervision status review
python scripts/phd.py supervision decide review --id F3 --outcome confirmed --by "Dr Lind"
python scripts/phd.py supervision decide review --id F5 --outcome dropped --by "Dr Lind" --note "Explained in 3.2"
python scripts/phd.py supervision conclude review --by "Dr Lind" --text "Ready for the committee after F3 is solved."
python scripts/phd.py supervision report review --out review.docx
python scripts/phd.py supervision revise review thesis-v2.docx
```

| Look at first | Why |
|---|---|
| "Not read" in the status | For a long thesis, parts may be left. The report names them |
| Critical points | Is the quotation in its context? The program checks the words and not the fairness |
| Points about your field's customs | Claude knows textbooks better than local practice |

It does not approve a thesis, does not predict examiners, and does not know what you agreed in the corridor.

**Ask the student first** if the text is unpublished, and check whether your university allows an AI service for it.

## Other uses

| Ask | Result |
|---|---|
| "Turn these meeting notes into actions" | One owner, one date and one visible result for each |
| "Show the dashboard of this project" | Milestones, chapters, delays. Private notes of the student are not shown |
| "Check the statistics reported in this paper" | Every p-value that can be recalculated |
| "Which claims in this chapter have no source?" | A list, with an evidence record if the student keeps one |
| "Challenge this paper in Defence Mode" | Four separate reviewers for method, evidence, statistics and conclusions |

## When something is wrong

Tell Claude what is wrong, and record it: `project add` with the type `issue`. A finding that you drop stays in the record with your reason, so it does not come back in the next round.

Taking part in the pilot helps most: [guide for participants](../pilot/GUIDE_FOR_PARTICIPANTS.md).
