"""Skills 21 to 24: ethics, data management, questionnaires and the rehearsal review."""
import json

import pandas as pd
import pytest

from phdri import datasets, defence, ethics, peer, rdm, survey, writer
from phdri.common import PhdriError

PLAN = {"title": "Heat and sleep", "institution": "Example University", "purpose": "We want to learn how heat affects sleep.", "procedures": ["Answer questions for 20 minutes"], "duration": "20 minutes",
        "people": {"involved": True, "description": "Adults", "recruitment": "Notice board", "children": False, "may_lack_capacity": False, "dependent_on_researcher": False, "vulnerable_situation": False, "deception": False, "physical_intervention": False, "distressing_topics": False,
                   "observed_without_knowing": False, "online_communities": False}, "withdrawal": "Until 1 June.",
        "data": {"personal": False, "recordings": False, "existing_dataset": False, "leaves_country": False, "shared_openly": False, "external_ai_or_cloud": False}, "animals": {"involved": False}, "human_tissue": False,
        "biological_or_chemical_hazard": False, "possible_misuse": False, "fieldwork_risk": False, "protected_sites_or_communities": False, "interests_asked": True, "documents": ["protocol", "information_sheet", "consent_form", "recruitment_material", "instruments", "data_plan"]}


def code(e):
    return e.value.code


# ---- ethics

def test_complete_plan_is_ready_but_never_approved():
    r = ethics.check(PLAN)
    assert r["ready_to_submit"] and r["needs_review"] is True and not r["unanswered"]
    assert "never shows an approval" in r["approval"] and "decides" in r["note"]


def test_a_risk_needs_a_mitigation_that_names_it():
    p = json.loads(json.dumps(PLAN))
    p["people"]["distressing_topics"] = True
    p["documents"].append("distress_protocol")
    assert ethics.check(p)["findings_without_a_mitigation"] == ["distress"]
    p["risks"] = [{"risk": "Upset", "likelihood": "low", "severity": "medium", "mitigation": "Stop and refer", "covers": ["distress"]}]
    r = ethics.check(p)
    assert r["ready_to_submit"] and r["risks"][0]["rating"] == 2


def test_every_rule_is_reachable_and_names_real_documents():
    ids = [r[0] for r in ethics.RULES]
    assert len(set(ids)) == len(ids) and all(d in ethics.DOCUMENTS for r in ethics.RULES for d in r[4])
    for id, path, *_ in ethics.RULES:
        p = {"title": "abc"}
        top, _, key = path.partition(".")
        p[top] = {"involved": True, key: True} if top in ("people", "animals") else {key: True} if key else True
        assert id in [f["id"] for f in ethics.check(p)["findings"]], id


@pytest.mark.parametrize("kind", ethics.KINDS)
@pytest.mark.parametrize("ext", ["md", "docx"])
def test_drafts_mark_gaps_and_claim_no_approval(tmp_path, kind, ext):
    r = ethics.draft({"title": "Heat and sleep", "people": {"involved": True}}, kind, tmp_path / f"a.{ext}")
    from phdri.documents import full_text, load

    text = full_text(load(r["file"]))
    assert r["to_complete"] and "Not reviewed or approved" in text and "[TO COMPLETE" in text
    if kind in ("consent_form", "assent"):
        assert "Signature: ____" in text and "[x]" not in text and "☑" not in text
    with pytest.raises(PhdriError) as e:
        ethics.draft(PLAN, kind, r["file"])
    assert code(e) == "would_overwrite"


def test_draft_consent_passes_its_own_check_when_complete(tmp_path):
    p = {**PLAN, "researchers": [{"name": "R. Example", "contact": "r@example.org"}], "risks": [{"risk": "Boredom", "mitigation": "Breaks"}], "benefits": "No direct benefits.", "committee": {"contact": "ethics office, 555"},
         "data": {**PLAN["data"], "storage": "Stored on a server.", "access": "Only the team can see it, confidential.", "retention": "Kept for 5 years.", "identifiers_removed": "Codes."}, "people": {**PLAN["people"], "payment": "None"}}
    f = ethics.draft(p, "consent_form", tmp_path / "c.md")
    r = ethics.consent_check(f["file"])
    assert {n["id"] for n in r["not_found"]} <= {"future_use"} and [x["kind"] for x in r["problems"]] == ["gaps"]
    assert r["reading"]["flesch_kincaid_grade"] < 9


