"""Gold-standard case registry — progressive data structure track."""

from __future__ import annotations

from dsds.models.case import Case

from .ds_arrays import build as build_arrays
from .ds_linked_list import build as build_linked_list
from .ds_stack import build as build_stack
from .ds_queue import build as build_queue
from .ds_hashmap import build as build_hashmap
from .ds_heap import build as build_heap


# Order = curriculum order (easier → harder)
_BUILDERS = [
    build_arrays,
    build_linked_list,
    build_stack,
    build_queue,
    build_hashmap,
    build_heap,
]


def all_cases() -> list[Case]:
    return [b() for b in _BUILDERS]


def get_case(case_id: str) -> Case:
    for c in all_cases():
        if c.id == case_id:
            return c
    known = ", ".join(c.id for c in all_cases())
    raise KeyError(f"Unknown case '{case_id}'. Known: {known}")


def case_index() -> list[tuple[str, str, int, str]]:
    """id, title, difficulty, category"""
    return [
        (c.id, c.title, c.difficulty, c.decision_category.value)
        for c in all_cases()
    ]
