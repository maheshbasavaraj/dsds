"""Helpers for building scored MCQ options + stable option shuffle."""

from __future__ import annotations

import copy
import hashlib
import random
from typing import Any

from dsds.cases.deep_dives import DEEP_DIVES
from dsds.models.case import ChoiceOption, DecisionPoint, ReflectionPrompt


def opt(key: str, text: str, score: int, feedback: str, tag: str = "") -> ChoiceOption:
    return ChoiceOption(key=key, text=text, score=score, feedback=feedback, tag=tag)


def decision(
    id: str,
    prompt: str,
    options: list[ChoiceOption],
    teaching_note: str = "",
    weight: float = 1.0,
    deep_dive: str = "",
    **viz_fields: Any,
) -> DecisionPoint:
    """Build a decision.

    ``**viz_fields`` accepts the optional visualizer/cost metadata
    (structure, operation, n, cost, touched, option_costs, code, viz) so case
    files can pass a builder dict with ``**fields``.

    A missing ``deep_dive`` is filled from ``DEEP_DIVES`` by decision id (#64).
    """
    return DecisionPoint(
        id=id,
        prompt=prompt,
        options=options,
        teaching_note=teaching_note,
        deep_dive=deep_dive or DEEP_DIVES.get(id, ""),
        weight=weight,
        **viz_fields,
    )


def reflection(
    id: str,
    prompt: str,
    options: list[ChoiceOption],
    teaching_note: str = "",
    **viz_fields: Any,
) -> ReflectionPrompt:
    return ReflectionPrompt(
        decision=decision(
            id,
            prompt,
            options,
            teaching_note=teaching_note,
            weight=0.8,
            **viz_fields,
        )
    )


def _stable_seed(decision_id: str) -> int:
    """Stable seed so A/B/C/D layout is random-looking but fixed per decision."""
    h = hashlib.sha256(decision_id.encode("utf-8")).hexdigest()
    return int(h[:16], 16)


def _shuffle_with_map(
    options: list[ChoiceOption], decision_id: str
) -> tuple[list[ChoiceOption], dict[str, str]]:
    """Shuffle option content, re-label keys, and return old->new key map."""
    items = list(options)
    rng = random.Random(_stable_seed(decision_id))
    rng.shuffle(items)
    relabeled: list[ChoiceOption] = []
    key_map: dict[str, str] = {}
    for i, o in enumerate(items):
        new_key = chr(ord("A") + i)
        key_map[o.key] = new_key
        relabeled.append(
            ChoiceOption(
                key=new_key,
                text=o.text,
                score=o.score,
                feedback=o.feedback,
                tag=o.tag,
            )
        )
    return relabeled, key_map


def shuffle_options(options: list[ChoiceOption], decision_id: str) -> list[ChoiceOption]:
    """
    Shuffle option *content* and re-label keys A, B, C, D.

    Same decision_id always gets the same layout (so grading stays consistent).
    Different decisions get different best-answer positions.
    """
    relabeled, _ = _shuffle_with_map(options, decision_id)
    return relabeled


def _remap_outcomes(viz: dict[str, Any], key_map: dict[str, str]) -> dict[str, Any]:
    if not viz:
        return {}
    copied = copy.deepcopy(viz)
    outcomes = copied.get("outcomes")
    if isinstance(outcomes, dict) and outcomes:
        copied["outcomes"] = {
            key_map.get(k, k): v for k, v in outcomes.items()
        }
    return copied


def with_shuffled_options(dp: DecisionPoint) -> DecisionPoint:
    """Return a copy of the decision with shuffled, re-keyed options.

    Option-keyed metadata (``option_costs`` and ``viz.outcomes``) is remapped
    with the same old->new key map so badges and animations stay attached to
    the option the student actually sees.
    """
    relabeled, key_map = _shuffle_with_map(dp.options, dp.id)
    option_costs = {
        key_map.get(k, k): copy.deepcopy(v)
        for k, v in (dp.option_costs or {}).items()
    }
    viz = _remap_outcomes(dp.viz or {}, key_map)
    return DecisionPoint(
        id=dp.id,
        prompt=dp.prompt,
        options=relabeled,
        teaching_note=dp.teaching_note,
        deep_dive=dp.deep_dive,
        weight=dp.weight,
        structure=dp.structure,
        operation=dp.operation,
        n=dp.n,
        cost=copy.deepcopy(dp.cost) if dp.cost else {},
        touched=list(dp.touched or []),
        option_costs=option_costs,
        code=list(dp.code or []),
        viz=viz,
    )
