import json

import pytest

from phdri import qualitative as Q
from phdri.common import PhdriError

INT = """Interviewer: How has the first year been?

Ana: Honestly, I felt alone most of the time. My supervisor
was “too busy” to meet me.
Ben: For me it was fine. We met every week.
Interviewer: And now?
Ana: Now I ask for help earlier.
"""


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def pro(tmp_path):
    d = tmp_path / "q"
    Q.init(d, "First year", "thematic analysis")
    (tmp_path / "a.txt").write_text(INT, encoding="utf-8")
    Q.import_transcripts(d, [tmp_path / "a.txt"], "Mia Roy")
    Q.codebook_set(d, {"name": "isolation", "definition": "feeling alone in the work"}, "Mia Roy")
    Q.codebook_set(d, {"name": "access", "definition": "getting time with a supervisor"}, "Mia Roy")
    return d


def test_segments_and_speakers(pro):
    s = Q.show(pro, "D1")["segments"]
    assert [x["speaker"] for x in s] == ["Interviewer", "Ana", "Ben", "Interviewer", "Ana"]
    assert s[1]["text"].endswith("My supervisor was “too busy” to meet me.")
    assert Q.status(pro)["documents"][0]["kind"] == "interview"


def test_captions(tmp_path):
    f = tmp_path / "a.vtt"
    f.write_text("WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\n<v Ana>I felt\n\n2\n00:00:03.000 --> 00:00:05.000\n<v Ana>alone.\n\n00:00:06.000 --> 00:00:07.000\n<v Ben>Not me.\n", encoding="utf-8")
    s, _ = Q.read_transcript(f)
    assert [(x["speaker"], x["text"], x["end"]) for x in s] == [("Ana", "I felt alone.", "00:00:05.000"), ("Ben", "Not me.", "00:00:07.000")]
    f = tmp_path / "a.srt"
    f.write_text("1\n00:00:01,000 --> 00:00:03,000\nIt was\n\n2\n00:00:03,000 --> 00:00:05,000\nhard.\n", encoding="utf-8")
    assert Q.read_transcript(f)[0][0]["text"] == "It was hard."


