import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from phdri import lab
from phdri.common import PhdriError

T = "2026-03-01"


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def L(tmp_path):
    d = tmp_path / "lab"
    lab.init(d, "Test lab", "AB")
    sop = tmp_path / "sop.md"
    sop.write_text("Step 1")
    add = lambda kind, **data: lab.record(d, "AB", kind, data, T)
    add.dir, add.sop, add.tmp = d, sop, tmp_path
    return add


def ready(L, **q):
    L("protocol", title="Assay", files=[str(L.sop)])
    L("equipment", name="Balance", calibration_interval_days=365, **q)
    L("sample", name="Leaf 1", location="Freezer 2")
    L("experiment", title="Run", protocol="P1", samples=["S1"], equipment=["Q1"])


def test_chain_detects_edit_reorder_and_removal(L):
    for i in range(3):
        L("entry", title=f"Day {i}", text="Weighed 2.0 g")
    f = L.dir / ".phd-research/lab.jsonl"
    whole = f.read_bytes()
    v = lab.verify(L.dir)
    assert v["intact"] and v["lines"] == 4
    f.write_bytes(whole.replace(b"2.0 g", b"2.5 g", 1))
    r = lab.verify(L.dir)
    assert not r["intact"] and "changed after" in r["problems"][0]["problem"] and r["problems"][0]["line"] == 2
    assert code(L, "entry", title="x", text="y") == "record_altered"
    a = whole.split(b"\n")
    f.write_bytes(b"\n".join([a[0], a[2], a[1], *a[3:]]))
    assert not lab.verify(L.dir)["intact"]
    f.write_bytes(b"\n".join([a[0], *a[2:]]))
    assert not lab.verify(L.dir)["intact"]
    f.write_bytes(b"\n".join(a[:3]) + b"\n")  # cut from the end: only an earlier head shows it
    assert lab.verify(L.dir)["intact"] and not lab.verify(L.dir, v["head"])["intact"]
    f.write_bytes(whole)
    assert lab.verify(L.dir, v["head"])["intact"]


def test_correction_keeps_the_original(L):
    L("entry", title="Day 1", text="2.0 g")
    L("correction", corrects="N1", text="2.1 g", reason="Misread display")
    s = lab.show(L.dir, "entries")["entries"]
    assert s[0]["text"] == "2.0 g" and s[0]["corrected_by"] == ["N2"]
    assert code(L, "correction", corrects="N9", text="a", reason="b") == "not_found"
    assert code(L, "correction", corrects="N1", text="a") == "invalid_input"


def test_start_needs_recorded_approval(L):
    ready(L)
    L("calibration", equipment="Q1", date="2026-01-01", result="pass", reference="CERT-1")
    assert code(L, "experiment_event", experiment="E1", status="started") == "approval_required"
    assert code(L, "approval", protocol="P1", version=1, approver="Board", date="2026-02-01") == "invalid_input"  # no reference
    w = L("approval", protocol="P1", version=1, approver="Board", date="2026-02-01", reference="REF 7")["warnings"]
    assert "not attached" in w[0]
    assert L("experiment_event", experiment="E1", status="started")["warnings"] == []
    assert code(L, "experiment_event", experiment="E1", status="started") == "invalid_state"


def test_new_version_needs_its_own_approval(L):
    ready(L)
    L("approval", protocol="P1", version=1, approver="Board", date="2026-02-01", reference="R", expires="2026-02-20")
    assert code(L, "experiment_event", experiment="E1", status="started") == "approval_required"  # expired
    assert code(L, "protocol", title="Assay", protocol="P1", files=[str(L.sop)], change="none") == "invalid_input"
    L.sop.write_text("Step 1, 2")
    assert L("protocol", title="Assay", protocol="P1", files=[str(L.sop)], change="Added step 2")["data"]["version"] == 2
    r = lab.status(L.dir, T)
    assert r["protocols"][0]["approval"] == "none_recorded" and r["changed_files"][0]["entry"] == "P1"


