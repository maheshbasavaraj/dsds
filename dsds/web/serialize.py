"""Serialize cases for the student web client.

CRITICAL: never send scores, feedback, best-answers, or debrief
spoilers until the student has answered (or finished the case).

Option order is stably shuffled per decision so the best answer is not
always B/C.
"""

from __future__ import annotations

from typing import Any

from dsds.cases._mcq import with_shuffled_options
from dsds.models.case import Case, ChoiceOption, DecisionPoint
from dsds.models.taxonomy import COGNITIVE_LEVELS, CATEGORY_DESCRIPTIONS


def _options_public(options: list[ChoiceOption]) -> list[dict[str, str]]:
    return [{"key": o.key, "text": o.text} for o in options]


def _decision_public(dp: DecisionPoint) -> dict[str, Any]:
    shuffled = with_shuffled_options(dp)
    return {
        "id": shuffled.id,
        "prompt": shuffled.prompt,
        "options": _options_public(shuffled.options),
        "deep_dive": shuffled.deep_dive,
        "weight": shuffled.weight,
        # Visualizer / cost metadata (docs/DSDS_WAVE1.md section A).
        # Flat fields stay usable even when a legacy decision has no viz.
        "structure": shuffled.structure,
        "operation": shuffled.operation,
        "n": shuffled.n,
        "cost": shuffled.cost,
        "touched": shuffled.touched,
        "option_costs": shuffled.option_costs,
        "code": shuffled.code,
        "viz": shuffled.viz,
    }


def case_summary(case: Case) -> dict[str, Any]:
    return {
        "id": case.id,
        "title": case.title,
        "episode": case.episode,
        "difficulty": case.difficulty,
        "difficulty_label": COGNITIVE_LEVELS.get(case.difficulty, ""),
        "category": case.decision_category.value,
        "category_label": CATEGORY_DESCRIPTIONS.get(case.decision_category, ""),
        "domain": case.real_world_domain,
        "decision_count": len(case.all_decision_points()),
        "stage_count": len(case.stages),
        "max_score": case.max_weighted_score(),
        "blurb": (case.initial_problem or case.story)[:200].rstrip()
        + ("…" if len(case.initial_problem or case.story) > 200 else ""),
    }


def case_playable(case: Case) -> dict[str, Any]:
    """Full case for play — answers stripped; options shuffled."""
    return {
        "id": case.id,
        "title": case.title,
        "episode": case.episode,
        "learning_objective_hidden": True,
        "objectives": case.objectives,
        "difficulty": case.difficulty,
        "difficulty_label": COGNITIVE_LEVELS.get(case.difficulty, ""),
        "category": case.decision_category.value,
        "domain": case.real_world_domain,
        "story": case.story,
        "initial_problem": case.initial_problem,
        "data_description": case.data_description,
        "operations": [
            {
                "name": o.name,
                "description": o.description,
                "frequency": o.frequency,
                "latency_sensitive": o.latency_sensitive,
            }
            for o in case.operations
        ],
        "setup_decisions": [_decision_public(d) for d in case.setup_decisions],
        "stages": [
            {
                "stage": s.stage,
                "title": s.title,
                "narrative": s.narrative,
                "constraint": s.constraint,
                "scale_hint": s.scale_hint,
                "forces_reconsideration_of": s.forces_reconsideration_of,
                "decision": _decision_public(s.decision),
            }
            for s in case.stages
        ],
        "closing_decisions": [_decision_public(d) for d in case.closing_decisions],
        "reflection_questions": [
            _decision_public(r.decision) for r in case.reflection_questions
        ],
        "decision_order": [d.id for d in case.all_decision_points()],
        "max_score": case.max_weighted_score(),
        "has_implementation": bool(case.algorithm_sketch or case.code_sketch),
    }


def _find_decision(case: Case, decision_id: str) -> DecisionPoint:
    for dp in case.all_decision_points():
        if dp.id == decision_id:
            # Grade against shuffled keys so client keys match
            return with_shuffled_options(dp)
    raise ValueError(f"Unknown decision_id: {decision_id}")


def grade_choice(case: Case, decision_id: str, choice_key: str) -> dict[str, Any]:
    """Grade one answer; return feedback + best if not perfect."""
    dp = _find_decision(case, decision_id)
    try:
        chosen = dp.option_by_key(choice_key)
    except KeyError as e:
        raise ValueError(f"Invalid choice '{choice_key}' for {decision_id}") from e

    best = dp.best()
    stage_meta = _stage_meta(case, decision_id)

    result: dict[str, Any] = {
        "decision_id": dp.id,
        "prompt": dp.prompt,
        "chosen_key": chosen.key,
        "chosen_text": chosen.text,
        "score": chosen.score,
        "weight": dp.weight,
        "weighted": chosen.score * dp.weight,
        "max_weighted": 5 * dp.weight,
        "feedback": chosen.feedback,
        "tag": chosen.tag,
        "is_best": chosen.score >= 5,
        "teaching_note": dp.teaching_note,
        "deep_dive": dp.deep_dive,
        "best_key": best.key,
        "best_text": best.text,
        # Kept for older clients (only sent when the pick was not perfect) …
        "best_feedback": best.feedback if chosen.score < 5 else "",
        # … while best_rationale is ALWAYS present so the UI can show the
        # highest-scoring option's reasoning after every answer.
        "best_rationale": best.feedback,
        # Visualizer / cost metadata for the answered decision (shuffled keys).
        "structure": dp.structure,
        "operation": dp.operation,
        "n": dp.n,
        "cost": dp.cost,
        "touched": dp.touched,
        "option_costs": dp.option_costs,
        "code": dp.code,
        "viz": dp.viz,
    }
    if stage_meta:
        result["stage"] = stage_meta["stage"]
        result["best_path_summary"] = stage_meta.get("best_path_summary", "")
    return result