def test_colon_phrase_is_not_a_speaker(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("P1: I was tired.\nand then she said: go home.\nP2 [00:12]: Me too.\nP1: Yes.\n", encoding="utf-8")
    s, _ = Q.read_transcript(f)
    assert [x["speaker"] for x in s] == ["P1", "P2", "P1"] and "she said: go home." in s[0]["text"] and s[1]["start"] == "00:12"


def test_docx_paragraphs(tmp_path):
    import docx

    d = docx.Document()
    for t in ("Ana: One.", "Ben: Two.", "Ana: Three."):
        d.add_paragraph(t)
    d.save(tmp_path / "a.docx")
    assert [x["speaker"] for x in Q.read_transcript(tmp_path / "a.docx")[0]] == ["Ana", "Ben", "Ana"]


def test_quote_must_be_verbatim(pro):
    c = Q.code(pro, "isolation", "D1", 2, "I felt alone most of the time", "Mia Roy")["coding"]
    text = Q.show(pro, "D1")["segments"][1]["text"]
    assert text[c["start"]:c["end"]] == c["quote"]
    c = Q.code(pro, "access", "D1", 2, 'was "too busy" to  meet me', "Mia Roy")["coding"]
    assert c["quote"] == "was “too busy” to meet me"  # the source form is kept
    for q in ("I felt lonely most of the time", "I felt alone ... meet me"):
        assert code(Q.code, pro, "isolation", "D1", 2, q, "Mia Roy") == "quote_not_found"
    with pytest.raises(PhdriError, match="They are in D1 segment 3"):
        Q.code(pro, "access", "D1", 2, "We met every week", "Mia Roy")
    assert code(Q.code, pro, "nope", "D1", 2, "I felt alone", "Mia Roy") == "unknown_code"
    assert "interviewer" in Q.code(pro, "access", "D1", 4, "And now", "Mia Roy")["warnings"][0]


def test_ai_suggestions_wait_for_a_person(pro):
    assert code(Q.code, pro, "isolation", "D1", 2, "I felt alone", "Claude") == "human_required"
    c = Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy", origin="ai_suggested", model="Claude")["coding"]
    assert c["status"] == "suggested" and c["coder"].startswith("AI suggestion")
    assert not Q.content(pro)["codes"]
    t = {"name": "Alone", "claim": "Students feel alone.", "support": [c["id"]]}
    assert code(Q.theme, pro, t, "Mia Roy") == "not_accepted"
    Q.review(pro, c["id"], "accept", "Mia Roy")
    r = Q.theme(pro, t, "Mia Roy")
    assert any("AI" in w for w in r["warnings"]) and r["support"][0]["accepted_by"] == "Mia Roy"
    assert code(Q.agreement, pro, "Mia Roy", c["coder"]) == "unknown_coder"
    assert code(Q.review, pro, c["id"], "reject", "Mia Roy") == "in_use"


def test_codebook_versions_and_merge(pro):
    c = Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")["coding"]
    assert code(Q.codebook_set, pro, {"name": "isolation", "definition": "x"}, "Mia Roy") == "reason_required"
    r = Q.codebook_set(pro, {"name": "isolation", "definition": "alone at work"}, "Mia Roy", "too broad")
    assert r["recheck_codings"] == [c["id"]] and Q.codebook(pro)["history"]["isolation"][0]["definition"] == "feeling alone in the work"
    assert code(Q.codebook_set, pro, {"name": "x", "definition": "d", "example": "words nobody said"}, "Mia Roy") == "quote_not_found"
    Q.codebook_set(pro, {"name": "child", "definition": "d", "parent": "isolation"}, "Mia Roy")
    assert code(Q.codebook_set, pro, {"name": "isolation", "parent": "child"}, "Mia Roy", "r") == "invalid_input"
    assert Q.merge_codes(pro, "isolation", "access", "Mia Roy", "overlap")["codings_moved"] == [c["id"]]
    assert Q.codebook(pro)["codes"][2]["parent"] == "access"


def test_axial_selective_and_trace(tmp_path, pro):
    a = Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")["coding"]["id"]
    b = Q.code(pro, "access", "D1", 2, "to meet me", "Mia Roy")["coding"]["id"]
    n = Q.code(pro, "access", "D1", 3, "We met every week", "Mia Roy")["coding"]["id"]
    r = Q.relate(pro, "access", "causal_condition", "isolation", "Mia Roy", "Ana links the two")
    assert r["segments_with_both"] == ["D1:2"]
    assert Q.core(pro, "isolation", "Mia Roy", "story")["linked"] == ["access"]
    t = Q.theme(pro, {"name": "Alone", "claim": "Access shapes isolation.", "support": [a, b]}, "Mia Roy")
    assert t["speakers"] == 1 and any("one speaker" in w for w in t["warnings"]) and any("contrary" in w for w in t["warnings"])
    t = Q.theme(pro, {"id": "T1", "name": "Alone", "claim": "Access shapes isolation.", "support": [a, b], "contrary": [n]}, "Mia Roy")
    assert not any("contrary" in w for w in t["warnings"])
    Q.trace(pro, tmp_path / "t.md")
    md = (tmp_path / "t.md").read_text(encoding="utf-8")
    assert "I felt alone" in md and "a.txt, segment 2" in md and "We met every week" in md


def test_content_counts(pro):
    r = Q.content(pro, {"meet": ["meet", "met"], "help": ["help*"]}, "speaker", ["Interviewer"])
    assert r["dictionary_totals"] == {"meet": 2, "help": 1} and "a.txt: Interviewer" not in r["words"]
    assert r["words"]["a.txt: Ben"] == 9
    Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")
    Q.code(pro, "access", "D1", 2, "to meet me", "Mia Roy")
    assert Q.content(pro)["code_pairs_in_one_segment"] == [{"codes": ["access", "isolation"], "segments": 1}]


def test_narrative(pro):
    Q.narrative(pro, "resolution", "D1", 5, "Now I ask for help earlier", "Mia Roy")
    Q.narrative(pro, "evaluation", "D1", 2, "I felt alone", "Mia Roy")
    n = Q.narrative_map(pro)["narratives"][0]
    assert [x["code"] for x in n["sequence"]] == ["evaluation", "resolution"] and "coda" in n["not_marked"]


@pytest.mark.parametrize("ratings, alpha", [
    # Krippendorff (2011), Computing Krippendorff's Alpha-Reliability, examples A, B and C
    ([[0, 1, 0, 0, 0, 0, 0, 0, 1, 0], [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]], .095),
    ([list("aabbdcccedda"), list("babbbcccedd") + ["d"]], .692),
    ([[1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3], [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None]], .743)])
def test_alpha_published(ratings, alpha):
    assert Q.krippendorff_nominal(ratings)["alpha"] == pytest.approx(alpha, abs=6e-4)


def test_agreement_between_people(pro):
    Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")
    Q.code(pro, "isolation", "D1", 2, "alone most of the time", "Tom Low")
    Q.code(pro, "access", "D1", 3, "We met every week", "Mia Roy")
    r = {c["code"]: c for c in Q.agreement(pro, "Mia Roy", "tom low")["codes"]}
    assert r["isolation"]["kappa"] == 1 and r["access"]["kappa"] == 0 and r["access"]["disagreements"] == ["D1:3"]


def test_saturation(pro, tmp_path):
    (tmp_path / "b.txt").write_text("Cy: I was alone.\nCy: Yes.\n", encoding="utf-8")
    Q.import_transcripts(pro, [tmp_path / "b.txt"], "Mia Roy")
    Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")
    Q.code(pro, "isolation", "D2", 1, "alone", "Mia Roy")
    r = Q.saturation(pro)
    assert [x["new_codes"] for x in r["rows"]] == [["isolation"], []] and "does not prove" in r["note"]


def test_verify_quotes(pro, tmp_path):
    f = tmp_path / "ch.md"
    f.write_text('Ana said "I felt alone most of the time" and "I [really] felt alone … was too sad to meet me".\n\n> For me it was fine. We met every week. (Ben)\n\nShe added “I cried in the office every day”.', encoding="utf-8")
    r = Q.verify_quotes(pro, f)
    assert len(r["found"]) == 2 and len(r["not_found"]) == 2 and not r["passed"]


def test_pseudonymise(tmp_path):
    f, o = tmp_path / "a.txt", tmp_path / "b.txt"
    f.write_text("Maria: I met Dr Brown and maria lopez in Leeds. Call +44 7700 900123.", encoding="utf-8")
    r = Q.pseudonymise(f, {"Maria Lopez": "P3", "Maria": "P3"}, o)
    assert o.read_text(encoding="utf-8").startswith("P3: I met Dr Brown and P3 in Leeds")
    kinds = {x["kind"] for x in r["check_by_hand"]}
    assert {"titled name", "telephone or id number", "possible name or place"} <= kinds and "maria" not in json.dumps(r).lower()
    assert code(Q.pseudonymise, f, {"Maria": "P3"}, o) == "would_overwrite"


def test_exports(pro, tmp_path):
    Q.code(pro, "isolation", "D1", 2, "I felt alone", "Mia Roy")
    assert Q.export_quotes(pro, tmp_path / "q.csv")["quotations"] == 1
    assert Q.codebook(pro, tmp_path / "c.xlsx")["codes"] == 2
    assert code(Q.export_quotes, pro, tmp_path / "z.csv", "access") == "no_data"
