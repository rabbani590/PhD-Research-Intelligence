# What to look for in research code

`phd.py software inspect` finds patterns. These need a reader.

## Could change results

| Question | Typical error |
|---|---|
| Are the right rows used? | A merge that repeats or drops rows; a filter applied twice; test data in training |
| Are missing values handled on purpose? | -99 read as a number; a mean that skips gaps without saying so |
| Are units and scales the same? | Degrees and radians; per hour and per second; log and natural log |
| Does the formula match the paper? | A different definition of variance, n or n - 1; a sign |
| Is the index right? | First element 0 or 1; the last element left out |
| Do numbers survive? | Whole-number division, overflow, subtraction of nearly equal numbers, single precision |
| Does order matter? | Sorting one array and not its partner; results that depend on file order |
| Is randomness controlled? | No seed; the same seed in every parallel worker |

## Could break

Paths that exist on one computer, files left open, errors that are caught and hidden, functions that change their input, packages without versions, outputs that overwrite inputs.

## Could be clearer

One function does one thing. Names state content and unit, such as `flow_m3_s`. Constants have a name and a source. Comments give reasons. Copied blocks become a function.

## Notes by language

- **Python:** a list as default argument is shared between calls; pandas aligns on the index; a view may change the original.
- **R:** `T` and `F` can be overwritten; factors turn into codes with `as.numeric`; vectors are recycled silently.
- **MATLAB:** `*` and `.*` differ; variables stay in the workspace, so test in a clean one; implicit expansion can hide a shape error.
- **C and C++:** compile with all warnings and run once with the address and undefined-behaviour sanitizers; check array limits and uninitialised values.
- **Java:** compare strings with `equals`; `int` overflows silently; close files with try-with-resources.
