"""Case quality rubric — MCQ decision-simulator edition."""

from __future__ import annotations

from dataclasses import dataclass, field

from dsds.models.case import Case


@dataclass
class RubricScore:
    case_id: str
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for _, ok, _ in self.checks if ok)

    @property
    def total(self) -> int:
        return len(self.checks)

    @property
    def ok(self) -> bool:
        critical_ok = all(ok for name, ok, _ in self.checks if "[critical]" in name)
        return critical_ok and (self.passed / self.total >= 0.8 if self.total else False)

    def report(self) -> str:
        lines = [
            f"Rubric: {self.case_id}  {self.passed}/{self.total}  "
            f"{'PASS' if self.ok else 'FAIL'}"
        ]
        for name, ok, detail in self.checks:
            mark = "✓" if ok else "✗"
            lines.append(f"  {mark} {name}")
            if detail and not ok:
                lines.append(f"      → {detail}")
        return "\n".join(lines)


def evaluate_case(case: Case) -> RubricScore:
    score = RubricScore(case_id=case.id or "?")

    def check(name: str, ok: bool, detail: str = "") -> None:
        score.checks.append((name, ok, detail))

    struct_errs = case.validate_structure()
    check("[critical] Valid case structure", not struct_errs, "; ".join(struct_errs))

    check(
        "[critical] Realistic scenario (story + domain)",
        bool(case.story and case.real_world_domain and len(case.story) >= 80),
        "Need domain + story ≥ 80 chars",
    )
    check(
        "Focused learning objective",
        bool(case.learning_objective) and len(case.learning_objective) < 280,
    )
    check(
        "[critical] Progressive stages ≥3 each with MCQ",
        len(case.stages) >= 3 and all(s.decision is not None for s in case.stages),
        f"stages={len(case.stages)}",
    )
    check(
        "Stages force reconsideration",
        sum(1 for s in case.stages if s.forces_reconsideration_of) >= 1,
    )

    dps = []
    try:
        dps = case.all_decision_points()
    except Exception as e:
        check("[critical] Decision points loadable", False, str(e))
        return score

    check(
        "[critical] Enough scored decisions (≥6)",
        len(dps) >= 6,
        f"found {len(dps)}",
    )
    check(
        "[critical] Every decision has 3–4 options with a score-5 best",
        all(3 <= len(d.options) <= 4 and any(o.score == 5 for o in d.options) for d in dps),
    )
    check(
        "Every decision has a weaker option (score ≤2)",
        all(any(o.score <= 2 for o in d.options) for d in dps),
        "Need real distance / traps",
    )
    check(
        "All options have teaching feedback",
        all(all(len(o.feedback) >= 20 for o in d.options) for d in dps),
    )
    check(
        "Score spread uses more than binary right/wrong",
        any(any(o.score in (2, 3, 4) for o in d.options) for d in dps),
        "Include partial-credit options (2–4)",
    )
    check(
        "[critical] Multiple plausible candidates in debrief",
        len(case.candidates) >= 2 and any(c.is_strong_fit for c in case.candidates),
    )
    check(
        "Has trap candidate or misconception",
        any(c.is_common_trap for c in case.candidates)
        or len(case.common_misconceptions) >= 1,
    )
    check(
        "Trade-off discussion present",
        bool(case.tradeoff_discussion) and len(case.tradeoff_discussion) >= 80,
    )
    check(
        "Scored reflection present",
        len(case.reflection_questions) >= 1,
    )
    check(
        "Does not spoil structure in story/problem",
        not _spoils_structure(case.initial_problem + " " + case.story),
        "Initial text names a concrete DS too early",
    )
    check(
        "Hot-path operation present",
        any(o.latency_sensitive or o.frequency == "hot-path" for o in case.operations),
    )
    check(
        "Decision DNA with dominant dimension",
        case.dna is not None and len(case.dna.dominant_dimensions()) >= 1,
    )
    check(
        "Expected reasoning ≥3 steps",
        len(case.expected_reasoning) >= 3,
    )
    check(
        "Instructor notes present",
        bool(case.instructor_notes) and len(case.instructor_notes) >= 40,
    )
    check(
        "Setup + closing MCQs present",
        bool(case.setup_decisions) and bool(case.closing_decisions),
    )
    # Options should not all be structure-name quizzes in early setup
    if case.setup_decisions:
        early = " ".join(o.text for d in case.setup_decisions for o in d.options).lower()
        check(
            "Setup options focus on thinking not jargon dump",
            sum(1 for t in _SPOILER_TERMS if t in early) <= 3,
            "Too many DS names in setup choices",
        )

    return score


_SPOILER_TERMS = (
    "hashmap",
    "hash map",
    "hash table",
    "binary heap",
    "priority queue",
    "b-tree",
    "b+ tree",
    "red-black",
    "avl tree",
    "segment tree",
    "fenwick",
    "bloom filter",
    "adjacency list",
    "adjacency matrix",
    "linked list",
    "stack ",
    " queue",
    "deque",
    "trie",
    "graph node",
)


def _spoils_structure(text: str) -> bool:
    lower = text.lower()
    return any(t in lower for t in _SPOILER_TERMS)
