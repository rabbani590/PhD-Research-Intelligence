"""phd.py sim: simulation and modelling."""


def register(group, cmd, A):
    def m():
        from phdri import simulate

        return simulate

    def js(path):
        from phdri.common import read_json

        return read_json(path)

    def nums(t):
        from phdri.common import PhdriError

        try:
            return [float(x) for x in t.split(",")]
        except ValueError as exc:
            raise PhdriError("invalid_input", "Give numbers separated by commas.") from exc

    def write_code(a):
        r = m().code(m().load(a.file), a.language)
        if a.out:
            from phdri.common import write_atomic

            r["file"] = str(write_atomic(a.out, r["code"]))
        return r

    f, o, at, data, seed = A("file"), A("--output"), A("--at", default="last", choices=["last", "maximum", "minimum", "mean"]), A("--data", required=True, help="measured data"), A("--seed", type=int, default=0)
    time, obs, sheet, out = A("--time", default="t", metavar="COLUMN"), A("--observed", metavar="COLUMN"), A("--sheet"), A("--out")
    g = group("sim", "Simulate, calibrate and test models")
    cmd(g, "plan", "Write the model specification", lambda a: m().plan(m().load(a.file), a.out), f, A("--out", required=True))
    cmd(g, "run", "Solve the model and check the solver error", lambda a: m().run(m().load(a.file), a.out), f, out)
    cmd(g, "sensitivity", "Which inputs matter", lambda a: m().sensitivity(m().load(a.file), a.method, a.output, a.at, a.samples, a.seed), f, A("--method", default="sobol", choices=["sobol", "morris"]), o, at, A("--samples", type=int, default=1024), seed)
    cmd(g, "uncertainty", "Spread of the result from uncertain inputs", lambda a: m().uncertainty(m().load(a.file), a.output, a.at, a.samples, a.seed, a.threshold, a.out), f, o, at, A("--samples", type=int, default=2000), seed, A("--threshold", type=float), out)
    cmd(g, "calibrate", "Fit parameters to measurements", lambda a: m().calibrate(m().load(a.file), a.data, a.output, a.fit.split(",") if a.fit else None, a.time, a.observed, a.holdout, a.starts, a.seed, a.sheet, a.out), f, data, o, A("--fit", metavar="PARAMETERS"), time, obs, A("--holdout", type=float, default=0.0), A("--starts", type=int, default=8), seed, sheet, out)
    cmd(g, "validate", "Compare the model with independent measurements", lambda a: m().validate_model(m().load(a.file), a.data, a.output, a.time, a.observed, a.tolerance, a.sheet), f, data, o, time, obs, A("--tolerance", type=float), sheet)
    cmd(g, "compare", "Rank fitted models", lambda a: m().compare(js(a.file)), f)
    cmd(g, "grid", "Grid convergence index from three meshes", lambda a: m().grid(nums(a.cells), nums(a.values), a.dimensions, a.order), A("--cells", required=True), A("--values", required=True), A("--dimensions", type=int, default=2, choices=[1, 2, 3]), A("--order", type=float, help="order that the scheme should have"))
    cmd(g, "code", "Write the model as a Python, MATLAB or R script", write_code, f, A("--language", required=True, choices=["python", "matlab", "r"]), out)
