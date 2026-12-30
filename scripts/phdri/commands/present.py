"""phd.py present: slides, posters, timing and review."""
from __future__ import annotations


def register(group, cmd, A):
    def m():
        from phdri import present

        return present

    def outline(a):
        import json

        from phdri.common import PhdriError, check_path, write_atomic

        r = m().outline(a.type, a.minutes)
        if a.out:
            if check_path(a.out, must_exist=False).exists():
                raise PhdriError("would_overwrite", f"'{a.out}' already exists.", "Choose a new file name.")
            r["file"] = str(write_atomic(a.out, json.dumps(r["spec"], indent=2, ensure_ascii=False)))
        return r

    def timing(a):
        from phdri.common import PhdriError, read_json, validate

        spec = validate(read_json(a.spec), "deck")
        if spec["type"] == "poster":
            raise PhdriError("invalid_input", "A poster has no speaking time.")
        return m().timing(spec)

    g = group("present", "Slides and posters")
    cmd(g, "outline", "Plan a talk for its time slot", outline, A("--type", required=True, choices=["seminar", "conference", "defence"]), A("--minutes", type=float, required=True), A("--out"))
    cmd(g, "build", "Build a PowerPoint deck or poster", lambda a: m().build_file(a.spec, a.out), A("spec"), A("--out", required=True))
    cmd(g, "timing", "Estimate the speaking time", timing, A("spec"))
    cmd(g, "review", "Check a PowerPoint file", lambda a: m().review(a.file, a.minutes), A("file"), A("--minutes", type=float))