def test_approval_record_follows_time_and_changes(tmp_path):
    (tmp_path / "letter.txt").write_text("Committee REC approves study REC-2026/114 until December.")
    (tmp_path / "protocol.txt").write_text("version 1")
    d = {"committee": "REC", "reference": "REC-2026/114", "decision": "approved", "date": "2026-01-05", "expires": "2026-12-31", "letter": "letter.txt", "protocol": "protocol.txt"}
    r = ethics.record(tmp_path, d, "Ana")
    assert r["reference_seen_in_letter"] is True and r["letter"]["file"] == "letter.txt"
    s = ethics.status(tmp_path, "2026-06-01")
    assert s["may_collect_data"] and s["days_left"] == 213
    assert ethics.status(tmp_path, "2026-12-01")["problems"] == ["The approval expires in 30 days. Ask for renewal now."]
    assert not ethics.status(tmp_path, "2027-01-01")["may_collect_data"]
    (tmp_path / "protocol.txt").write_text("version 2")
    s = ethics.status(tmp_path, "2026-06-01")
    assert not s["may_collect_data"] and "amendment" in s["problems"][0]
    ethics.record(tmp_path, {**d, "decision": "rejected"}, "Ana")
    assert "covers only the earlier protocol" in ethics.status(tmp_path, "2026-06-01")["problems"][0]
    ethics.record(tmp_path, {**d, "decision": "amendment_approved"}, "Ana")
    assert ethics.status(tmp_path, "2026-06-01")["may_collect_data"]
    ethics.record(tmp_path, {**d, "decision": "suspended"}, "Ana")
    assert ethics.status(tmp_path, "2026-06-01")["state"] == "no_approval_on_record"


@pytest.mark.parametrize("change, want", [({"letter": ""}, "evidence_required"), ({"letter": "none.pdf"}, "file_not_found"), ({"date": "2999-01-01"}, "invalid_input"), ({"expires": "2020-01-01"}, "invalid_input"), ({"decision": "fine"}, "invalid_input"), ({"decision": "amendment_approved"}, "no_approval")])
def test_approval_needs_evidence(tmp_path, change, want):
    (tmp_path / "l.txt").write_text("letter")
    with pytest.raises(PhdriError) as e:
        ethics.record(tmp_path, {"committee": "REC", "reference": "1", "decision": "approved", "date": "2026-01-05", "letter": "l.txt", "protocol": "l.txt", **change}, "Ana")
    assert code(e) == want
    assert ethics.status(tmp_path)["may_collect_data"] is False


# ---- data management

@pytest.fixture
def people(tmp_path):
    df = pd.DataFrame({"id": range(1, 41), "age": [20 + i % 20 for i in range(40)], "sex": ["f", "m"] * 20, "email": [f"p{i}@example.org" for i in range(40)], "dx": ["a", "b", "c", "a"] * 10})
    f = tmp_path / "people.csv"
    df.to_csv(f, index=False)
    return f


def test_all_formats_hold_the_same_table(tmp_path, people):
    import sqlite3

    pytest.importorskip("pyarrow")
    df = pd.read_csv(people)
    df.to_json(tmp_path / "a.json", orient="records")
    df.to_json(tmp_path / "a.jsonl", orient="records", lines=True)
    df.to_parquet(tmp_path / "a.parquet")
    (tmp_path / "a.xml").write_text("<all>" + "".join("<p>" + "".join(f"<{c}>{v}</{c}>" for c, v in r.items()) + "</p>" for r in df.to_dict("records")) + "</all>")
    con = sqlite3.connect(tmp_path / "a.db")
    df.to_sql("people", con, index=False)
    con.execute("CREATE TABLE other (x)")
    con.commit()
    (tmp_path / "a.sql").write_text("\n".join(con.iterdump()).replace("CREATE TABLE other (x);", ""))
    con.close()
    for f in ("a.json", "a.jsonl", "a.parquet", "a.xml", "a.sql"):
        got = datasets.load_data(tmp_path / f)
        assert got.astype(str).values.tolist() == df.astype(str).values.tolist() and list(got.columns) == list(df.columns), f
    with pytest.raises(PhdriError) as e:
        datasets.load_data(tmp_path / "a.db")
    assert code(e) == "choose_table"
    assert len(datasets.load_data(tmp_path / "a.db", "people")) == 40


def test_sql_dump_writes_nothing_outside_memory(tmp_path):
    (tmp_path / "a.sql").write_text(f"CREATE TABLE t(a); INSERT INTO t VALUES(1); ATTACH DATABASE '{(tmp_path / 'evil.db').as_posix()}' AS e; CREATE TABLE e.x(a);")
    with pytest.raises(PhdriError):
        datasets.load_data(tmp_path / "a.sql")
    assert not (tmp_path / "evil.db").exists()


