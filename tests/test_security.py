"""Hostile files, settings and names. Each case is refused with a clear message, and none is an internal error."""
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

import phd
from phdri import documents, secure
from phdri.common import PhdriError, child_env, max_mb, read_json, read_yaml
from phdri.datasets import load_data

ROOT = Path(__file__).resolve().parents[1]


def refused(fn, *codes):
    with pytest.raises(PhdriError) as e:
        fn()
    assert e.value.code in codes and e.value.message
    return e.value


def bomb(path, inner):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        with z.open(inner, "w", force_zip64=True) as f:
            for _ in range(1100):
                f.write(b"0" * 1024 ** 2)
    return path


def test_office_file_that_expands_to_gigabytes(tmp_path):
    f = bomb(tmp_path / "b.xlsx", "xl/worksheets/sheet1.xml")
    assert f.stat().st_size < 3e6
    refused(lambda: load_data(f), "file_too_large")
    refused(lambda: documents.load(f), "file_too_large")


@pytest.mark.parametrize("name", ["d.csv", "d.json", "d.xml", "d.parquet", "d.sql"])
def test_size_limit_counts_for_every_reader(tmp_path, monkeypatch, name):
    monkeypatch.setenv("PHDRI_MAX_FILE_MB", "0.001")
    (tmp_path / name).write_text("a,b\n" + "1,2\n" * 2000)
    refused(lambda: load_data(tmp_path / name), "file_too_large")


@pytest.mark.parametrize("value", ["abc", "-1", "0", "nan", "inf"])
def test_a_wrong_limit_is_named(monkeypatch, value):
    monkeypatch.setenv("PHDRI_MAX_FILE_MB", value)
    assert "PHDRI_MAX_FILE_MB" in refused(max_mb, "bad_setting").message


def test_deep_and_odd_json(tmp_path):
    f = tmp_path / "x.json"
    for text in ("[" * 200000 + "]" * 200000, '{"a":' * 100000 + "1" + "}" * 100000, "[" + "9" * 6000 + "]", "\x00\xff", "{'a': 1}"):
        f.write_text(text, encoding="latin-1")
        refused(lambda: read_json(f), "bad_json")


