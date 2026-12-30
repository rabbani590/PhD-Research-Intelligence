# Testing scientific code

The difficulty is that the right answer is often unknown. Use what is known instead.

| Source of truth | Example |
|---|---|
| Exact solution | Decay with a constant rate; a straight-line fit through exact points |
| Published benchmark | A table in a paper or a standard test problem, with the reference in the test |
| Second implementation | The same analysis in R and Python |
| Conservation or limits | Mass stays the same; probability adds up to 1; zero input gives zero output |
| Symmetry | Turning or renaming the input turns the output the same way |
| Known change | Doubling the resolution cuts the error by the expected factor |
| Simulated data | Recover the parameters that made the data |

## Tolerances

Do not compare floats with equality. Choose the tolerance from the method and not from what makes the test pass: about 1e-10 for direct arithmetic, the solver tolerance for an integration, and a band from the standard error for a random method.

## Kinds of test

- **Unit:** one function, quick, many cases, also bad input.
- **Integration:** the whole path on a small dataset, compared with stored output that someone checked by hand.
- **Regression:** each fixed bug keeps its smallest case.

Coverage says which lines ran, and not whether their result was right. State it as a figure with the tool that measured it, or leave it out.

## Order of work for old code

1. Store the present output on a small dataset.
2. Add tests with known answers around the central formula.
3. Change the structure in small steps and run the tests after each.
