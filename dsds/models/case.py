"""Case Design Grammar — scored decision-simulation units.

Every learning beat is a multiple-choice DecisionPoint:
  - 3–4 options
  - each option scored 1–5 (how close to the best engineering judgment)
  - immediate feedback that teaches why

Students learn by choosing under progressive constraints, not free-text guessing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .dna import DecisionDNA
from .taxonomy import DecisionCategory


@dataclass
class Operation:
    """An operation the system must support."""

    name: str
    description: str
    frequency: str = "common"  # rare | common | hot-path
    latency_sensitive: bool = False


@dataclass
class ChoiceOption:
    """One selectable answer. score is closeness to best judgment (1–5)."""

    key: str  # "A", "B", "C", "D"
    text: str
    score: int  # 1 = far/wrong trap, 5 = best reasoning for this stage
    feedback: str  # shown immediately after selection
    # optional tag for analytics: trap | partial | best | overkill | premature
    tag: str = ""

    def __post_init__(self) -> None:
        if not (1 <= self.score <= 5):
            raise ValueError(f"score must be 1–5, got {self.score}")
        self.key = self.key.strip().upper()


@dataclass
class DecisionPoint:
    """A scored multiple-choice beat inside the learning pipeline."""

    id: str
    prompt: str
    options: list[ChoiceOption]
    # Why the best option wins (shown after answer, reinforces thinking)
    teaching_note: str = ""
    # Short real-world example shown behind "Go deeper" after answering (#64).
    deep_dive: str = ""
    # Weight in the overall case score (default equal)
    weight: float = 1.0
    # --- Visualizer / cost metadata (DSDS wave 1, items 91 + 92) ---
    # All optional with backwards-compatible defaults so older cases and
    # fixtures still construct cleanly.  See docs/DSDS_WAVE1.md section A.
    structure: str = ""  # array | linked_list | stack | queue | hashmap | heap
    operation: str = ""  # e.g. "insert at index 2"
    n: int = 0  # logical size of the structure for this decision
    cost: dict[str, Any] = field(default_factory=dict)  # {label, ops, unit}
    touched: list[int] = field(default_factory=list)  # item indices in focus
    option_costs: dict[str, dict[str, Any]] = field(
        default_factory=dict
    )  # option key -> {label, ops}
    code: list[str] = field(default_factory=list)  # 2-3 pseudo-code lines
    viz: dict[str, Any] = field(default_factory=dict)  # state + outcomes

    def __post_init__(self) -> None:
        if len(self.options) < 3:
            raise ValueError(f"DecisionPoint {self.id}: need ≥3 options")
        if len(self.options) > 4:
            raise ValueError(f"DecisionPoint {self.id}: at most 4 options")
        keys = [o.key for o in self.options]
        if len(keys) != len(set(keys)):
            raise ValueError(f"DecisionPoint {self.id}: duplicate option keys")
        if max(o.score for o in self.options) < 5:
            raise ValueError(
                f"DecisionPoint {self.id}: at least one option must score 5 (best)"
            )
        if min(o.score for o in self.options) > 2:
            # encourage real traps / distance
            pass

    def option_by_key(self, key: str) -> ChoiceOption:
        k = key.strip().upper()
        for o in self.options:
            if o.key == k:
                return o
        raise KeyError(f"No option '{key}' in {self.id}")

    def best(self) -> ChoiceOption:
        return max(self.options, key=lambda o: o.score)

    def max_score(self) -> int:
        return 5  # scale is always 1–5; best is 5


@dataclass
class ConstraintStage:
    """One stage in progressive constraint evolution + its decision MCQ."""

    stage: int
    title: str
    narrative: str
    constraint: str
    decision: DecisionPoint  # the scored choice for this stage
    scale_hint: str = ""
    forces_reconsideration_of: str = ""
    # Carry-forward: what design the "best path" has adopted by end of stage
    best_path_summary: str = ""


@dataclass
class CandidateStructure:
    """A plausible data structure — good, okay, or trap (debrief only)."""

    name: str
    when_it_fits: str
    when_it_fails: str
    complexity_notes: str = ""
    is_strong_fit: bool = False
    is_common_trap: bool = False


@dataclass
class Misconception:
    belief: str
    why_tempting: str
    why_wrong: str
    better_framing: str


@dataclass
class ReflectionPrompt:
    """Reflection is also MCQ so it can be scored."""

    decision: DecisionPoint


@dataclass
class Case:
    """Full Case Design Grammar instance — MCQ decision simulator."""

    id: str
    title: str
    learning_objective: str
    difficulty: int  # 1–7 cognitive level
    decision_category: DecisionCategory
    secondary_categories: list[DecisionCategory] = field(default_factory=list)
    real_world_domain: str = ""
    # Primary visualizer structure for every decision in this case.
    structure: str = ""
    # 2–3 short "what you'll learn" bullets shown before the first decision (#61).
    objectives: list[str] = field(default_factory=list)

    story: str = ""
    initial_problem: str = ""
    data_description: str = ""
    operations: list[Operation] = field(default_factory=list)

    # Opening decision beats (before progressive stages)
    setup_decisions: list[DecisionPoint] = field(default_factory=list)

    # Progressive constraints — each has a DecisionPoint
    stages: list[ConstraintStage] = field(default_factory=list)

    # Closing decision beats (trade-off / final choose / algorithm idea)
    closing_decisions: list[DecisionPoint] = field(default_factory=list)

    expected_reasoning: list[str] = field(default_factory=list)
    common_misconceptions: list[Misconception] = field(default_factory=list)
    candidates: list[CandidateStructure] = field(default_factory=list)
    tradeoff_discussion: str = ""
    reflection_questions: list[ReflectionPrompt] = field(default_factory=list)

    instructor_notes: str = ""
    extension_challenge: str = ""
    dna: Optional[DecisionDNA] = None

    algorithm_sketch: str = ""
    code_sketch: str = ""
    episode: str = ""

    def all_decision_points(self) -> list[DecisionPoint]:
        pts: list[DecisionPoint] = list(self.setup_decisions)
        for s in self.stages:
            pts.append(s.decision)
        pts.extend(self.closing_decisions)
        for r in self.reflection_questions:
            pts.append(r.decision)
        return pts

    def strong_candidates(self) -> list[CandidateStructure]:
        return [c for c in self.candidates if c.is_strong_fit]

    def traps(self) -> list[CandidateStructure]:
        return [c for c in self.candidates if c.is_common_trap]

    def max_weighted_score(self) -> float:
        return sum(dp.max_score() * dp.weight for dp in self.all_decision_points())

    def validate_structure(self) -> list[str]:
        errors: list[str] = []
        if not self.id:
            errors.append("missing id")
        if not self.learning_objective:
            errors.append("missing learning_objective")
        if not (2 <= len([o for o in self.objectives if o.strip()]) <= 3):
            errors.append("need 2–3 objectives shown before the first decision")
        if not (1 <= self.difficulty <= 7):
            errors.append(f"difficulty must be 1–7, got {self.difficulty}")
        if not self.story and not self.initial_problem:
            errors.append("need story or initial_problem")
        if len(self.stages) < 2:
            errors.append("need at least 2 progressive constraint stages")
        if len(self.candidates) < 2:
            errors.append("need at least 2 candidate structures")
        if not any(c.is_strong_fit for c in self.candidates):
            errors.append("at least one candidate must be is_strong_fit=True")
        if not self.operations:
            errors.append("need at least one operation")
        if not self.expected_reasoning:
            errors.append("need expected_reasoning bullets")
        if not self.common_misconceptions:
            errors.append("need at least one misconception")
        if self.dna is None:
            errors.append("missing Decision DNA")

        stages_nums = [s.stage for s in self.stages]
        if stages_nums != sorted(stages_nums):
            errors.append("stages must be in ascending stage order")

        # Every decision must be valid MCQ
        try:
            dps = self.all_decision_points()
        except ValueError as e:
            errors.append(str(e))
            return errors

        if len(dps) < 5:
            errors.append(f"need ≥5 decision points total, found {len(dps)}")

        seen_ids: set[str] = set()
        for dp in dps:
            if dp.id in seen_ids:
                errors.append(f"duplicate decision id: {dp.id}")
            seen_ids.add(dp.id)
            if len(dp.options) < 3:
                errors.append(f"{dp.id}: need ≥3 options")
            scores = [o.score for o in dp.options]
            if 5 not in scores:
                errors.append(f"{dp.id}: need a score-5 best option")
            # at least one non-best so distance exists
            if all(s >= 4 for s in scores):
                errors.append(f"{dp.id}: options too clustered — need weaker choices")
            for o in dp.options:
                if not o.feedback or len(o.feedback) < 20:
                    errors.append(f"{dp.id}/{o.key}: feedback too short")

        if not self.setup_decisions:
            errors.append("need setup_decisions (data/ops thinking MCQs)")
        if not self.closing_decisions:
            errors.append("need closing_decisions (final design MCQ)")
        if not self.reflection_questions:
            errors.append("need reflection_questions (scored)")

        return errors
