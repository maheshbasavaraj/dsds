"""Visualizer metadata builders for DSDS cases (wave 1: items 91 + 92).

Contract: ``docs/DSDS_WAVE1.md`` section A.  Every decision carries the flat
fields ``structure`` / ``operation`` / ``n`` / ``cost`` / ``touched`` /
``option_costs`` / ``code`` plus a ``viz`` object ready for
``window.DSDSViz.render(vizSpec)`` / ``inst.play(vizSpec, key)``.

Each structure has a builder that supplies sensible default ``pointers``
(``size``, ``top``, ``front`` / ``rear``, ``head`` / ``tail``, ``bucket``,
``root``) and fills an outcome for *every* option from ``option_costs`` when
the caller only hand-authors the interesting after-states.

Case files call :func:`apply_viz` with a mapping ``decision id -> fields``.
The import of this module from case files is deliberately lazy (inside
``build()``) because ``dsds.web.__init__`` imports the FastAPI app, which
imports the case registry.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping, Sequence

STRUCTURES = ("array", "linked_list", "stack", "queue", "hashmap", "heap")
MAX_ITEM_LEN = 6
VIZ_FIELDS = (
    "structure",
    "operation",
    "n",
    "cost",
    "touched",
    "option_costs",
    "code",
    "viz",
)


# --------------------------------------------------------------------- helpers
def cost(label: str, ops: int, unit: str = "ops") -> dict[str, Any]:
    """Build a cost badge dict (``label`` like O(n), live ``ops``, ``unit``)."""
    return {"label": str(label), "ops": int(ops), "unit": str(unit)}


def option_costs(**kw: Any) -> dict[str, dict[str, Any]]:
    """Shorthand for per-option cost badges.

    Accepts either ``A=("O(1)", 1)`` or ``A={"label": "O(1)", "ops": 1}``.
    """
    out: dict[str, dict[str, Any]] = {}
    for key, value in kw.items():
        k = str(key).strip().upper()
        if isinstance(value, Mapping):
            item = {"label": str(value.get("label", "")), "ops": int(value.get("ops", 0))}
            if "unit" in value:
                item["unit"] = str(value["unit"])
        else:
            label, ops = value
            item = {"label": str(label), "ops": int(ops)}
        _check_o_label(item["label"], f"option_costs[{k}].label")
        if item["ops"] < 0:
            raise ValueError(f"option_costs[{k}].ops must be >= 0")
        out[k] = item
    return out


def _check_o_label(label: Any, where: str) -> str:
    if not isinstance(label, str) or not label.startswith("O(") or not label.endswith(")"):
        raise ValueError(f"{where} must look like 'O(1)' / 'O(n)', got {label!r}")
    return label


def _clean_items(items: Iterable[Any], *, allow_empty: bool = False, what: str = "items") -> list[str]:
    cleaned: list[str] = []
    for raw in items:
        s = str(raw)
        if not s:
            raise ValueError(f"{what}: empty item label")
        if len(s) > MAX_ITEM_LEN:
            raise ValueError(
                f"{what}: item {s!r} is {len(s)} chars (max {MAX_ITEM_LEN})"
            )
        cleaned.append(s)
    if not cleaned and not allow_empty:
        raise ValueError(f"{what}: need at least one item")
    return cleaned


def _validate_pointers(pointers: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pointers.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"pointer key must be a non-empty string, got {key!r}")
        if not isinstance(value, (int, str)) or isinstance(value, bool):
            raise ValueError(
                f"pointer {key!r} must be an int or string, got {value!r}"
            )
        out[key] = value
    return out


def _validate_touched(touched: Iterable[Any] | None, size: int) -> list[int]:
    out: list[int] = []
    for raw in touched or []:
        if not isinstance(raw, int) or isinstance(raw, bool):
            raise ValueError(f"touched index must be int, got {raw!r}")
        if raw < 0 or raw >= size:
            raise ValueError(
                f"touched index {raw} outside items range 0..{size - 1}"
            )
        out.append(raw)
    return out


def _normalize_cost(cost_value: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(cost_value, Mapping):
        raise ValueError("cost must be a dict {label, ops, unit}")
    label = _check_o_label(cost_value.get("label"), "cost.label")
    ops = cost_value.get("ops", 0)
    if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
        raise ValueError(f"cost.ops must be a non-negative int, got {ops!r}")
    unit = cost_value.get("unit", "ops")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError(f"cost.unit must be a non-empty string, got {unit!r}")
    return {"label": label, "ops": ops, "unit": unit}


def _normalize_code(code_value: Iterable[Any] | None) -> list[str]:
    if code_value is None:
        raise ValueError("code is required (list of pseudo-code lines)")
    lines = [str(line) for line in code_value]
    if not lines or any(not line.strip() for line in lines):
        raise ValueError("code must contain at least one non-empty line")
    return lines


def _normalize_option_costs(oc_value: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not isinstance(oc_value, Mapping) or not oc_value:
        raise ValueError("option_costs is required (one entry per option key)")
    out: dict[str, dict[str, Any]] = {}
    for raw_key, raw_val in oc_value.items():
        key = str(raw_key).strip().upper()
        if not isinstance(raw_val, Mapping):
            raise ValueError(f"option_costs[{key}] must be a dict")
        label = _check_o_label(raw_val.get("label"), f"option_costs[{key}].label")
        ops = raw_val.get("ops", 0)
        if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
            raise ValueError(f"option_costs[{key}].ops must be a non-negative int")
        item: dict[str, Any] = {"label": label, "ops": ops}
        if "unit" in raw_val:
            item["unit"] = str(raw_val["unit"])
        out[key] = item
    return out


def _default_pointers(structure: str, items: Sequence[str]) -> dict[str, Any]:
    size = len(items)
    if structure == "array":
        return {"size": size}
    if structure == "linked_list":
        return {"head": 0 if size else -1, "tail": size - 1, "size": size}
    if structure == "stack":
        return {"top": size - 1, "size": size}
    if structure == "queue":
        return {"front": 0, "rear": size - 1, "size": size}
    if structure == "hashmap":
        return {"bucket": 0, "size": size}
    if structure == "heap":
        return {"root": 0, "size": size}
    raise ValueError(f"unknown structure {structure!r}; expected one of {STRUCTURES}")


def _normalize_outcomes(
    structure: str,
    oc: Mapping[str, Mapping[str, Any]],
    outcomes: Mapping[str, Any] | None,
    items: Sequence[str],
    pointers: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    provided_map = dict(outcomes or {})
    unknown = [k for k in provided_map if k not in oc]
    if unknown:
        raise ValueError(f"outcomes keys {unknown} are not option keys {list(oc)}")
    out: dict[str, dict[str, Any]] = {}
    for key, oc_val in oc.items():
        provided = provided_map.get(key, {})
        if not isinstance(provided, Mapping):
            raise ValueError(f"outcomes[{key}] must be a dict")
        ops = provided.get("ops", oc_val.get("ops", 0))
        if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
            raise ValueError(f"outcomes[{key}].ops must be a non-negative int")
        label = provided.get("cost", oc_val.get("label", ""))
        _check_o_label(label, f"outcomes[{key}].cost")
        if "after" in provided:
            after_provided = provided["after"] or {}
            after_items = after_provided.get("items", items)
            if "pointers" in after_provided:
                after_pointers = {
                    **pointers,
                    **_validate_pointers(after_provided["pointers"]),
                }
            elif list(after_items) != list(items):
                after_pointers = _default_pointers(structure, list(after_items))
            else:
                after_pointers = dict(pointers)
        else:
            after_items = provided.get("items", items)
            if "pointers" in provided:
                after_pointers = {
                    **pointers,
                    **_validate_pointers(provided["pointers"]),
                }
            elif list(after_items) != list(items):
                after_pointers = _default_pointers(structure, list(after_items))
            else:
                after_pointers = dict(pointers)
        out[key] = {
            "after": {
                "items": _clean_items(
                    after_items,
                    allow_empty=True,
                    what=f"outcomes[{key}].after.items",
                ),
                "pointers": after_pointers,
            },
            "ops": ops,
            "cost": label,
        }
    return out


# ------------------------------------------------------------------ public API
def spec(
    structure: str,
    operation: str,
    n: int,
    items: Sequence[Any],
    *,
    pointers: Mapping[str, Any] | None = None,
    touched: Iterable[Any] | None = None,
    cost: Mapping[str, Any] | None = None,
    code: Iterable[Any] | None = None,
    outcomes: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build and validate a raw ``viz`` spec dict (used for hand-authored specs)."""
    if structure not in STRUCTURES:
        raise ValueError(f"structure must be one of {STRUCTURES}, got {structure!r}")
    if not isinstance(operation, str) or not operation.strip():
        raise ValueError("operation must be a non-empty string")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError(f"n must be a non-negative int, got {n!r}")
    clean = _clean_items(items)
    base_pointers = _validate_pointers(
        {**_default_pointers(structure, clean), **dict(pointers or {})}
    )
    touched_l = _validate_touched(touched, len(clean))
    cost_d = _normalize_cost(cost)
    code_l = _normalize_code(code)
    outcomes_d: dict[str, dict[str, Any]] = {}
    for key, val in (outcomes or {}).items():
        if not isinstance(val, Mapping):
            raise ValueError(f"outcomes[{key}] must be a dict")
        after = val.get("after") or {}
        after_items = _clean_items(
            after.get("items", clean),
            allow_empty=True,
            what=f"outcomes[{key}].after.items",
        )
        after_pointers = _validate_pointers(after.get("pointers", base_pointers))
        ops = val.get("ops", 0)
        if not isinstance(ops, int) or isinstance(ops, bool) or ops < 0:
            raise ValueError(f"outcomes[{key}].ops must be a non-negative int")
        outcomes_d[str(key)] = {
            "after": {"items": after_items, "pointers": after_pointers},
            "ops": ops,
            "cost": _check_o_label(val.get("cost"), f"outcomes[{key}].cost"),
        }
    return {
        "structure": structure,
        "op": operation,
        "n": n,
        "items": clean,
        "pointers": base_pointers,
        "touched": touched_l,
        "cost": cost_d,
        "code": code_l,
        "outcomes": outcomes_d,
    }


