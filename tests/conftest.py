import json
import subprocess
import sys
from pathlib import Path

import pytest

try:
    import matplotlib
    matplotlib.use("Agg")
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    """Tests never touch the network and never inherit a user's folder limits."""
    monkeypatch.setenv("PHDRI_OFFLINE", "1")
    monkeypatch.delenv("PHDRI_ALLOWED_ROOTS", raising=False)


@pytest.fixture
def cli():
    def run(*args):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "phd.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
        out = json.loads(r.stdout)
        assert (r.returncode == 0) == out["ok"], r.stderr
        return out
    return run


PAPER = [
    ("Effects of Sleep Duration on Memory Recall in Adults", 16),
    ("A. Researcher and B. Scholar", 10),
    ("doi: 10.1234/example.5678", 9),
    ("Abstract", 12),
    ("We conducted a randomised controlled trial of sleep extension. A total of 84 participants were enrolled. "
     "This study shows that longer sleep improved recall (p = 0.012).", 10),
    ("1. Introduction", 12),
    ("Memory is affected by sleep. In this paper we propose a simple protocol for sleep extension.", 10),
    ("2. Methods", 12),
    ("Participants were randomly allocated to two arms (n = 42 per arm). Data are available at https://osf.io/abcde.", 10),
    ("3. Results", 12),
    ("Recall improved by 12.5% in the extension arm compared with the control arm.", 10),
    ("4. Limitations", 12),
    ("The small sample limits precision. Future research should recruit older adults.", 10),
    ("References", 12),
    ("Smith, J. (2019). Sleep and memory. Journal of Examples, 1(2), 3-4.", 10),
]


@pytest.fixture
def make_pdf(tmp_path):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    def make(blocks=PAPER, name="paper.pdf", **kw):
        f = tmp_path / name
        SimpleDocTemplate(str(f), **kw).build([Paragraph(t, ParagraphStyle("s", fontSize=s, leading=s * 1.4, spaceAfter=6)) for t, s in blocks])
        return f
    return make
