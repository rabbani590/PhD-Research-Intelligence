"""Compare the meta-analysis with R (metafor) on data sets of 13 published meta-analyses (metadat). Needs R with both packages.

    python scripts/meta_check.py
"""
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from phdri import meta  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["Rscript", str(ROOT / "tests" / "data" / "meta-check.R"), tmp], check=True)
        n, worst = 0, 0.0
        for r in csv.DictReader(open(Path(tmp) / "R.csv", encoding="utf-8")):
            x = meta.analyse(Path(tmp) / f"{r['name']}.csv", measure={"ZCOR": "COR"}.get(r["m"], r["m"]), method=r["meth"], hartung_knapp=r["hk"] == "TRUE")
            h, p = x["heterogeneity"], x["pooled"]
            gap = max(abs(a - float(r[k])) / max(1, abs(float(r[k]))) for a, k in zip((p["estimate"], *p["ci"], h["tau2"], h["i2"], h["q"]), ("est", "lb", "ub", "tau2", "I2", "Q")))
            n, worst = n + 1, max(worst, gap)
            if gap > 1e-5:
                print("differs:", r["name"], r["meth"], gap)
        print(f"{n} analyses, largest difference {worst:.1e}")
        for name, m, published in (("bcg", "RR", "0.49 (0.34 to 0.70), Colditz 1994"), ("hackshaw1998_GEN", "GEN", "1.24 (1.13 to 1.36), Hackshaw 1997")):
            p = meta.analyse(Path(tmp) / f"{name}.csv", measure=m, method="DL", hartung_knapp=False)["pooled"]
            print(name, "{:.2f} ({:.2f} to {:.2f})".format(*(math.exp(v) for v in (p["estimate"], *p["ci"]))), "published:", published)
        return worst > 1e-5


if __name__ == "__main__":
    sys.exit(main())