def _fields(
    structure: str,
    operation: str,
    n: int,
    items: Sequence[Any],
    *,
    cost: Mapping[str, Any],
    touched: Iterable[Any] | None = None,
    option_costs: Mapping[str, Any] | None = None,
    code: Iterable[Any] | None = None,
    pointers: Mapping[str, Any] | None = None,
    outcomes: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if structure not in STRUCTURES:
        raise ValueError(f"structure must be one of {STRUCTURES}, got {structure!r}")
    if not isinstance(operation, str) or not operation.strip():
        raise ValueError("operation must be a non-empty string")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError(f"n must be a non-negative int, got {n!r}")
    clean = _clean_items(items)
    base_pointers = _validate_pointers(
        {**_default_pointers(structure, clean), **dict(pointers or {})}
    )
    touched_l = _validate_touched(touched, len(clean))
    cost_d = _normalize_cost(cost)
    code_l = _normalize_code(code)
    oc = _normalize_option_costs(option_costs)
    outcomes_d = _normalize_outcomes(structure, oc, outcomes, clean, base_pointers)
    viz = {
        "structure": structure,
        "op": operation,
        "n": n,
        "items": list(clean),
        "pointers": dict(base_pointers),
        "touched": list(touched_l),
        "cost": dict(cost_d),
        "code": list(code_l),
        "outcomes": outcomes_d,
    }
    return {
        "structure": structure,
        "operation": operation,
        "n": n,
        "cost": dict(cost_d),
        "touched": list(touched_l),
        "option_costs": {k: dict(v) for k, v in oc.items()},
        "code": list(code_l),
        "viz": viz,
    }


def array_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for an array/list (default pointer: ``size``)."""
    return _fields("array", operation, n, items, **kw)


def linked_list_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for a singly linked list (``head`` / ``tail`` / ``size``)."""
    return _fields("linked_list", operation, n, items, **kw)


def stack_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for a stack (``top`` / ``size``)."""
    return _fields("stack", operation, n, items, **kw)


def queue_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for a queue (``front`` / ``rear`` / ``size``)."""
    return _fields("queue", operation, n, items, **kw)


def hashmap_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for a hash map (``bucket`` / ``size``)."""
    return _fields("hashmap", operation, n, items, **kw)


def heap_fields(operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Decision viz fields for a binary heap (``root`` / ``size``)."""
    return _fields("heap", operation, n, items, **kw)


BUILDERS: dict[str, Callable[..., dict[str, Any]]] = {
    "array": array_fields,
    "linked_list": linked_list_fields,
    "stack": stack_fields,
    "queue": queue_fields,
    "hashmap": hashmap_fields,
    "heap": heap_fields,
}


def build_fields(structure: str, operation: str, n: int, items: Sequence[Any], **kw: Any) -> dict[str, Any]:
    """Dispatch to the per-structure builder."""
    try:
        builder = BUILDERS[structure]
    except KeyError as e:
        raise ValueError(f"unknown structure {structure!r}; expected one of {STRUCTURES}") from e
    return builder(operation, n, items, **kw)


def apply_viz(case: Any, specs: Mapping[str, Mapping[str, Any]]) -> Any:
    """Attach per-decision visualizer metadata to a built ``Case``.

    Requires an entry for every decision (including reflections) and rejects
    unknown ids or mixed structures so authoring mistakes fail loudly.
    """
    decisions = {dp.id: dp for dp in case.all_decision_points()}
    missing = [did for did in decisions if did not in specs]
    extra = [did for did in specs if did not in decisions]
    if missing:
        raise ValueError(f"{case.id}: missing viz specs for {missing}")
    if extra:
        raise ValueError(f"{case.id}: viz specs for unknown decisions {extra}")
    structures: set[str] = set()
    for did, dp in decisions.items():
        fields = specs[did]
        missing_fields = [f for f in VIZ_FIELDS if f not in fields]
        if missing_fields:
            raise ValueError(f"{case.id}/{did}: viz fields missing {missing_fields}")
        for name in VIZ_FIELDS:
            setattr(dp, name, fields[name])
        structures.add(str(fields["structure"]))
    if len(structures) != 1:
        raise ValueError(f"{case.id}: decisions use mixed structures {sorted(structures)}")
    structure = next(iter(structures))
    if case.structure and case.structure != structure:
        raise ValueError(
            f"{case.id}: case.structure={case.structure!r} but decisions use {structure!r}"
        )
    case.structure = structure
    return case
