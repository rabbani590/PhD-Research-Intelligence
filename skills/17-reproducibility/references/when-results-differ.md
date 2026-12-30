# When a repeat gives different results

Work from the cheapest cause to the most expensive one. Change one thing at a time.

| Look at | Sign | Remedy |
|---|---|---|
| Dates, times or paths in the output | Difference in one line or in metadata | Write them to a separate log |
| Image and PDF files | Numbers agree, bytes differ | Compare the table behind the figure. Save the data of every figure as CSV |
| Excel files | Always differ, because they store the time of saving | Write results as CSV, then convert |
| No seed, or a seed that is not used | Differences in all random parts | Set it once at the top and pass it on |
| Row order | Same rows, other order | Sort before saving. Do not rely on database or file listing order |
| Parallel work | Small changes that come and go | One worker for the final run, or seeds for each worker |
| Package versions | Difference after an update | `repro env . --compare ID`, then the package's change notes |
| Last digits only | Relative difference near 1e-12 | Tolerance, stated in the report |
| Notebook state | Right only in the open session | Restart, run all, save |
| Hidden input | Works on one computer only | Search the code for absolute paths, downloads and environment variables |

## Decide what the difference means

1. Is it smaller than the last digit you report? State the tolerance.
2. Does it change an estimate but not the conclusion? Fix the cause, then report the new value.
3. Does it change the conclusion? Stop. The result depends on something uncontrolled. Report this to the supervisor before anything else, and correct text that is already submitted.

Never pick the run that fits the hypothesis. If two runs differ and the cause is unknown, the result is not established.

`repro check` keeps the file from a repeat that did not match in `.phd-research/rerun/`, so that both versions can be compared.
