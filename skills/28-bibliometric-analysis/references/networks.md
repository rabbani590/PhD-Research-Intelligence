# Reading networks

## How links are counted

Each record adds one link between every pair of its keywords, authors or countries (full counting). A record with 100 authors adds 4,950 links and can dominate a map, so records with more than 100 authors are left out of the author network and the number is shown.

**Association strength** divides the links seen between two items by the links expected from how often each occurs. Without it, common words such as "study" sit in the centre of everything.

## Groups

Groups come from the Louvain method. Its result depends on the smallest count allowed, the number of items, the seed and the spelling of terms. A modularity below about 0.3 means that groups overlap strongly: describe the map as one field.

## Position of themes

For keyword groups the output gives two figures:

- **Centrality:** links to other groups. High means important for the whole field.
- **Density:** links inside the group. High means internally developed.

| | Low density | High density |
|---|---|---|
| **High centrality** | basic, wide themes | motor themes |
| **Low centrality** | new or fading | specialised, apart |

The borders are the medians of this set. "New or fading" can only be decided by looking at the years.

## Four citation networks

| Method | Links two papers when | Shows |
|---|---|---|
| Direct citation | one cites the other | history |
| Co-citation | later papers cite both | the established base; new papers are missing |
| Coupling | both cite the same works | present research fronts |
| Co-words | they share keywords | topics |

## Sentences that hold

"In this set of 1,204 Scopus records, terms on X and Y formed separate groups, at thresholds of 5 and 10." Not: "Research on X and Y is disconnected." The second needs reading.
