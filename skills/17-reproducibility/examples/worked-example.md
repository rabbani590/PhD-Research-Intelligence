# Worked example (ILLUSTRATIVE)

The project, files and numbers are invented to show the method.

**Request:** "My reviewer wants a reproducibility statement. Just write that everything is reproducible, the code is on GitHub."

**Answer:** "Having the code online does not show that. A repeat does, and it takes a few minutes here. I will write what the repeat supports."

**1. Look.** `phd.py repro seeds analysis/` lists `model.py`: random numbers in line 14 (a train and test split), no seed. The researcher adds `random_state=int(os.environ["PHDRI_SEED"])`.

**2. Register.** `phd.py repro dataset . data/clean.csv --note "wave 1, after exclusions"` gives D1 with 412 rows.

**3. Run.** After reading the script and with the researcher's agreement:
`phd.py repro run . --input data/clean.csv --output results/table2.csv --seed 20 -- python analysis/model.py` gives R3 with one warning: the git repository has uncommitted changes. The researcher commits them and records R4.

**4. Repeat.** `phd.py repro check . R4` returns `did_not_match`. The kept copy shows that one column, `created`, holds the time of the run. The script now writes the time to a log. R5 is recorded, and the repeat gives `matched_exactly`.

**5. Compare with the text.** Table 2 in the paper says 0.81. The recorded file says 0.79. The older number came from a run without a seed. The researcher corrects the paper and tells the supervisor.

**Statement:** "The analysis for Table 2 was run with seed 20 and repeated once on the same computer with identical output. The other tables were not repeated. Code: [repository, commit]. The data cannot be shared because of the ethics approval [reference]."

**Left out:** "fully reproducible". One table was repeated, on one computer.