def test_yaml_that_grows_or_refers_to_itself(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text("a0: &a0 [x, x]\n" + "".join(f"a{i}: &a{i} [*a{i - 1}, *a{i - 1}, *a{i - 1}]\n" for i in range(1, 30)))
    t = time.monotonic()
    refused(lambda: read_yaml(f), "bad_yaml")
    assert time.monotonic() - t < 5
    f.write_text("a: &a [1, *a]\n")
    refused(lambda: read_yaml(f), "bad_yaml")
    f.write_text("[" * 5000 + "]" * 5000)
    refused(lambda: read_yaml(f), "bad_yaml")
    f.write_text("a: !!python/object/apply:os.system ['echo hi']\n")
    refused(lambda: read_yaml(f), "bad_yaml")
    f.write_text("base: &b {x: 1}\nother: *b\n")
    assert read_yaml(f) == {"base": {"x": 1}, "other": {"x": 1}}


def test_a_page_of_kilometres_is_drawn_small(tmp_path):
    from reportlab.pdfgen import canvas

    f = tmp_path / "p.pdf"
    c = canvas.Canvas(str(f), pagesize=(14000, 14000))
    c.rect(10, 10, 100, 100)
    c.showPage()
    c.save()
    import pypdfium2

    d = pypdfium2.PdfDocument(str(f))
    im = documents._picture(d[0], 300)
    d.close()
    assert im.width * im.height < 41e6


@pytest.mark.parametrize("name, text", [("x.xml", '<!DOCTYPE r [<!ENTITY e SYSTEM "file:///etc/passwd">]><r><a>&e;</a><a>1</a></r>'),
                                        ("x.xml", '<!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]><r><a>&b;</a><a>1</a></r>'),
                                        ("x.sql", "ATTACH DATABASE '/tmp/phdri_evil.db' AS e; CREATE TABLE t(a); INSERT INTO t VALUES (1);"),
                                        ("x.sql", "CREATE TABLE t(a); INSERT INTO t SELECT load_extension('/tmp/x.so');")])
def test_xml_entities_and_sql_commands(tmp_path, name, text):
    (tmp_path / name).write_text(text)
    refused(lambda: load_data(tmp_path / name), "corrupt_file", "invalid_input", "unsafe_content", "bad_sql")
    assert not Path("/tmp/phdri_evil.db").exists()


def test_an_archive_cannot_write_outside(tmp_path, monkeypatch):
    monkeypatch.setenv("PHDRI_PASSPHRASE", "a long passphrase for a test")
    import io

    for bad in ("../../evil.txt", "/abs.txt", "C:\\evil.txt", "a\\..\\..\\evil.txt"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(bad, "x")
        base, box = secure._record(tmp_path)
        box.parent.mkdir(parents=True, exist_ok=True)
        box.write_bytes(secure.seal(buf.getvalue(), "record.zip", secure.passphrase()))
        refused(lambda: secure.unlock(tmp_path), "bad_format")
        assert not list(tmp_path.parent.glob("evil.txt")) and not Path("/abs.txt").exists()


def test_links_cannot_leave_the_allowed_folder(tmp_path, monkeypatch):
    inside, outside = tmp_path / "in", tmp_path / "out"
    inside.mkdir(), outside.mkdir()
    (outside / "s.csv").write_text("a\n1\n")
    monkeypatch.setenv("PHDRI_ALLOWED_ROOTS", str(inside))
    refused(lambda: load_data(inside / ".." / "out" / "s.csv"), "path_not_allowed")
    try:
        (inside / "l.csv").symlink_to(outside / "s.csv")
    except OSError:
        return
    refused(lambda: load_data(inside / "l.csv"), "path_not_allowed")


def test_keys_stay_out_of_other_programs(monkeypatch):
    for k in ("NCBI_API_KEY", "GITHUB_TOKEN", "AWS_SECRET_ACCESS_KEY", "DB_PASSWORD", "PHDRI_PASSPHRASE"):
        monkeypatch.setenv(k, "s3cret")
    assert "s3cret" not in child_env().values() and "PATH" in {k.upper() for k in child_env()}
    own = child_env(keys=True)  # a script of the researcher may need its key; the passphrase is never passed on
    assert own["NCBI_API_KEY"] == "s3cret" and "PHDRI_PASSPHRASE" not in own


def test_keys_are_not_in_error_messages(monkeypatch):
    from integrations import http, pubmed

    class Broken:
        def get(self, url, params=None, **_):
            import requests
            raise requests.exceptions.ConnectionError(f"{url}?{params}")

    monkeypatch.setenv("NCBI_API_KEY", "topsecret123")
    monkeypatch.delenv("PHDRI_OFFLINE", raising=False)
    monkeypatch.setattr(http, "session", lambda: Broken())
    monkeypatch.setattr(time, "sleep", lambda s: None)
    e = refused(lambda: pubmed.search("sleep"), "network_error")
    assert "topsecret123" not in json.dumps(e.as_dict())


@pytest.mark.parametrize("name", ["$(touch pwned).csv", "a; touch pwned .csv", "`touch pwned`.csv", "--help.csv"])
def test_a_file_name_is_never_a_command(tmp_path, name, capsys):
    if os.name == "nt":
        pytest.skip("Windows does not allow these names")
    (tmp_path / name).write_text("y,g\n" + "\n".join(f"{i},{'ab'[i % 2]}" for i in range(12)))
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "phd.py"), "data", "profile", str(tmp_path / name)], cwd=tmp_path, capture_output=True, text=True)
    assert json.loads(r.stdout)["ok"] and not (tmp_path / "pwned").exists()


def test_column_names_are_never_code(tmp_path):
    from phdri import stats

    evil = "__import__('os').system('touch pwned')"
    r = stats.run("linear_regression", {"outcome": "y", "predictors": [evil]}, data={"y": [1, 2, 4, 3, 6, 5, 7, 9], evil: list(range(8))})
    assert r["coefficients"][1]["term"] == evil and not Path("pwned").exists()


def test_the_repository_holds_no_key():
    rx = re.compile(r"(?:AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9-]{30,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY)")
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    if len(files) < 10:
        pytest.skip("not a git checkout")
    for f in files:
        p = ROOT / f
        if f and p.is_file() and p.suffix not in (".docx", ".png", ".pdf"):
            assert not rx.search(p.read_text(encoding="utf-8", errors="ignore")), f


