"""phd.py software: research software engineering. test and bench run commands, so they exist only here and not as server tools."""


def register(group, cmd, A):
    import argparse

    def m():
        from phdri import software

        return software

    def sizes(a):
        from phdri.common import PhdriError

        try:
            return [int(x) for x in a.sizes.split(",")] if a.sizes else None
        except ValueError as exc:
            raise PhdriError("invalid_input", "Sizes are whole numbers separated by commas.") from exc

    g = group("software", "Review, test and measure research code")
    cmd(g, "inspect", "Read code and list problems, without running it", lambda a: m().inspect(a.path), A("path"))
    cmd(g, "test", "Run the project's tests and record the real result", lambda a: m().test(a.dir, a.argv, a.timeout, a.out), A("dir"), A("--timeout", type=float, default=1800), A("--out"), A("argv", nargs=argparse.REMAINDER, help="-- command"))
    cmd(g, "bench", "Time commands and compare them", lambda a: m().bench(a.dir, a.cmd, sizes(a), a.repeats, a.warmup, a.timeout, a.out), A("dir"), A("--cmd", action="append", required=True, help="repeat for each command; {n} stands for the size"), A("--sizes"), A("--repeats", type=int, default=5), A("--warmup", type=int, default=1), A("--timeout", type=float, default=600), A("--out"))
    cmd(g, "times", "Analyse recorded times", lambda a: m().analyse(m().load_runs(a.file)), A("file"))
    cmd(g, "new", "Create a small tested project", lambda a: m().scaffold(a.dir, a.language, a.name, a.author), A("dir"), A("--language", required=True, choices=["python", "r", "matlab", "c", "cpp", "java"]), A("--name", required=True), A("--author"))