def test_calibration_blocks_and_override_is_kept(L):
    ready(L)
    L("approval", protocol="P1", version=1, approver="Board", date="2026-02-01", reference="R")
    assert code(L, "experiment_event", experiment="E1", status="started") == "out_of_calibration"
    L("calibration", equipment="Q1", date="2025-01-10", result="pass", reference="C1")
    assert lab.status(L.dir, T)["calibration"][0]["state"] == "overdue"
    r = L("experiment_event", experiment="E1", status="started", override_reason="Reference weight checked by hand")
    assert "out of calibration" in r["warnings"][0]
    L("calibration", equipment="Q1", date="2026-02-28", result="fail", reference="C2")
    assert lab.status(L.dir, T)["calibration"][0]["state"] == "failed"
    L("calibration", equipment="Q1", date="2026-02-28", result="pass", reference="C3")  # adjusted the same day
    assert lab.status(L.dir, T)["calibration"][0]["state"] == "in_date" and lab.status(L.dir, "2027-02-10")["calibration"][0]["state"] == "due_soon"


def test_bookings(L):
    ready(L)
    b = lambda s, e: L("booking", equipment="Q1", start=s, end=e)
    b("2026-03-02T09:00", "2026-03-02T11:00")
    assert code(b, "2026-03-02T10:00", "2026-03-02T12:00") == "booking_conflict"
    b("2026-03-02T11:00", "2026-03-02T12:00")  # back to back is fine
    L("cancel_booking", booking="B1")
    b("2026-03-02T09:30", "2026-03-02T10:00")
    assert code(b, "2026-03-02T10:00", "2026-03-02T09:00") == "invalid_input"
    assert [x["id"] for x in lab.status(L.dir, T)["coming_bookings"]] == ["B3", "B2"]


def test_sample_custody(L):
    L("sample", name="Leaf", location="Freezer 2")
    L("sample", name="Extract", location="Bench", parent="S1")
    L("sample_event", sample="S1", action="transferred", holder="CD", location="Room 4")
    L("sample_event", sample="S1", action="disposed", note="Waste stream B")
    x = lab.show(L.dir, key="S1")
    assert [c["action"] for c in x["custody"]] == ["registered", "transferred", "disposed"] and x["holder"] == "CD"
    assert code(L, "sample_event", sample="S1", action="used") == "invalid_state"
    assert code(L, "sample", name="z", location="q", parent="S9") == "not_found"


def test_deviation_and_report(L):
    ready(L)
    data = L.tmp / "raw.csv"
    data.write_text("a\n1\n")
    L("entry", title="Weighing", text="Weighed", experiment="E1", files=[str(data)])
    L("correction", corrects="N1", text="Weighed twice", reason="Omitted")
    L("deviation", experiment="E1", what="Freezer at -15 C for 2 h")
    assert code(L, "deviation_update", deviation="D1", close=True) == "invalid_input"
    L("deviation_update", deviation="D1", impact="S1 may be degraded", corrective_action="Repeat with S2", close=True)
    out = L.tmp / "e1.md"
    lab.report(L.dir, "E1", out, T)
    t = out.read_text(encoding="utf-8")
    for want in ("raw.csv", "corrects N1", "S1 may be degraded", "No approval is recorded", "never calibrated", "not a validated electronic record"):
        assert want in t
    assert code(lab.report, L.dir, "E1", out) == "would_overwrite"
    lab.report(L.dir, "E1", L.tmp / "e1.docx", T)
    import docx

    d = docx.Document(str(L.tmp / "e1.docx"))
    assert "S1 may be degraded" in "\n".join([p.text for p in d.paragraphs] + [c.text for tb in d.tables for r in tb.rows for c in r.cells])


def test_parallel_writers_keep_the_chain(L):
    with ThreadPoolExecutor(8) as p:
        list(p.map(lambda i: L("entry", title=str(i), text="x"), range(24)))
    v = lab.verify(L.dir)
    assert v["intact"] and v["lines"] == 25


def test_input_errors(L):
    assert code(lab.record, L.dir, " ", "entry", {"title": "a", "text": "b"}) == "invalid_input"
    assert code(L, "entry", title="a", text="b", files=["none.csv"]) == "file_not_found"
    assert code(L, "magic") == "invalid_input"
    assert code(lab.show, L.tmp / "other") == "no_lab_record"


def test_lines_match_the_schema(L):
    from phdri.common import validate

    ready(L)
    for line in (L.dir / ".phd-research/lab.jsonl").read_text(encoding="utf-8").splitlines():
        validate(json.loads(line), "lab")
