# Seeds and environments

## Seeds

A seed makes a random sequence repeatable. It does not make a result robust. Choose it before the analysis, report it, and check that conclusions hold for several other seeds.

| Tool | Set it like this |
|---|---|
| Python | `random.seed(s)` |
| NumPy | `rng = np.random.default_rng(s)`, then use `rng` everywhere |
| scikit-learn | `random_state=s` in the splitter **and** in the model |
| PyTorch | `torch.manual_seed(s)`; some GPU operations still vary. `torch.use_deterministic_algorithms(True)` raises an error where they do |
| R | `set.seed(s)`; add `RNGkind()` to the record, because the default for `sample()` changed in R 3.6.0 |

Read the recorder's seed in the script:

```python
seed = int(os.environ["PHDRI_SEED"])
```

```r
set.seed(as.integer(Sys.getenv("PHDRI_SEED")))
```

Trying seeds until a result looks good is a form of p-hacking. Report the planned seed.

`repro seeds` reads the text of the script. It can miss random steps inside packages, and it can flag a line that does not matter. Judge each entry.

## Environments

| Level | What it fixes | Tool |
|---|---|---|
| Versions listed | Readers know what was used | `repro env`, `sessionInfo()` |
| Versions locked | The same packages can be installed | `repro env --lock`, `renv` in R, `uv` or `pip` with exact versions |
| System fixed | Libraries of the operating system too | Container such as Docker or Apptainer |

A lock file from `repro env` lists everything installed for the Python that runs this tool. Use a separate virtual environment for each project, so that the list stays short and true. Packages installed from a local folder will not install elsewhere from this file.

Numbers can differ in the last digits between processors, operating systems and linear algebra libraries. Compare with a tolerance that is far smaller than the precision you report.
