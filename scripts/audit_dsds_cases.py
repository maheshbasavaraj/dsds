#!/usr/bin/env python3
"""Audit DSDS case visualizer/cost metadata (wave 1 items 91 + 92).

By default audits all registered cases (``dsds.cases.all_cases``).  Pass one
or more Python files that expose ``build()`` (or ``make_case()``) to audit a
fixture instead — useful for proving a broken case fails the gate.

Exit code 0 when every decision in every case is complete and well-formed,
1 otherwise.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Iterable

# Make ``import dsds`` work when invoked from anywhere.
DSDS_ROOT = Path(__file__).resolve().parents[1]
if str(DSDS_ROOT) not in sys.path:
    sys.path.insert(0, str(DSDS_ROOT))

STRUCTURES = ("array", "linked_list", "stack", "queue", "hashmap", "heap")
MAX_ITEM_LEN = 6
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


def _o_label(value: Any) -> bool:
    return (
        isinstance(value, str)
        and value.startswith("O(")
        and value.endswith(")")
        and len(value) > 3
    )


def _check_cost(value: Any, where: str, *, require_unit: bool) -> list[str]:
    errs: list[str] = []
    if not isinstance(value, dict):
        return [f"{where}: must be a dict"]
    if not _o_label(value.get("label")):
        errs.append(f"{where}.label must look like 'O(1)' / 'O(n)'")
    ops = value.get("ops")
    if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
        errs.append(f"{where}.ops must be a non-negative int")
    if require_unit:
        unit = value.get("unit")
        if not isinstance(unit, str) or not unit.strip():
            errs.append(f"{where}.unit must be a non-empty string")
    return errs


def _check_items(value: Any, where: str, *, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list):
        return [f"{where}: must be a list of strings"]
    if not value and not allow_empty:
        return [f"{where}: must contain at least one item"]
    errs: list[str] = []
    for i, item in enumerate(value):
        if not isinstance(item, str) or not item:
            errs.append(f"{where}[{i}]: must be a non-empty string")
        elif len(item) > MAX_ITEM_LEN:
            errs.append(
                f"{where}[{i}]: {item!r} longer than {MAX_ITEM_LEN} chars"
            )
    return errs


def _check_pointers(value: Any, where: str) -> list[str]:
    if not isinstance(value, dict):
        return [f"{where}: must be a dict"]
    errs: list[str] = []
    for key, val in value.items():
        if not isinstance(key, str) or not key:
            errs.append(f"{where}: pointer keys must be non-empty strings")
        if not isinstance(val, (int, str)) or isinstance(val, bool):
            errs.append(f"{where}.{key}: must be an int or string")
    return errs


def validate_decision(case_id: str, dp: Any, expected_structure: str = "") -> list[str]:
    """Return a list of human-readable problems for one DecisionPoint."""
    did = getattr(dp, "id", "?")
    prefix = f"{case_id}/{did}"
    errs: list[str] = []

    for name in REQUIRED_FIELDS:
        if not hasattr(dp, name):
            errs.append(f"{prefix}: missing field '{name}'")
    if errs:
        return errs

    structure = dp.structure
    if structure not in STRUCTURES:
        errs.append(
            f"{prefix}: structure {structure!r} not in {list(STRUCTURES)}"
        )
    elif expected_structure and structure != expected_structure:
        errs.append(
            f"{prefix}: structure {structure!r} != case structure {expected_structure!r}"
        )

    if not isinstance(dp.operation, str) or not dp.operation.strip():
        errs.append(f"{prefix}: operation must be a non-empty string")

    if not isinstance(dp.n, int) or isinstance(dp.n, bool) or dp.n <= 0:
        errs.append(f"{prefix}: n must be a positive int, got {dp.n!r}")

    errs += _check_cost(dp.cost, f"{prefix}.cost", require_unit=True)

    touched = dp.touched
    if not isinstance(touched, list):
        errs.append(f"{prefix}: touched must be a list of ints")
        touched = []
    else:
        for i, idx in enumerate(touched):
            if not isinstance(idx, int) or isinstance(idx, bool):
                errs.append(f"{prefix}.touched[{i}]: must be an int")

    option_keys = [o.key for o in dp.options]
    oc = dp.option_costs
    if not isinstance(oc, dict) or not oc:
        errs.append(f"{prefix}: option_costs must be a non-empty dict")
    else:
        if set(oc) != set(option_keys):
            errs.append(
                f"{prefix}: option_costs keys {sorted(oc)} != option keys {sorted(option_keys)}"
            )
        for key, value in oc.items():
            errs += _check_cost(value, f"{prefix}.option_costs[{key}]", require_unit=False)

    code = dp.code
    if not isinstance(code, list) or not code:
        errs.append(f"{prefix}: code must be a non-empty list of lines")
    elif any(not isinstance(line, str) or not line.strip() for line in code):
        errs.append(f"{prefix}: code lines must be non-empty strings")

    viz = dp.viz
    if not isinstance(viz, dict) or not viz:
        errs.append(f"{prefix}: viz must be a non-empty dict")
        return errs

    for key in (
        "structure",
        "op",
        "n",
        "items",
        "pointers",
        "touched",
        "cost",
        "code",
        "outcomes",
    ):
        if key not in viz:
            errs.append(f"{prefix}.viz: missing '{key}'")

    if viz.get("structure") != structure:
        errs.append(f"{prefix}.viz.structure must match decision structure")
    if viz.get("op") != dp.operation:
        errs.append(f"{prefix}.viz.op must match decision operation")
    if viz.get("n") != dp.n:
        errs.append(f"{prefix}.viz.n must match decision n")

    items = viz.get("items")
    errs += _check_items(items, f"{prefix}.viz.items")
    if isinstance(items, list) and isinstance(touched, list):
        for idx in touched:
            if isinstance(idx, int) and (idx < 0 or idx >= len(items)):
                errs.append(
                    f"{prefix}: touched index {idx} outside viz items 0..{len(items)-1}"
                )
    errs += _check_pointers(viz.get("pointers"), f"{prefix}.viz.pointers")

    if viz.get("touched") != touched:
        errs.append(f"{prefix}.viz.touched must equal decision touched")
    if viz.get("cost") != dp.cost:
        errs.append(f"{prefix}.viz.cost must equal decision cost")
    if viz.get("code") != dp.code:
        errs.append(f"{prefix}.viz.code must equal decision code")

    outcomes = viz.get("outcomes")
    if not isinstance(outcomes, dict) or not outcomes:
        errs.append(f"{prefix}.viz.outcomes must be a non-empty dict")
    else:
        if set(outcomes) != set(option_keys):
            errs.append(
                f"{prefix}.viz.outcomes keys {sorted(outcomes)} != option keys {sorted(option_keys)}"
            )
        for key, outcome in outcomes.items():
            where = f"{prefix}.viz.outcomes[{key}]"
            if not isinstance(outcome, dict):
                errs.append(f"{where}: must be a dict")
                continue
            after = outcome.get("after")
            if not isinstance(after, dict) or not (
                "items" in after or "pointers" in after
            ):
                errs.append(f"{where}.after must include items and/or pointers")
            else:
                if "items" in after:
                    errs += _check_items(
                        after["items"],
                        f"{where}.after.items",
                        allow_empty=True,
                    )
                if "pointers" in after:
                    errs += _check_pointers(
                        after["pointers"], f"{where}.after.pointers"
                    )
            ops = outcome.get("ops")
            if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
                errs.append(f"{where}.ops must be a non-negative int")
            if not _o_label(outcome.get("cost")):
                errs.append(f"{where}.cost must look like 'O(1)' / 'O(n)'")

    return errs


def validate_case(case: Any) -> list[str]:
    """Return all problems for one Case (empty list means clean)."""
    case_id = getattr(case, "id", "?")
    errs: list[str] = []
    structure = getattr(case, "structure", "")
    if structure not in STRUCTURES:
        errs.append(
            f"{case_id}: case.structure {structure!r} not in {list(STRUCTURES)}"
        )
    try:
        decisions = case.all_decision_points()
    except Exception as exc:  # noqa: BLE001 - report fixture construction errors
        return errs + [f"{case_id}: all_decision_points() failed: {exc}"]
    if not decisions:
        errs.append(f"{case_id}: no decisions")
    for dp in decisions:
        errs += validate_decision(case_id, dp, structure if structure in STRUCTURES else "")
    return errs


def validate_cases(cases: Iterable[Any]) -> list[str]:
    errors: list[str] = []
    for case in cases:
        errors += validate_case(case)
    return errors


def _load_fixture(path: str) -> list[Any]:
    file_path = Path(path).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"fixture not found: {file_path}")
    spec = importlib.util.spec_from_file_location(
        f"dsds_fixture_{file_path.stem}", file_path
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load fixture {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    builder = getattr(module, "build", None) or getattr(module, "make_case", None)
    if builder is None:
        raise AttributeError(f"{file_path} must define build() or make_case()")
    result = builder()
    if isinstance(result, (list, tuple)):
        return list(result)
    return [result]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args:
            cases: list[Any] = []
            for path in args:
                cases.extend(_load_fixture(path))
        else:
            from dsds.cases import all_cases

            cases = all_cases()
    except Exception as exc:  # noqa: BLE001 - CLI should exit 1, not traceback
        print(f"audit: could not load cases: {exc}", file=sys.stderr)
        return 1

    errors: list[str] = []
    total_decisions = 0
    for case in cases:
        case_errors = validate_case(case)
        count = len(case.all_decision_points())
        total_decisions += count
        status = "OK" if not case_errors else "FAIL"
        print(f"{status}  {case.id}  structure={case.structure}  decisions={count}")
        for err in case_errors:
            print(f"      - {err}")
        errors.extend(case_errors)

    if errors:
        print(
            f"\nFAILED: {len(errors)} problem(s) across {len(cases)} case(s)",
            file=sys.stderr,
        )
        return 1
    print(
        f"\nOK: {len(cases)} case(s), {total_decisions} decision(s) — "
        "every decision has structure/operation/n/cost/touched/option_costs/code/viz"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
