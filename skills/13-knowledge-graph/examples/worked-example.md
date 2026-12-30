# Worked example (ILLUSTRATIVE)

Papers S1 to S24, authors and numbers are invented to show the method.

**Request:** "Here are my 24 coded papers on burnout in doctoral students. Who are the most important authors, and what is the new trend?"

**First answer:** "The graph can show who appears most often in your collection and which topics take a larger share of recent papers. It cannot show importance. I will report both with counts."

**Build:** `phd.py graph build coded.json --out graph.json` gives 24 papers, 41 authors, 9 topics and 5 methods. Ambiguous names: "Khan, S" and "Khan, Sara". The researcher checks both papers, confirms one person and adds the ORCID. After the second build there are 40 authors.

**Coverage:** `graph stats` shows a coded topic for 24 of 24 papers and a dataset for 7 of 24.

**Authors:** two people wrote 4 papers each and share 3 of them. Reported as: "Four of the 24 papers in this collection come from one team, so they should not be counted as independent evidence." This is more useful than a ranking.

**Themes:** remote supervision has 6 papers, all from the last three years. The recent period holds 15 papers and the earlier period 9. The rule needs 10 in each period, so the state is "too few papers to say". The text says: "Six of the 15 papers since 2022 deal with remote supervision, against none of the nine earlier ones. The collection is too small to call this a trend."

**Contradiction:** S3 reports that peer support is linked to lower burnout (p. 11). S9 reports no clear link (p. 7). The tool lists the pair as a candidate. Comparison: S9 has 38 participants and a wide interval that includes the estimate of S3. Decision by the researcher: not a contradiction, but one imprecise study.

**Weak wording:** "Khan is the leading scholar, and remote supervision is an emerging field."
**Supported wording:** the two sentences above, with the search and its date.
