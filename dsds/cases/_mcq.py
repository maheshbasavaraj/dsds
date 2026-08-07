"""Helpers for building scored MCQ options + stable option shuffle."""

from __future__ import annotations

import hashlib
import random

from dsds.models.case import ChoiceOption, DecisionPoint, ReflectionPrompt


def opt(key: str, text: str, score: int, feedback: str, tag: str = "") -> ChoiceOption:
    return ChoiceOption(key=key, text=text, score=score, feedback=feedback, tag=tag)


def decision(
    id: str,
    prompt: str,
    options: list[ChoiceOption],
    teaching_note: str = "",
    weight: float = 1.0,
) -> DecisionPoint:
    return DecisionPoint(
        id=id,
        prompt=prompt,
        options=options,
        teaching_note=teaching_note,
        weight=weight,
    )


def reflection(
    id: str,
    prompt: str,
    options: list[ChoiceOption],
    teaching_note: str = "",
) -> ReflectionPrompt:
    return ReflectionPrompt(
        decision=decision(id, prompt, options, teaching_note=teaching_note, weight=0.8)
    )


def _stable_seed(decision_id: str) -> int:
    """Stable seed so A/B/C/D layout is random-looking but fixed per decision."""
    h = hashlib.sha256(decision_id.encode("utf-8")).hexdigest()
    return int(h[:16], 16)


def shuffle_options(options: list[ChoiceOption], decision_id: str) -> list[ChoiceOption]:
    """
    Shuffle option *content* and re-label keys A, B, C, D.

    Same decision_id always gets the same layout (so grading stays consistent).
    Different decisions get different best-answer positions.
    """
    items = list(options)
    rng = random.Random(_stable_seed(decision_id))
    rng.shuffle(items)
    relabeled: list[ChoiceOption] = []
    for i, o in enumerate(items):
        relabeled.append(
            ChoiceOption(
                key=chr(ord("A") + i),
                text=o.text,
                score=o.score,
                feedback=o.feedback,
                tag=o.tag,
            )
        )
    return relabeled


def with_shuffled_options(dp: DecisionPoint) -> DecisionPoint:
    """Return a copy of the decision with shuffled, re-keyed options."""
    return DecisionPoint(
        id=dp.id,
        prompt=dp.prompt,
        options=shuffle_options(dp.options, dp.id),
        teaching_note=dp.teaching_note,
        weight=dp.weight,
    )
