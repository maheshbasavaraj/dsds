"""Spaced-review queue: interval ladder, ease-out, empty state and validation."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from dsds.web import store
from dsds.web.app import app

client = TestClient(app)

CASE_ID = "ds_stack"


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    """Every test gets its own SQLite file (store resolves DSDS_DB_PATH per call)."""
    monkeypatch.setenv("DSDS_DB_PATH", str(tmp_path / "review.sqlite3"))


def _playable(case_id: str = CASE_ID) -> dict:
    r = client.get(f"/api/cases/{case_id}")
    assert r.status_code == 200
    return r.json()


def _decisions(case: dict) -> list[dict]:
    return [
        *case["setup_decisions"],
        *[s["decision"] for s in case["stages"]],
        *case["closing_decisions"],
        *case["reflection_questions"],
    ]


def _find_miss(case_id: str = CASE_ID, decision_id: str | None = None) -> tuple[str, str, int]:
    """Locate a (decision_id, choice_key, score) that grades below 3."""
    case = _playable(case_id)
    for d in _decisions(case):
        if decision_id is not None and d["id"] != decision_id:
            continue
        for o in d["options"]:
            g = client.post(
                f"/api/cases/{case_id}/answer",
                json={"decision_id": d["id"], "choice_key": o["key"]},
            ).json()
            if g["score"] < 3:
                return d["id"], o["key"], g["score"]
    raise AssertionError("no failing option found")


def _find_hit(case_id: str = CASE_ID, decision_id: str | None = None) -> tuple[str, str, int]:
    """Locate a (decision_id, choice_key, score) that grades 3 or better."""
    case = _playable(case_id)
    for d in _decisions(case):
        if decision_id is not None and d["id"] != decision_id:
            continue
        for o in d["options"]:
            g = client.post(
                f"/api/cases/{case_id}/answer",
                json={"decision_id": d["id"], "choice_key": o["key"]},
            ).json()
            if g["score"] >= 4:
                return d["id"], o["key"], g["score"]
    raise AssertionError("no strong option found")


def _grade(cid: str, decision_id: str, score: int, client_id: str = "cli-test"):
    return client.post(
        "/api/review/grade",
        json={
            "client": client_id,
            "case_id": cid,
            "decision_id": decision_id,
            "score": score,
        },
    )


# ---------------------------------------------------------------- empty state
def test_empty_queue_for_new_client():
    r = client.get("/api/review", params={"client": "brand-new-client"})
    assert r.status_code == 200
    assert r.json() == {"due": [], "due_count": 0, "next_due_at": None}


def test_empty_queue_is_per_client():
    did, _, _ = _find_miss()
    assert _grade(CASE_ID, did, 1, client_id="alice").status_code == 200
    other = client.get("/api/review", params={"client": "bob"}).json()
    assert other == {"due": [], "due_count": 0, "next_due_at": None}


# ---------------------------------------------------------------- interval ladder
def test_miss_ladder_is_one_three_seven_sixteen_days():
    did, _, miss_score = _find_miss()
    expected = [1, 3, 7, 16, 16]
    for want in expected:
        before = time.time()
        r = _grade(CASE_ID, did, miss_score, client_id="cli-ladder")
        after = time.time()
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "scheduled"
        assert body["client"] == "cli-ladder"
        assert body["case_id"] == CASE_ID
        assert body["decision_id"] == did
        assert body["last_grade"] == miss_score
        assert body["interval_days"] == want
        assert before + want * 86400 <= body["due_at"] <= after + want * 86400
        # Not due yet, but it is the next thing scheduled.
        queue = client.get("/api/review", params={"client": "cli-ladder"}).json()
        assert queue["due"] == []
        assert queue["due_count"] == 0
        assert queue["next_due_at"] == body["due_at"]


def test_miss_ladder_keeps_a_falling_ease_and_caps_it():
    did, _, _ = _find_miss()
    eases = []
    for _ in range(5):
        eases.append(_grade(CASE_ID, did, 1, client_id="cli-ease").json()["ease"])
    assert eases[0] < store.REVIEW_DEFAULT_EASE
    assert eases == sorted(eases, reverse=True)
    assert eases[-1] == store.REVIEW_MIN_EASE
    assert all(store.REVIEW_MIN_EASE <= e <= store.REVIEW_MAX_EASE for e in eases)


def test_correct_answer_eases_out_to_sixteen_days_and_resets_ladder():
    did, _, _ = _find_miss()
    assert _grade(CASE_ID, did, 1, client_id="cli-hit").json()["interval_days"] == 1
    assert _grade(CASE_ID, did, 2, client_id="cli-hit").json()["interval_days"] == 3

    hit = _grade(CASE_ID, did, 4, client_id="cli-hit").json()
    assert hit["interval_days"] == 16
    assert hit["last_grade"] == 4
    assert hit["due_at"] > time.time() + 15 * 86400

    # Another correct answer keeps it at 16 days (no runaway growth).
    assert _grade(CASE_ID, did, 5, client_id="cli-hit").json()["interval_days"] == 16

    # A fresh miss after a correct answer restarts the ladder at 1 day.
    restarted = _grade(CASE_ID, did, 1, client_id="cli-hit").json()
    assert restarted["interval_days"] == 1


def test_score_three_counts_as_correct():
    did, _, _ = _find_miss()
    assert _grade(CASE_ID, did, 1, client_id="cli-three").json()["interval_days"] == 1
    assert _grade(CASE_ID, did, 3, client_id="cli-three").json()["interval_days"] == 16


# ---------------------------------------------------------------- due listing
def test_due_items_shape_order_and_next_due_at():
    case = _playable(CASE_ID)
    ids = [d["id"] for d in _decisions(case)][:2]
    now = time.time()
    # Older miss first, newer miss second, plus one item scheduled in the future.
    store.record_review("cli-due", CASE_ID, ids[0], 1, now=now - 3 * 86400)
    store.record_review("cli-due", CASE_ID, ids[1], 1, now=now - 2 * 86400)
    future = store.record_review("cli-due", "ds_queue", "whatever", 1, now=now)

    body = client.get("/api/review", params={"client": "cli-due"}).json()
    assert body["due_count"] == 2
    assert len(body["due"]) == 2
    assert [d["decision_id"] for d in body["due"]] == ids
    for d in body["due"]:
        assert set(d) == {"case_id", "decision_id", "due_at", "interval_days"}
        assert d["case_id"] == CASE_ID
        assert d["interval_days"] == 1
        assert d["due_at"] < now
    assert body["due"][0]["due_at"] < body["due"][1]["due_at"]
    assert body["next_due_at"] == future["due_at"]


def test_due_items_span_cases_and_due_count_matches_length():
    case_a = _playable("ds_stack")
    case_b = _playable("ds_queue")
    now = time.time()
    a = _decisions(case_a)[0]["id"]
    b = _decisions(case_b)[0]["id"]
    store.record_review("cli-multi", "ds_stack", a, 1, now=now - 5 * 86400)
    store.record_review("cli-multi", "ds_queue", b, 1, now=now - 4 * 86400)

    body = client.get("/api/review", params={"client": "cli-multi"}).json()
    assert body["due_count"] == len(body["due"]) == 2
    assert {d["case_id"] for d in body["due"]} == {"ds_stack", "ds_queue"}
    assert body["next_due_at"] is None


def test_graded_item_only_becomes_due_after_its_interval():
    did, _, _ = _find_miss()
    now = 1_800_000_000.0
    store.record_review("cli-clock", CASE_ID, did, 1, now=now)
    assert store.review_queue("cli-clock", now=now + 3600)["due_count"] == 0
    assert store.review_queue("cli-clock", now=now + 86399)["due_count"] == 0
    due = store.review_queue("cli-clock", now=now + 86400)
    assert due["due_count"] == 1
    assert due["due"][0]["decision_id"] == did
    assert due["next_due_at"] is None


# ---------------------------------------------------------------- auto-tracking
def test_answer_route_queues_new_miss_only_when_client_is_sent():
    did, key, miss_score = _find_miss()
    # No client -> no queue entry.
    assert client.post(
        f"/api/cases/{CASE_ID}/answer", json={"decision_id": did, "choice_key": key}
    ).status_code == 200
    assert client.get("/api/review", params={"client": "cli-auto"}).json()["due_count"] == 0

    g = client.post(
        f"/api/cases/{CASE_ID}/answer",
        json={"decision_id": did, "choice_key": key, "client": "cli-auto"},
    )
    assert g.status_code == 200
    assert g.json()["score"] == miss_score  # response shape unchanged
    item = store.get_review_item("cli-auto", CASE_ID, did)
    assert item is not None
    assert item["interval_days"] == 1
    assert item["last_grade"] == miss_score

    # Replaying the same miss does not advance the ladder.
    client.post(
        f"/api/cases/{CASE_ID}/answer",
        json={"decision_id": did, "choice_key": key, "client": "cli-auto"},
    )
    repeated = store.get_review_item("cli-auto", CASE_ID, did)
    assert repeated is not None and repeated["interval_days"] == 1


def test_answer_route_correct_reanswer_eases_tracked_item_out():
    did, _, _ = _find_miss()
    hit_did, hit_key, hit_score = _find_hit(decision_id=did)
    assert hit_did == did
    assert _grade(CASE_ID, did, 1, client_id="cli-heal").json()["interval_days"] == 1

    g = client.post(
        f"/api/cases/{CASE_ID}/answer",
        json={"decision_id": did, "choice_key": hit_key, "client": "cli-heal"},
    )
    assert g.status_code == 200
    assert g.json()["score"] == hit_score >= 3
    item = store.get_review_item("cli-heal", CASE_ID, did)
    assert item is not None
    assert item["interval_days"] == 16
    assert item["last_grade"] == hit_score


def test_answer_route_never_queues_a_correct_first_answer():
    hit_did, hit_key, _ = _find_hit()
    r = client.post(
        f"/api/cases/{CASE_ID}/answer",
        json={"decision_id": hit_did, "choice_key": hit_key, "client": "cli-clean"},
    )
    assert r.status_code == 200
    assert store.get_review_item("cli-clean", CASE_ID, hit_did) is None
    assert client.get("/api/review", params={"client": "cli-clean"}).json() == {
        "due": [],
        "due_count": 0,
        "next_due_at": None,
    }


def test_session_save_queues_misses_once_and_eases_correct_answers():
    did, key, _ = _find_miss()
    payload = {
        "answers": [{"decision_id": did, "choice_key": key}],
        "step_index": 1,
        "client": "cli-session",
    }
    r = client.post(f"/api/cases/{CASE_ID}/session", json=payload)
    assert r.status_code == 200
    assert r.json()["status"] == "saved"
    first = store.get_review_item("cli-session", CASE_ID, did)
    assert first is not None and first["interval_days"] == 1

    # Saving the same session again must not inflate the interval.
    for _ in range(3):
        assert client.post(f"/api/cases/{CASE_ID}/session", json=payload).status_code == 200
    again = store.get_review_item("cli-session", CASE_ID, did)
    assert again is not None
    assert again["interval_days"] == 1
    assert again["due_at"] == first["due_at"]

    hit_did, hit_key, _ = _find_hit(decision_id=did)
    payload["answers"] = [{"decision_id": hit_did, "choice_key": hit_key}]
    assert client.post(f"/api/cases/{CASE_ID}/session", json=payload).status_code == 200
    eased = store.get_review_item("cli-session", CASE_ID, did)
    assert eased is not None
    assert eased["interval_days"] == 16
    assert eased["last_grade"] >= 3


def test_session_save_without_client_leaves_queue_empty():
    did, key, _ = _find_miss()
    r = client.post(
        f"/api/cases/{CASE_ID}/session",
        json={"answers": [{"decision_id": did, "choice_key": key}], "step_index": 1},
    )
    assert r.status_code == 200
    assert store.get_review_item("None", CASE_ID, did) is None
    row = store.review_queue("cli-session")
    assert row["due_count"] == 0


# ---------------------------------------------------------------- validation
def test_review_get_requires_a_valid_client():
    assert client.get("/api/review").status_code == 422
    assert client.get("/api/review", params={"client": ""}).status_code == 422
    assert client.get("/api/review", params={"client": "x" * 65}).status_code == 422
    assert client.get("/api/review", params={"client": "has space"}).status_code == 422
    assert client.get("/api/review", params={"client": "a/b"}).status_code == 422
    # sane ids still work, including UUID-ish and colon forms
    for cid in ("c-1", "uuid:9f2a_7b", "A.B"):
        assert client.get("/api/review", params={"client": cid}).status_code == 200


def test_review_grade_validation_errors():
    did, _, _ = _find_miss()
    good = {"client": "cli-val", "case_id": CASE_ID, "decision_id": did, "score": 2}

    # score out of range or wrong type
    for bad_score in (0, 6, -1, 2.5, "abc", None):
        r = client.post("/api/review/grade", json={**good, "score": bad_score})
        assert r.status_code == 422, bad_score

    # missing / malformed fields
    for key in ("client", "case_id", "decision_id", "score"):
        body = {k: v for k, v in good.items() if k != key}
        assert client.post("/api/review/grade", json=body).status_code == 422, key
    for bad_client in ("", "x" * 65, "bad client", "a/b", "semi;colon"):
        r = client.post("/api/review/grade", json={**good, "client": bad_client})
        assert r.status_code == 422, bad_client

    # unknown case is a 404, unknown decision is a 400
    r = client.post("/api/review/grade", json={**good, "case_id": "not_a_case"})
    assert r.status_code == 404
    assert "Unknown case" in r.json()["detail"]
    r = client.post("/api/review/grade", json={**good, "decision_id": "no_such_decision"})
    assert r.status_code == 400
    assert "Unknown decision_id" in r.json()["detail"]

    # nothing persisted by any rejected call
    assert store.review_queue("cli-val") == {
        "due": [],
        "due_count": 0,
        "next_due_at": None,
    }


def test_store_rejects_out_of_range_scores():
    for score in (0, 6, True):
        with pytest.raises(ValueError):
            store.record_review("cli-x", CASE_ID, "d1", score)


# ---------------------------------------------------------------- docs
def test_review_routes_are_documented_and_additive():
    spec = client.get("/openapi.json").json()
    assert "review" in {t["name"] for t in spec["tags"]}
    paths = spec["paths"]
    assert "get" in paths["/api/review"]
    assert "post" in paths["/api/review/grade"]
    assert paths["/api/review"]["get"].get("summary")
    assert paths["/api/review/grade"]["post"].get("summary")
    assert "review" in paths["/api/review"]["get"]["tags"]
    assert "review" in paths["/api/review/grade"]["post"]["tags"]
    # the client parameter is documented on the GET route
    params = paths["/api/review"]["get"].get("parameters", [])
    assert any(p["name"] == "client" and p["in"] == "query" and p.get("required") for p in params)
    # existing routes are untouched
    for path in ("/api/cases", "/api/cases/{case_id}/answer", "/api/cases/{case_id}/session"):
        assert path in paths
    assert client.get("/api/health").json()["version"] == "0.3.0"
