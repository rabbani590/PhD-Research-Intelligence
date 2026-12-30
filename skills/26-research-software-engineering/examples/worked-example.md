# Worked example (ILLUSTRATIVE)

The project, findings and timings are invented to show the method.

**Request:** "My Python script gives slightly different energy totals from my colleague's R code. Can you check it?"

**Look:** `software inspect` listed a fixed path, no tests, and one `except: pass` around the file reader.

**Reduce:** ten rows were enough to show the difference. Row 7 had an empty cell. The `except` skipped the whole file block, so three hours were lost without a message.

**Test before the fix:** a file with one empty cell and a total worked out by hand, 41.5 kWh. It failed with 30.2, which confirmed the cause.

**Fix:** read empty cells as missing, count them, and stop if more than one percent are missing.

**Report to the researcher:**

> Run here: `python -m pytest`, 6 passed. The total for 2025 changes from 11,842 to 12,130 kWh. Table 3 and Figure 5 use this number and need to be made again. The R code was read and not run, because its data file was not provided.

**Speed:** the researcher then asked for a faster version. Both gave the same totals to 1e-9. Medians of ten runs on this laptop were 8.4 s and 0.6 s. Time grew about in proportion to the number of rows for both, so the new version is quicker by a constant factor and not a better algorithm.

**What was not claimed:** that the code is now free of errors. The report lists the solar module as not reviewed.
