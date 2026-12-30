# Reading networks without over-reading them

| Measure | What it counts | What it does not show |
|---|---|---|
| Direct citation | One paper lists another | Agreement, use or importance. Papers are also cited to be criticised |
| Bibliographic coupling (Kessler, 1963) | References that two papers share | Similar conclusions. It is fixed at publication and suits recent papers |
| Co-citation (Small, 1973) | How often two works are cited together | Direct relation. It grows with age, so recent work is invisible |
| Co-authorship | Papers written together | Who did what. Team sizes differ greatly between fields |
| Betweenness | How often a node lies on shortest chains | Influence. Generic terms such as "survey" score high because everyone uses them |
| Louvain groups (Blondel et al., 2008) | Sets with more links inside than expected | Schools of thought. Groups change with seed and resolution |

## Before interpreting

1. **Boundary.** The network ends where the search ended. A bridge between two groups may only reflect two search strings.
2. **Coverage.** Check how many papers have each kind of link. Uncoded is not the same as absent.
3. **Names.** Common family names, transliteration and name changes split or join people. Read `ambiguous_authors`.
4. **Time.** Older papers have had longer to be cited. Compare papers of similar age.
5. **Stability.** Run `communities` with two or three seeds. If the groups move, describe only what stays.

## Groups

`communities` reports modularity, the share of links inside groups beyond what chance would give. Below about 0.3 the grouping is weak and should not carry an argument. The value also depends on the size of the network, so do not compare it between networks. Name a group only after reading several of its papers. The researcher names it.

## Themes

A rising count can come from more papers in total, from a wider search or from a new keyword for an old idea. The command uses shares per year for the first. The other two need your knowledge of the search and the field. The latest year is often incomplete in the databases.

## Contradictions

Two findings contradict each other only when they answer the same question. Common reasons for apparent disagreement: different populations, measures, follow-up times, comparison groups, small samples, and analysis choices. "Significant" in one study and "not significant" in another is often compatible with one common effect. Compare estimates and intervals.