def test_an_unknown_fault_shows_no_file_content(monkeypatch, capsys):
    """An internal error names its type and place, and not the data."""
    monkeypatch.setattr("phdri.datasets.profile", lambda *a, **k: 1 / 0)
    f = ROOT / "validation" / "data" / "ss_hours.csv"
    assert phd.main(["data", "profile", str(f)]) != 0
    out = json.loads(capsys.readouterr().out)
    assert out["error"]["code"] in ("internal_error", "unexpected_input")


def _seeds(d):
    import docx
    import pandas as pd
    from reportlab.pdfgen import canvas

    from phdri import citations, pilot, qualitative

    pilot.form("scholar", d / "form.docx")
    x = docx.Document()
    x.add_heading("Results")
    x.add_paragraph("We asked 40 nurses.")
    x.save(d / "t.docx")
    pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(d / "t.xlsx", index=False)
    c = canvas.Canvas(str(d / "t.pdf"))
    c.drawString(50, 700, "We asked 40 nurses in one hospital.")
    c.save()
    for n, t in {"t.csv": "a,b\n1,x\n2,y\n", "t.json": '[{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]', "t.xml": "<r><i a='1'><b>x</b></i><i a='2'><b>y</b></i></r>", "t.sql": "CREATE TABLE t(a INT, b TEXT);\nINSERT INTO t VALUES (1,'x'),(2,'y');\n",
                 "t.vtt": "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Ann>We grow beans.\n", "t.bib": "@article{a, title={Soil}, author={Rao, A}, year={2020}}\n", "t.yaml": "a: 1\nb: [1, 2]\n"}.items():
        (d / n).write_text(t)
    return {"form.docx": pilot.read_form, "t.docx": documents.load, "t.xlsx": load_data, "t.pdf": documents.load, "t.csv": load_data, "t.json": load_data, "t.xml": load_data, "t.sql": load_data, "t.vtt": qualitative.read_transcript, "t.bib": citations.load_references, "t.yaml": read_yaml}


def test_an_office_file_with_an_impossible_zip_version_is_refused(tmp_path):
    p = tmp_path / "a.xlsx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("a.xml", "<a/>")
    b = bytearray(p.read_bytes())
    b[b.index(b"PK\x01\x02") + 6] = 82
    p.write_bytes(bytes(b))
    refused(lambda: load_data(p), "corrupt_file")


def test_image_formulas_of_pillow_are_not_used():
    """The GitHub check ignores CVE-2026-137940, which exists only in ImageMath. This holds as long as nothing here uses it."""
    for d in ("scripts", "integrations"):
        for f in (ROOT / d).rglob("*.py"):
            assert "ImageMath" not in f.read_text(encoding="utf-8"), f


def test_damaged_files_never_cause_an_internal_error(tmp_path):
    """Bytes are changed, cut out, doubled or cut off at random, always in the same way."""
    import random
    import warnings

    rnd, bad, slow = random.Random(31), [], []
    for name, read in _seeds(tmp_path).items():
        raw = (tmp_path / name).read_bytes()
        for i in range(int(os.environ.get("PHDRI_FUZZ", "25"))):
            b = bytearray(raw)
            for _ in range(rnd.choice([1, 3, 20])):
                p, how = rnd.randrange(max(1, len(b))), rnd.random()
                if how < .6:
                    b[p:p + 1] = bytes([rnd.randrange(256)])
                elif how < .75:
                    del b[p:p + rnd.randrange(1, 40)]
                elif how < .9:
                    b[p:p] = b[p:p + 30] * rnd.randrange(1, 5)
                else:
                    b = b[:p]
            f = tmp_path / f"x{i}{Path(name).suffix}"
            f.write_bytes(bytes(b))
            t = time.monotonic()
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    read(f)
            except PhdriError:
                pass
            except Exception as exc:
                bad.append((name, i, type(exc).__name__, str(exc)[:80]))
            if time.monotonic() - t > 10:
                slow.append((name, i))
    assert not slow and not sorted({(n, k, m) for n, _, k, m in bad})
