"""API tests for the web layer."""

from __future__ import annotations

from collections import Counter

from fastapi.testclient import TestClient

from dsds.web.app import app
from dsds.cases._mcq import with_shuffled_options
from dsds.cases import all_cases

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_progressive_order():
    r = client.get("/api/cases")
    assert r.status_code == 200
    cases = r.json()["cases"]
    ids = [c["id"] for c in cases]
    assert ids == [
        "ds_arrays",
        "ds_linked_list",
        "ds_stack",
        "ds_queue",
        "ds_hashmap",
        "ds_heap",
    ]


def test_list_and_playable_no_scores():
    r = client.get("/api/cases")
    cases = r.json()["cases"]
    cid = cases[0]["id"]
    r2 = client.get(f"/api/cases/{cid}")
    assert r2.status_code == 200
    data = r2.json()
    for d in data["setup_decisions"]:
        for o in d["options"]:
            assert set(o.keys()) == {"key", "text"}


def test_grade_uses_shuffled_keys():
    """Client sees shuffled keys; grading must accept those keys."""
    cid = "ds_stack"
    case = client.get(f"/api/cases/{cid}").json()
    d0 = case["setup_decisions"][0]
    # try each option until we get a 5
    found5 = False
    for o in d0["options"]:
        g = client.post(
            f"/api/cases/{cid}/answer",
            json={"decision_id": d0["id"], "choice_key": o["key"]},
        ).json()
        if g["score"] == 5:
            found5 = True
            assert g["is_best"]
            break
    assert found5


def test_grade_and_complete():
    cid = "ds_arrays"
    case = client.get(f"/api/cases/{cid}").json()
    answers = []
    for did in case["decision_order"]:
        opts = None
        for bucket in (
            case["setup_decisions"],
            [s["decision"] for s in case["stages"]],
            case["closing_decisions"],
            case["reflection_questions"],
        ):
            for d in bucket:
                if d["id"] == did:
                    opts = d["options"]
        best = None
        best_score = -1
        for o in opts:
            g = client.post(
                f"/api/cases/{cid}/answer",
                json={"decision_id": did, "choice_key": o["key"]},
            ).json()
            if g["score"] > best_score:
                best_score = g["score"]
                best = o["key"]
        answers.append({"decision_id": did, "choice_key": best})

    report = client.post(f"/api/cases/{cid}/complete", json={"answers": answers}).json()
    assert report["percent"] == 100.0
    assert "debrief" in report


def test_best_letter_spread():
    letters = []
    for c in all_cases():
        for dp in c.all_decision_points():
            letters.append(with_shuffled_options(dp).best().key)
    counts = Counter(letters)
    assert len(counts) >= 3


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "Data Structure Design Studio" in r.text
