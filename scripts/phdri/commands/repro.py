"""phd.py repro: dataset versions, environments, recorded runs and repeat checks."""


def register(group, cmd, A):
    def on(fn):
        def go(a):
            from phdri import repro

            return fn(repro, a)
        return go

    def entry(m, a):
        import phd

        return m.log(a.dir, phd.js(a.data, "--data"))

    d = A("dir")
    g = group("repro", "Reproducibility")
    cmd(g, "dataset", "Register a version of a dataset", on(lambda m, a: m.add_dataset(a.dir, a.file, a.name, a.note, a.parent, a.snapshot)), d, A("file"), A("--name"), A("--note"), A("--parent", metavar="ID"), A("--snapshot", action="store_true", help="keep a copy"))
    cmd(g, "diff", "Compare two dataset versions", on(lambda m, a: m.diff(a.dir, a.old, a.new, a.key, a.show_values)), d, A("old"), A("new"), A("--key"), A("--show-values", action="store_true"))
    cmd(g, "env", "Record or compare the software environment", on(lambda m, a: m.environment(a.dir, a.compare, a.lock)), d, A("--compare", metavar="ID"), A("--lock", metavar="FILE", help="write exact Python versions"))
    cmd(g, "run", "Run a script and record it", on(lambda m, a: m.run(a.dir, a.argv, a.input or [], a.output or [], a.seed, a.timeout, a.note)), d, A("--input", action="append"), A("--output", action="append"),
        A("--seed", type=int, help="given to the script as PHDRI_SEED"), A("--timeout", type=int, default=3600), A("--note"), A("argv", nargs="+", metavar="-- PROGRAM ARGS"))
    cmd(g, "check", "Repeat a run and compare its outputs", on(lambda m, a: m.check(a.dir, a.run, a.tolerance, a.timeout)), d, A("run"), A("--tolerance", type=float, default=0.0), A("--timeout", type=int, default=3600))
    cmd(g, "log", "Record an experiment that was run elsewhere", on(entry), d, A("--data", required=True))
    cmd(g, "trace", "Follow a result back to its data", on(lambda m, a: m.trace(a.dir, a.file)), d, A("file"))
    cmd(g, "verify", "Find recorded files that changed", on(lambda m, a: m.verify(a.dir)), d)
    cmd(g, "show", "Show the record", on(lambda m, a: m.show(a.dir)), d)
    cmd(g, "seeds", "Find scripts that use random numbers without a seed", on(lambda m, a: m.scan_seeds(a.paths)), A("paths", nargs="+"))
    cmd(g, "notebook", "Check a notebook's saved state", on(lambda m, a: m.notebook(a.file)), A("file"))
    cmd(g, "report", "Write a reproducibility report", on(lambda m, a: m.report(a.dir, a.out)), d, A("--out", required=True))