def test_xml_entities_are_refused(tmp_path):
    (tmp_path / "a.xml").write_text('<!DOCTYPE r [<!ENTITY a SYSTEM "file:///etc/passwd">]><r><p><x>&a;</x></p><p><x>1</x></p></r>')
    with pytest.raises(PhdriError) as e:
        datasets.load_data(tmp_path / "a.xml")
    assert code(e) == "corrupt_file"


def test_deidentify_links_waves_with_one_key_and_keeps_the_source(tmp_path, people):
    before = people.read_bytes()
    steps = [{"column": "id", "do": "code"}, {"column": "email", "do": "drop"}, {"column": "age", "do": "topcode", "at": 35}]
    a = rdm.deidentify(people, steps, tmp_path / "share/a.csv", tmp_path / "keys/k")
    b = rdm.deidentify(people, steps, tmp_path / "share/b.csv", tmp_path / "keys/k")
    c = rdm.deidentify(people, steps, tmp_path / "share/c.csv", tmp_path / "keys2/k")
    A, B, C = (pd.read_csv(x["file"]) for x in (a, b, c))
    assert A.equals(B) and not A["id"].equals(C["id"]) and people.read_bytes() == before
    assert "email" not in A and A["age"].astype(str).str.contains("35 or more").sum() == 10
    text = (tmp_path / "share/a.csv").read_text() + json.dumps(a["steps"])
    assert (tmp_path / "keys/k").read_text() not in text
    assert rdm.risk(a["file"], ["sex"], k=5)["meets_threshold"]


def test_dictionary_hides_flagged_columns_and_is_not_replaced(tmp_path, people):
    r = rdm.dictionary(people, tmp_path / "d.json")
    assert "p1@example.org" not in json.dumps(r) and next(v for v in r["variables"] if v["name"] == "email")["personal"]
    assert rdm.quality(people, tmp_path / "d.json")["by_dimension"]["validity"] == 0
    with pytest.raises(PhdriError) as e:
        rdm.dictionary(people, tmp_path / "d.json")
    assert code(e) == "would_overwrite"


def test_release_reads_the_ethics_record(tmp_path):
    rec = {"title": "Interviews", "classification": "confidential", "access": "restricted", "access_conditions": "agreement", "personal_data": True, "consent_allows_sharing": True, "identifiers_removed": True, "licence": "agreement", "release_agreed_by": "A"}
    assert rdm.release(rec)["may_be_shared"]
    assert rdm.release(rec, folder=tmp_path)["blocked_by"] == ["Ethics record: no approval on record."]
    assert "retention" in rdm.release({**rec, "retention_until": "2020-01-01"})["blocked_by"][0]


def test_metadata_readme(tmp_path):
    r = rdm.metadata({"title": "Heat | data", "identifier": "10.5281/zenodo.1", "creators": [{"name": "A", "orcid": "0000-0002-1825-0097"}], "publisher": "Zenodo", "publication_year": 2026, "resource_type": "Dataset"}, tmp_path / "README.md")
    assert r["complete"] and "Licence" in r["recommended_missing"] and "licence" in r["to_complete"]


# ---- questionnaires

L5 = ["Strongly disagree", "Disagree", "Neither", "Agree", "Strongly agree"]


def quest(*items, **kw):
    return {"title": "Test", "items": [{"id": f"i{n}", "type": "likert", "options": L5, **i} for n, i in enumerate(items, 1)], **kw}


@pytest.mark.parametrize("text, kind", [("Don't you agree that fees are too high?", "leading"), ("The disastrous reform helped me.", "loaded"), ("I always read the manual.", "absolute"), ("I regularly do sport.", "vague_amount"), ("It is not uncommon that I sleep badly.", "double_negative"), ("Would you use the app if it were free?", "hypothetical")])
def test_wording_faults(text, kind):
    assert kind in [p["kind"] for p in survey.check(quest({"text": text}))["problems"]]


@pytest.mark.parametrize("text", ["How satisfied are you with your salary?", "In the last 7 days, on how many days did you walk to work?", "I can reach my supervisor when I need advice.", "How would you describe terms and conditions in your contract?"])
def test_good_wording_is_left_alone(text):
    bad = {"double_barrelled", "leading", "loaded", "absolute", "vague_amount", "double_negative", "hypothetical", "long"}
    assert not bad & {p["kind"] for p in survey.check(quest({"text": text}))["problems"]}


def test_undefined_links_are_refused():
    for bad in ({"construct": "X"}, {"section": "X"}, {"answers": ["RQ9"]}, {"ask_if": {"item": "zz", "in": ["Yes"]}}):
        with pytest.raises(PhdriError):
            survey.check(quest({"text": "I feel calm.", **bad}))


