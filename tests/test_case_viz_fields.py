"""Tests for visualizer/cost metadata on cases, serialization and the audit gate.

Covers DSDS wave 1 items 12, 31, 32, 91, 92 (docs/DSDS_WAVE1.md section A).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dsds.cases import all_cases, get_case
from dsds.cases._mcq import opt, with_shuffled_options
from dsds.models.case import DecisionPoint
from dsds.web.app import app
from dsds.web.serialize import _decision_public, resume_payload
from dsds.web.vizspec import STRUCTURES, array_fields, cost, option_costs

client = TestClient(app)

ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = ROOT / "scripts" / "audit_dsds_cases.py"
REQUIRED_FIELDS = (
    "structure",
    "operation",
    "n",
    "cost",
    "touched",
    "option_costs",
    "code",
    "viz",
)


def _load_audit_module():
    spec = importlib.util.spec_from_file_location("audit_dsds_cases", AUDIT_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit = _load_audit_module()


def _playable_decisions(payload: dict):
    yield from payload["setup_decisions"]
    for stage in payload["stages"]:
        yield stage["decision"]
    yield from payload["closing_decisions"]
    yield from payload["reflection_questions"]


# --------------------------------------------------------------- model content
def test_all_six_structures_are_present_and_case_models_cover_them():
    cases = all_cases()
    assert [c.id for c in cases] == [
        "ds_arrays",
        "ds_linked_list",
        "ds_stack",
        "ds_queue",
        "ds_hashmap",
        "ds_heap",
    ]
    assert {c.structure for c in cases} == set(STRUCTURES)
    for case in cases:
        assert case.structure in STRUCTURES


def test_every_decision_has_complete_viz_metadata():
    for case in all_cases():
        assert audit.validate_case(case) == [], case.id
        for dp in case.all_decision_points():
            for name in REQUIRED_FIELDS:
                value = getattr(dp, name)
                if name == "touched":
                    assert isinstance(value, list), f"{case.id}/{dp.id}: touched"
                else:
                    assert value not in (None, "", [], {}), f"{case.id}/{dp.id}: {name}"
            assert dp.structure in STRUCTURES
            assert dp.structure == case.structure
            assert isinstance(dp.operation, str) and dp.operation.strip()
            assert isinstance(dp.n, int) and dp.n > 0
            assert isinstance(dp.cost, dict)
            assert set(dp.cost) >= {"label", "ops", "unit"}
            assert dp.cost["label"].startswith("O(")
            assert isinstance(dp.touched, list)
            assert isinstance(dp.code, list) and all(line.strip() for line in dp.code)

            option_keys = {o.key for o in dp.options}
            assert set(dp.option_costs) == option_keys, dp.id
            for key, badge in dp.option_costs.items():
                assert set(badge) >= {"label", "ops"}, (dp.id, key)
                assert badge["label"].startswith("O(")
                assert isinstance(badge["ops"], int) and badge["ops"] >= 0

            viz = dp.viz
            assert viz["structure"] == dp.structure
            assert viz["op"] == dp.operation
            assert viz["n"] == dp.n
            assert viz["touched"] == dp.touched
            assert viz["cost"] == dp.cost
            assert viz["code"] == dp.code
            assert isinstance(viz["items"], list) and viz["items"], dp.id
            assert all(isinstance(i, str) and 0 < len(i) <= 6 for i in viz["items"])
            assert isinstance(viz["pointers"], dict)
            for pointer in viz["pointers"].values():
                assert isinstance(pointer, (int, str))
            for idx in dp.touched:
                assert 0 <= idx < len(viz["items"]), dp.id

            assert set(viz["outcomes"]) == option_keys, dp.id
            for key, outcome in viz["outcomes"].items():
                after = outcome["after"]
                assert isinstance(after, dict) and (
                    "items" in after or "pointers" in after
                ), (dp.id, key)
                if "items" in after:
                    assert all(
                        isinstance(i, str) and 0 < len(i) <= 6
                        for i in after["items"]
                    )
                assert isinstance(outcome["ops"], int) and outcome["ops"] >= 0
                assert outcome["cost"].startswith("O(")


def test_per_structure_builders_make_valid_specs():
    items = ["A", "B", "C"]
    builders = {s: s for s in STRUCTURES}
    for structure in builders:
        fields = array_fields  # same shape signature for every builder
        assert callable(fields)
        from dsds.web.vizspec import build_fields

        built = build_fields(
            structure,
            "demo op",
            3,
            items,
            cost=cost("O(1)", 1, "step"),
            touched=[1],
            option_costs=option_costs(A=("O(1)", 1), B=("O(n)", 3)),
            code=["line 1", "line 2"],
        )
        assert built["structure"] == structure
        assert built["viz"]["pointers"]  # per-structure default pointer chips
        assert set(built["viz"]["outcomes"]) == {"A", "B"}


def test_shuffled_options_remap_option_costs_and_outcomes():
    for case in all_cases():
        for dp in case.all_decision_points():
            shuffled = with_shuffled_options(dp)
            orig_key_by_text = {o.text: o.key for o in dp.options}
            assert set(shuffled.option_costs) == {o.key for o in shuffled.options}
            assert set(shuffled.viz["outcomes"]) == {o.key for o in shuffled.options}
            for opt in shuffled.options:
                old_key = orig_key_by_text[opt.text]
                assert shuffled.option_costs[opt.key] == dp.option_costs[old_key], dp.id
                assert (
                    shuffled.viz["outcomes"][opt.key]
                    == dp.viz["outcomes"][old_key]
                ), dp.id
            # unmapped fields carry through unchanged
            assert shuffled.structure == dp.structure
            assert shuffled.operation == dp.operation
            assert shuffled.n == dp.n
            assert shuffled.cost == dp.cost
            assert shuffled.touched == dp.touched
            assert shuffled.code == dp.code
            assert shuffled.viz["items"] == dp.viz["items"]
            assert shuffled.viz["pointers"] == dp.viz["pointers"]


def test_legacy_decision_defaults_are_backwards_compatible():
    dp = DecisionPoint(
        id="legacy_demo",
        prompt="Legacy decision",
        options=[
            opt("A", "Best", 5, "Best option reasoning here."),
            opt("B", "Weak", 1, "Weak option reasoning here."),
            opt("C", "Mid", 3, "Mid option reasoning here."),
        ],
    )
    assert dp.structure == ""
    assert dp.operation == ""
    assert dp.n == 0
    assert dp.cost == {}
    assert dp.touched == []
    assert dp.option_costs == {}
    assert dp.code == []
    assert dp.viz == {}
    public = _decision_public(dp)
    for name in REQUIRED_FIELDS:
        assert name in public
    assert public["structure"] == ""
    assert public["viz"] == {}


# ------------------------------------------------------------------------ API
def test_api_case_payload_includes_viz_fields_for_every_decision():
    for case in all_cases():
        r = client.get(f"/api/cases/{case.id}")
        assert r.status_code == 200
        payload = r.json()
        for decision in _playable_decisions(payload):
            for name in REQUIRED_FIELDS:
                assert name in decision, f"{case.id}/{decision['id']}: missing {name}"
            option_keys = {o["key"] for o in decision["options"]}
            assert set(decision["option_costs"]) == option_keys
            assert set(decision["viz"]["outcomes"]) == option_keys
            assert decision["structure"] == case.structure
            assert decision["viz"]["structure"] == case.structure
            assert decision["viz"]["op"] == decision["operation"]
            assert decision["viz"]["n"] == decision["n"]
            assert decision["cost"]["label"].startswith("O(")
            assert all(
                isinstance(i, str) and 0 < len(i) <= 6
                for i in decision["viz"]["items"]
            )
            assert decision["code"]


def test_answer_and_resume_payloads_carry_viz_fields():
    case = get_case("ds_queue")
    dp = case.setup_decisions[0]
    public = _decision_public(dp)
    zero = public["options"][0]

    r = client.post(
        f"/api/cases/{case.id}/answer",
        json={"decision_id": public["id"], "choice_key": zero["key"]},
    )
    assert r.status_code == 200
    grade = r.json()
    for name in REQUIRED_FIELDS:
        assert name in grade
    assert grade["structure"] == "queue"
    assert set(grade["option_costs"]) == {o["key"] for o in public["options"]}
    assert set(grade["viz"]["outcomes"]) == {o["key"] for o in public["options"]}

    resumed = resume_payload(
        case, [{"decision_id": public["id"], "choice_key": zero["key"]}]
    )
    grade2 = resumed["answers"][0]["grade"]
    for name in REQUIRED_FIELDS:
        assert name in grade2
    assert grade2["viz"]["items"] == public["viz"]["items"]


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DSDS_DB_PATH", str(tmp_path / "sessions.sqlite3"))


def test_saved_session_payload_includes_viz_fields(isolated_db):
    for case in all_cases():
        payload = client.get(f"/api/cases/{case.id}").json()
        decision = payload["setup_decisions"][0]
        key = decision["options"][0]["key"]
        saved = client.post(
            f"/api/cases/{case.id}/session",
            json={
                "answers": [{"decision_id": decision["id"], "choice_key": key}],
                "step_index": 1,
            },
        )
        assert saved.status_code == 200
        restored = client.get(f"/api/cases/{case.id}/session")
        assert restored.status_code == 200
        grade = restored.json()["answers"][0]["grade"]
        for name in REQUIRED_FIELDS:
            assert name in grade, f"{case.id}: session grade missing {name}"
        assert grade["structure"] == case.structure
        assert set(grade["option_costs"]) == {o["key"] for o in decision["options"]}
        assert set(grade["viz"]["outcomes"]) == {o["key"] for o in decision["options"]}


# ----------------------------------------------------------------- audit gate
def test_audit_script_exits_zero_on_real_cases():
    proc = subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OK: 6 case(s), 48 decision(s)" in proc.stdout


def test_audit_script_exits_one_on_broken_fixture(tmp_path):
    fixture = tmp_path / "broken_fixture.py"
    fixture.write_text(
        "from dsds.cases import get_case\n"
        "\n"
        "def build():\n"
        "    case = get_case('ds_arrays')\n"
        "    dp = case.all_decision_points()[0]\n"
        "    dp.viz = {}\n"
        "    dp.option_costs.pop('A', None)\n"
        "    return case\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT), str(fixture)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    output = proc.stdout + proc.stderr
    assert "FAIL" in output
    assert "viz" in output
    assert "option_costs" in output


def test_audit_module_flags_clean_and_broken_decisions_in_memory():
    case = get_case("ds_stack")
    assert audit.validate_case(case) == []

    broken = get_case("ds_stack")
    dp = broken.stages[0].decision
    dp.viz = {}
    errors = audit.validate_case(broken)
    assert any("viz" in err for err in errors), errors
    assert json.dumps(errors)  # list of strings is serializable
