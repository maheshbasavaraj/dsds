"""DSDS validation, session persistence, 404s, resume shape and API docs tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from dsds.cases import all_cases
from dsds.web.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    """Every test gets its own SQLite file (store resolves DSDS_DB_PATH per call)."""
    monkeypatch.setenv("DSDS_DB_PATH", str(tmp_path / "sessions.sqlite3"))


def _playable(cid: str = "ds_stack") -> dict:
    r = client.get(f"/api/cases/{cid}")
    assert r.status_code == 200
    return r.json()


def _first_option(case: dict) -> tuple[str, str]:
    d = case["setup_decisions"][0]
    return d["id"], d["options"][0]["key"]


# ---------------------------------------------------------------- health / docs
def test_health_reports_version_and_case_count():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "dsds"
    assert body["version"] == app.version
    assert body["case_count"] == len(all_cases()) == 6


def test_openapi_has_summaries_tags_and_session_routes():
    spec = client.get("/openapi.json").json()
    assert {t["name"] for t in spec["tags"]} >= {"cases", "answers", "sessions", "meta"}
    paths = spec["paths"]
    for path in ("/api/cases", "/api/cases/{case_id}/answer", "/api/cases/{case_id}/session"):
        assert path in paths
    session_ops = paths["/api/cases/{case_id}/session"]
    assert {"get", "post", "delete"} <= set(session_ops)
    for op in ("get", "post", "delete"):
        assert session_ops[op].get("summary")
        assert "sessions" in session_ops[op].get("tags", [])
    assert paths["/api/cases/{case_id}"]["get"].get("summary")


# ---------------------------------------------------------------- answer validation
def test_answer_bad_decision_id_is_400():
    case = _playable()
    r = client.post(
        "/api/cases/ds_stack/answer",
        json={"decision_id": "no_such_decision", "choice_key": "A"},
    )
    assert r.status_code == 400
    assert "Unknown decision_id" in r.json()["detail"]
    assert case["decision_order"]


def test_answer_bad_choice_key_is_400():
    did, _ = _first_option(_playable())
    r = client.post(
        "/api/cases/ds_stack/answer", json={"decision_id": did, "choice_key": "Z"}
    )
    assert r.status_code == 400
    assert "Invalid choice" in r.json()["detail"]


def test_answer_empty_or_oversized_choice_is_422():
    did, _ = _first_option(_playable())
    for key in ("", "ABC"):
        r = client.post(
            "/api/cases/ds_stack/answer", json={"decision_id": did, "choice_key": key}
        )
        assert r.status_code == 422


def test_answer_always_returns_best_rationale():
    case = _playable("ds_arrays")
    did = case["setup_decisions"][0]["id"]
    for o in case["setup_decisions"][0]["options"]:
        g = client.post(
            "/api/cases/ds_arrays/answer", json={"decision_id": did, "choice_key": o["key"]}
        ).json()
        assert g["best_rationale"], "best option rationale must be present after every answer"
        assert g["best_key"] and g["best_text"]
        if g["is_best"]:
            assert g["best_feedback"] == ""
        else:
            assert g["best_feedback"] == g["best_rationale"]


def test_complete_rejects_missing_or_unknown_answers():
    case = _playable("ds_arrays")
    did, key = _first_option(case)
    r = client.post(
        "/api/cases/ds_arrays/complete", json={"answers": [{"decision_id": did, "choice_key": key}]}
    )
    assert r.status_code == 400
    assert "Missing answers" in r.json()["detail"]

    r2 = client.post(
        "/api/cases/ds_arrays/complete",
        json={"answers": [{"decision_id": "bogus", "choice_key": "A"}]},
    )
    assert r2.status_code == 400


def test_complete_rejects_bad_choice_key():
    answers = [{"decision_id": d, "choice_key": "A"} for d in _playable("ds_arrays")["decision_order"]]
    answers[0]["choice_key"] = "9"
    r = client.post("/api/cases/ds_arrays/complete", json={"answers": answers})
    assert r.status_code == 400


# ---------------------------------------------------------------- session endpoint
def test_session_get_404_before_any_save():
    r = client.get("/api/cases/ds_queue/session")
    assert r.status_code == 404
    assert "No saved session" in r.json()["detail"]


def test_session_save_and_get_roundtrip_exact_resume():
    case = _playable("ds_queue")
    d0 = case["setup_decisions"][0]
    d1 = case["stages"][0]["decision"]
    payload = {
        "answers": [
            {"decision_id": d0["id"], "choice_key": d0["options"][0]["key"]},
            {"decision_id": d1["id"], "choice_key": d1["options"][1]["key"]},
        ],
        "step_index": 4,
        "stage": case["stages"][0]["stage"],
    }
    r = client.post("/api/cases/ds_queue/session", json=payload)
    assert r.status_code == 200
    saved = r.json()
    assert saved["status"] == "saved"
    assert saved["answers"] == 2
    assert saved["step_index"] == 4
    assert saved["stage"] == case["stages"][0]["stage"]
    assert saved["saved_at"] > 0

    g = client.get("/api/cases/ds_queue/session")
    assert g.status_code == 200
    data = g.json()
    # resume payload shape
    assert data["status"] == "found"
    assert data["case_id"] == "ds_queue"
    assert data["step_index"] == 4
    assert data["stage"] == case["stages"][0]["stage"]
    assert data["saved_at"] == saved["saved_at"]
    assert [a["decision_id"] for a in data["answers"]] == [d0["id"], d1["id"]]
    assert data["report"] is None  # partial session -> no report yet
    for a in data["answers"]:
        assert set(a) == {"decision_id", "choice_key", "grade"}
        assert a["grade"]["decision_id"] == a["decision_id"]
        assert a["grade"]["chosen_key"] == a["choice_key"]
        assert 1 <= a["grade"]["score"] <= 5
        assert a["grade"]["weighted"] == a["grade"]["score"] * a["grade"]["weight"]

    # saving again replaces the row (one session per case)
    r2 = client.post(
        "/api/cases/ds_queue/session",
        json={"answers": payload["answers"][:1], "step_index": 2, "stage": None},
    )
    assert r2.status_code == 200
    g2 = client.get("/api/cases/ds_queue/session").json()
    assert len(g2["answers"]) == 1
    assert g2["step_index"] == 2
    assert g2["stage"] is None


def test_session_saved_across_cases_and_full_session_embeds_report():
    case = _playable("ds_linked_list")
    answers = [
        {"decision_id": d, "choice_key": "A"} for d in case["decision_order"]
    ]
    r = client.post(
        "/api/cases/ds_linked_list/session",
        json={"answers": answers, "step_index": len(case["decision_order"]) + 2},
    )
    assert r.status_code == 200
    data = client.get("/api/cases/ds_linked_list/session").json()
    assert data["report"] is not None
    assert data["report"]["case_id"] == "ds_linked_list"
    assert len(data["report"]["answers"]) == len(case["decision_order"])
    # other case untouched -> independent sessions
    assert client.get("/api/cases/ds_heap/session").status_code == 404


def test_session_post_rejects_bad_answers():
    case = _playable("ds_stack")
    did, key = _first_option(case)
    bad_decision = client.post(
        "/api/cases/ds_stack/session",
        json={"answers": [{"decision_id": "nope", "choice_key": "A"}], "step_index": 1},
    )
    assert bad_decision.status_code == 400
    bad_choice = client.post(
        "/api/cases/ds_stack/session",
        json={"answers": [{"decision_id": did, "choice_key": "Q"}], "step_index": 1},
    )
    assert bad_choice.status_code == 400
    # nothing persisted by rejected saves
    assert client.get("/api/cases/ds_stack/session").status_code == 404
    # negative cursor is a 422, not a 500
    neg = client.post(
        "/api/cases/ds_stack/session",
        json={"answers": [{"decision_id": did, "choice_key": key}], "step_index": -1},
    )
    assert neg.status_code == 422


def test_session_delete():
    case = _playable("ds_hashmap")
    did, key = _first_option(case)
    client.post(
        "/api/cases/ds_hashmap/session",
        json={"answers": [{"decision_id": did, "choice_key": key}], "step_index": 1},
    )
    d = client.delete("/api/cases/ds_hashmap/session")
    assert d.status_code == 200
    assert d.json()["status"] == "deleted"
    assert client.get("/api/cases/ds_hashmap/session").status_code == 404
    again = client.delete("/api/cases/ds_hashmap/session")
    assert again.json()["status"] == "absent"


# ---------------------------------------------------------------- 404s
@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", "/api/cases/not_a_case", None),
        ("post", "/api/cases/not_a_case/answer", {"decision_id": "x", "choice_key": "A"}),
        ("post", "/api/cases/not_a_case/complete", {"answers": []}),
        ("post", "/api/cases/not_a_case/session", {"answers": []}),
        ("get", "/api/cases/not_a_case/session", None),
        ("delete", "/api/cases/not_a_case/session", None),
    ],
)
def test_unknown_case_is_404(method, path, body):
    r = getattr(client, method)(path, **({"json": body} if body is not None else {}))
    assert r.status_code == 404
    assert "Unknown case" in r.json()["detail"]


def test_unknown_api_and_static_paths_are_404():
    assert client.get("/api/does-not-exist").status_code == 404
    assert client.get("/static/no-such-file.js").status_code == 404
    assert client.get("/api/cases").status_code == 200


def test_spa_route_still_serves_shell():
    r = client.get("/play/ds_arrays")
    assert r.status_code == 200
    assert "Data Structure Design Studio" in r.text