def test_scores_accept_labels_or_codes_and_wait_for_enough_answers(tmp_path):
    q = quest({"text": "I feel calm.", "construct": "C"}, {"text": "I feel rested.", "construct": "C"}, {"text": "I feel tense.", "construct": "C", "reverse": True}, constructs=[{"id": "C", "name": "Calm"}])
    pd.DataFrame({"i1": ["Agree", 5, None], "i2": [4, "Strongly agree", 3], "i3": [2, "Strongly disagree", 3]}).to_csv(tmp_path / "a.csv", index=False)
    r = survey.score(q, tmp_path / "a.csv", tmp_path / "s.csv")
    assert r["constructs"]["C"]["mean"] == 4.5 and r["constructs"]["C"]["not_scored"] == 1 and not r["impossible_answers"]
    assert survey.score(q, tmp_path / "a.csv", min_answered=.6)["constructs"]["C"]["n"] == 3


def test_lawshe_threshold_is_the_exact_binomial():
    r = survey.content_validity({"essential": {"a": [1] * 8 + [0] * 2}})["lawshe"]
    assert r["essential_votes_needed"] == 9 and r["items"][0]["cvr"] == pytest.approx(.6)
    assert survey.content_validity({"essential": {"a": [1, 1, 1]}})["lawshe"]["essential_votes_needed"] is None


def test_form_and_codebook(tmp_path):
    q = quest({"text": "I feel calm."}, {"text": "Which do you use?", "type": "multiple", "options": ["Bus", "Train"]}, introduction="Hello")
    r = survey.codebook(q, tmp_path / "c.xlsx", tmp_path / "answers.csv")
    assert [v["variable"] for v in r["variables"]] == ["i1", "i2_1", "i2_2"]
    assert (tmp_path / "answers.csv").read_text(encoding="utf-8-sig").strip() == "respondent,i1,i2_1,i2_2"
    assert survey.form(q, tmp_path / "f.docx")["questions"] == 2


# ---- rehearsal review

TEXT = "# Writing groups\n\nWe compared two groups of doctoral students during one term at a single university.\n\nStudents chose their own group before the study began.\n\nThe results show that writing groups cause faster progress.\n"


def finding(quote, severity="major", title="A weak point"):
    return {"title": title, "basis": "quote", "quote": quote, "page": 1, "severity": severity, "why": "The conclusion depends on this.", "question": "How do you know this?", "to_resolve": "Limit the conclusion in the text."}


def test_review_from_start_to_report(tmp_path):
    (tmp_path / "m.md").write_text(TEXT)
    d = tmp_path / "r"
    peer.start(d, [tmp_path / "m.md"])
    with pytest.raises(PhdriError):  # an examiner role of Defence Mode does not belong here
        defence.add(d, {"reviewer": "conclusions", "pages_read": [1], "findings": []})
    defence.add(d, {"reviewer": "methodology", "separate_context": True, "pages_read": [1], "findings": [finding("Students chose their own group before the study", "critical")]})
    assert peer.assess(d)["readiness"] == "review_incomplete"
    defence.add(d, {"reviewer": "statistics", "separate_context": True, "pages_read": [1], "findings": [finding("Students chose their own group before the study began", "major")]})
    for who in ("literature", "presentation"):
        defence.add(d, {"reviewer": who, "separate_context": True, "pages_read": [1], "findings": []})
    a = peer.assess(d)
    assert a["readiness"] == "not_ready" and len(a["open_points"]) == 1 and a["open_points"][0]["raised_by"] == ["methodology", "statistics"] and a["decision_of_a_journal"] is None
    r = peer.report(d, tmp_path / "out.md")
    text = (tmp_path / "out.md").read_text(encoding="utf-8")
    assert r["readiness"] == "not_ready" and "rehearsal by an AI" in text and "Reviewer 4" in text and "- [ ] D1" in text and "accepted" not in text.lower()
    assert peer.report(d, tmp_path / "out.docx")["open_points"] == 1


def test_defence_record_is_not_read_as_a_review(tmp_path):
    (tmp_path / "m.md").write_text(TEXT)
    defence.start(tmp_path / "d", [tmp_path / "m.md"])
    with pytest.raises(PhdriError) as e:
        peer.assess(tmp_path / "d")
    assert code(e) == "wrong_record"


def test_writer_tables_and_marks(tmp_path):
    w = writer.write(["# A", "", *writer.table([{"a": "x|y", "b": ["1", "2"]}], ["a", "b"]), writer.blank("one"), writer.blank("one")], tmp_path / "a.docx")
    import docx

    d = docx.Document(w["file"])
    assert d.tables[0].cell(1, 0).text == "x|y" and w["to_complete"] == ["one"]