def resume_payload(
    case: Case,
    answers: list[dict[str, str]],
    *,
    step_index: int = 0,
    stage: int | None = None,
) -> dict[str, Any]:
    """Validate raw answers against the case and return the graded resume state.

    Raises ValueError for an unknown decision id or choice key. When every
    decision in the case is answered the full graded report is embedded so a
    reload after the last answer can rebuild the score screen.
    """
    by_id: dict[str, str] = {}
    for a in answers:
        by_id[a["decision_id"]] = a["choice_key"]

    graded: list[dict[str, Any]] = []
    for decision_id, choice_key in by_id.items():
        g = grade_choice(case, decision_id, choice_key)
        graded.append(
            {"decision_id": decision_id, "choice_key": g["chosen_key"], "grade": g}
        )

    report = None
    if by_id and len(by_id) == len(case.all_decision_points()):
        report = grade_session(
            case,
            [{"decision_id": d, "choice_key": k} for d, k in by_id.items()],
        )

    return {
        "case_id": case.id,
        "answers": graded,
        "step_index": max(0, int(step_index or 0)),
        "stage": stage,
        "report": report,
    }


def grade_session(case: Case, answers: list[dict[str, str]]) -> dict[str, Any]:
    by_id = {a["decision_id"]: a["choice_key"] for a in answers}
    ordered = case.all_decision_points()
    missing = [d.id for d in ordered if d.id not in by_id]
    if missing:
        raise ValueError(f"Missing answers for: {', '.join(missing)}")

    records = []
    earned = 0.0
    maximum = 0.0
    for dp in ordered:
        g = grade_choice(case, dp.id, by_id[dp.id])
        records.append(g)
        earned += g["weighted"]
        maximum += g["max_weighted"]

    percent = 100.0 * earned / maximum if maximum else 0.0
    avg = sum(r["score"] for r in records) / len(records) if records else 0.0

    return {
        "case_id": case.id,
        "title": case.title,
        "earned": round(earned, 2),
        "maximum": round(maximum, 2),
        "percent": round(percent, 1),
        "average_closeness": round(avg, 2),
        "band": _band(percent),
        "answers": records,
        "weak": [
            {
                "decision_id": r["decision_id"],
                "score": r["score"],
                "prompt": r["prompt"],
                "feedback": r["feedback"],
            }
            for r in records
            if r["score"] <= 2
        ],
        "debrief": _debrief(case),
    }


def _band(percent: float) -> str:
    if percent >= 90:
        return "Excellent reasoning"
    if percent >= 75:
        return "Strong — minor gaps"
    if percent >= 60:
        return "Developing — review feedback"
    if percent >= 40:
        return "Shaky — re-run and compare choices"
    return "Needs rebuild of fundamentals"


def _debrief(case: Case) -> dict[str, Any]:
    return {
        "learning_objective": case.learning_objective,
        "objectives": case.objectives,
        "category": case.decision_category.value,
        "category_label": CATEGORY_DESCRIPTIONS.get(case.decision_category, ""),
        "expected_reasoning": case.expected_reasoning,
        "tradeoff_discussion": case.tradeoff_discussion,
        "candidates": [
            {
                "name": c.name,
                "when_it_fits": c.when_it_fits,
                "when_it_fails": c.when_it_fails,
                "complexity_notes": c.complexity_notes,
                "is_strong_fit": c.is_strong_fit,
                "is_common_trap": c.is_common_trap,
            }
            for c in case.candidates
        ],
        "misconceptions": [
            {
                "belief": m.belief,
                "why_tempting": m.why_tempting,
                "why_wrong": m.why_wrong,
                "better_framing": m.better_framing,
            }
            for m in case.common_misconceptions
        ],
        "instructor_notes": case.instructor_notes,
        "extension_challenge": case.extension_challenge,
        "algorithm_sketch": case.algorithm_sketch,
        "code_sketch": case.code_sketch,
    }


def _stage_meta(case: Case, decision_id: str) -> dict[str, Any] | None:
    for s in case.stages:
        if s.decision.id == decision_id:
            return {
                "stage": s.stage,
                "best_path_summary": s.best_path_summary,
            }
    return None
