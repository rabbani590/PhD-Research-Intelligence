# Study data table

Save as `studies.csv` with one row per study. Keep the location columns: the software ignores them, readers need them.

For two means (`SMD`, `MD`):

`study,m1,sd1,n1,m2,sd2,n2,where,sd_source,checked_by,risk_of_bias`

For two groups with events (`OR`, `RR`, `RD`):

`study,events1,n1,events2,n2,where,checked_by,risk_of_bias`

| Column | Content |
|---|---|
| `study` | First author and year, unique |
| group 1, group 2 | The same order in every row: intervention or exposed first |
| `where` | Page and table, such as "p. 7, Table 2" |
| `sd_source` | "reported", "from SE", "from interval" or "from authors" |
| `checked_by` | The second person who compared the row with the paper |

Standard deviation from a standard error: SE times the square root of n. From a 95% interval of one mean in a large group: square root of n, times the width, divided by 3.92. Standard deviations must not be taken from the interval of a difference as if it belonged to one group.

Studies that could not be entered:

| Study | What is missing | Authors contacted | Effect on the conclusion |
|---|---|---|---|
