from app.splitter import split_requirements
from app.rules import run_rules
from app.engine import analyze


def types(text):
    return {d["type"] for d in run_rules(text)}


def test_splitter_ids_and_filtering():
    text = "1. Introduction\nREQ-1 The system shall log in users.\nREQ-2 The system shall\nexport reports.\nThis is a heading line"
    reqs = split_requirements(text)
    assert [r["id"] for r in reqs] == ["REQ-1", "REQ-2"]
    assert "export reports" in reqs[1]["text"]


def test_vague():
    d = run_rules("The system shall be user-friendly.")
    assert any(x["type"] == "vague_term" and x["text"].lower() == "user-friendly" for x in d)


def test_weak_modal():
    assert "weak_modal" in types("The system should send an email.")
    assert "weak_modal" not in types("The system shall send an email.")


def test_open_ended():
    assert "open_ended" in types("The system shall export PDF, CSV, etc.")


def test_no_measure_and_ok_measure():
    assert "no_measurable_value" in types("The response time shall be short.")
    assert "no_measurable_value" not in types("The response time shall be under 2 seconds.")


def test_compound():
    assert "compound" in types("The system shall save the file and shall notify the user.")


def test_passive():
    assert "passive_no_actor" in types("The file shall be deleted after upload.")
    assert "passive_no_actor" not in types("The file shall be encrypted by the server.")


def test_comparative():
    assert "comparative_no_baseline" in types("The system shall be faster.")
    assert "comparative_no_baseline" not in types("The system shall be faster than version 1.0.")


def test_clean_requirement_scores_100():
    r = analyze("REQ-1 When a user enters a wrong password three times, the system shall lock the account for 15 minutes.")
    assert r["score"] == 100


def test_spans_match_text():
    for d in run_rules("The system should be fast and easy, etc."):
        pass
    text = "The system should be fast and easy, etc."
    for d in run_rules(text):
        assert text[d["span"][0]:d["span"][1]] == d["text"]


def test_analyze_shape():
    r = analyze("REQ-1 The system should be fast.")
    assert set(r) == {"mode", "score", "requirements", "notes"}
    assert r["requirements"][0]["defects"][0]["requirement_id"] == "REQ-1"


def test_r9_to_r12():
    assert "absolute_claim" in types("The system shall never lose data.")
    assert "placeholder" in types("The system shall respond within TBD seconds.")
    assert "escape_clause" in types("The system shall encrypt data where possible.")
    long = "The system shall " + " ".join(["process"] * 45) + "."
    assert "over_long" in types(long)
    assert "escape_clause" not in types("The system shall encrypt all data.")


def test_bracket_placeholder_and_adverbs():
    assert "placeholder" in types("The system shall support [number] users.")
    assert "vague_term" in types("The system shall handle errors appropriately.")
