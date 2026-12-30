"""phd.py translate: protect, restore, glossary, Word files and comparison. The translation itself is made by Claude or a person."""


def register(group, cmd, A):
    def m():
        from phdri import translate

        return translate

    f, out = A("file"), A("--out", required=True)
    src, tgt = A("--from", dest="src", default="en", metavar="LANG"), A("--to", dest="tgt", required=True, metavar="LANG", help="en, hi, te, ar, fr, de, es, zh, ja")
    g = group("translate", "Support for academic translation")
    cmd(g, "protect", "Replace equations, citations and statistics by marks", lambda a: m().protect(a.file, a.out), f, out)
    cmd(g, "restore", "Put the protected pieces back", lambda a: m().restore(a.file, a.key, a.out), f, A("--key", required=True, metavar="FILE"), out)
    cmd(g, "terms", "Candidate terms for a glossary", lambda a: m().terms(a.file, a.out, a.least), f, A("--least", type=int, default=3), out)
    cmd(g, "pull", "Take the text out of a .docx as segments", lambda a: m().pull(a.file, a.out), f, out)
    cmd(g, "push", "Put translated segments into a copy of the .docx", lambda a: m().push(a.file, a.segments, a.out, a.tgt), f, A("--segments", required=True, metavar="FILE"), tgt, out)
    cmd(g, "check", "Compare a source with its translation", lambda a: m().compare(a.file, a.translation, a.src, a.tgt, a.glossary, a.out), f, A("translation"), src, tgt, A("--glossary", metavar="FILE"), A("--out"))
    cmd(g, "bilingual", "Source and translation side by side", lambda a: m().bilingual(a.file, a.translation, a.out, a.src, a.tgt), f, A("translation"), src, tgt, out)
