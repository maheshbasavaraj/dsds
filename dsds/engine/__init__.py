"""Scored multiple-choice case runner.

Every decision beat:
  1. Show scenario context
  2. Present 3–4 options (A–D)
  3. Student picks one
  4. Immediate score (1–5) + feedback
  5. Reveal best option if they didn't pick it
  6. Accumulate weighted score → final report
"""

from __future__ import annotations

import random
import sys
import textwrap
from dataclasses import dataclass, field
from typing import Callable, Optional, TextIO

from dsds.models.case import Case, ChoiceOption, ConstraintStage, DecisionPoint
from dsds.models.taxonomy import COGNITIVE_LEVELS, CATEGORY_DESCRIPTIONS
from dsds.cases._mcq import with_shuffled_options


InputFn = Callable[[str], str]
PrintFn = Callable[[str], None]


@dataclass
class AnswerRecord:
    decision_id: str
    prompt: str
    chosen_key: str
    chosen_text: str
    score: int  # 1–5
    weight: float
    best_key: str
    best_text: str
    feedback: str
    teaching_note: str
    tag: str = ""

    @property
    def weighted(self) -> float:
        return self.score * self.weight

    @property
    def max_weighted(self) -> float:
        return 5 * self.weight

    @property
    def is_best(self) -> bool:
        return self.score >= 5


@dataclass
class StudentJournal:
    """Scored run artifact."""

    case_id: str
    answers: list[AnswerRecord] = field(default_factory=list)

    @property
    def earned(self) -> float:
        return sum(a.weighted for a in self.answers)

    @property
    def maximum(self) -> float:
        return sum(a.max_weighted for a in self.answers)

    @property
    def percent(self) -> float:
        if self.maximum <= 0:
            return 0.0
        return 100.0 * self.earned / self.maximum

    @property
    def average_closeness(self) -> float:
        """Mean raw score on 1–5 scale."""
        if not self.answers:
            return 0.0
        return sum(a.score for a in self.answers) / len(self.answers)

    def band(self) -> str:
        p = self.percent
        if p >= 90:
            return "Excellent reasoning"
        if p >= 75:
            return "Strong — minor gaps"
        if p >= 60:
            return "Developing — review feedback"
        if p >= 40:
            return "Shaky — re-run and compare choices"
        return "Needs rebuild of fundamentals"

    def summary(self) -> str:
        lines = [
            f"=== Score Report: {self.case_id} ===",
            f"Total: {self.earned:.1f} / {self.maximum:.1f}  ({self.percent:.0f}%)",
            f"Average closeness: {self.average_closeness:.2f} / 5.00",
            f"Band: {self.band()}",
            "",
            "Per decision:",
        ]
        for a in self.answers:
            mark = "★" if a.is_best else "·"
            lines.append(
                f"  {mark} [{a.score}/5] {a.decision_id}: chose {a.chosen_key} "
                f"(best {a.best_key})"
            )
            lines.append(f"      Q: {a.prompt[:70]}{'…' if len(a.prompt) > 70 else ''}")
            lines.append(f"      You: {a.chosen_text[:70]}{'…' if len(a.chosen_text) > 70 else ''}")
            if not a.is_best:
                lines.append(
                    f"      Best: {a.best_text[:70]}{'…' if len(a.best_text) > 70 else ''}"
                )
        weak = [a for a in self.answers if a.score <= 2]
        if weak:
            lines += ["", "Focus review on:"]
            for a in weak:
                lines.append(f"  - {a.decision_id} (scored {a.score}/5): {a.feedback[:100]}")
        return "\n".join(lines)


class CaseRunner:
    """Interactive scored MCQ runner."""

    WIDTH = 78

    def __init__(
        self,
        case: Case,
        *,
        auto: bool = False,
        auto_strategy: str = "best",  # best | worst | random | second
        stdin: TextIO = sys.stdin,
        stdout: TextIO = sys.stdout,
        input_fn: Optional[InputFn] = None,
        print_fn: Optional[PrintFn] = None,
        show_debrief: bool = True,
        show_code: bool = True,
        shuffle_options: bool = True,
    ) -> None:
        self.case = case
        self.auto = auto
        self.auto_strategy = auto_strategy
        self.stdin = stdin
        self.stdout = stdout
        self._input = input_fn or self._default_input
        self._print = print_fn or (lambda s: print(s, file=self.stdout))
        self.show_debrief = show_debrief
        self.show_code = show_code
        self.shuffle_options = shuffle_options
        self.journal = StudentJournal(case_id=case.id)
        self._rng = random.Random(case.id)  # stable shuffle per case

    # ------------------------------------------------------------------ UI
    def _default_input(self, prompt: str) -> str:
        self._print(prompt)
        try:
            return self.stdin.readline()
        except EOFError:
            return ""

    def hr(self, char: str = "─") -> None:
        self._print(char * self.WIDTH)

    def box(self, title: str) -> None:
        self.hr("═")
        self._print(f"  {title}")
        self.hr("═")

    def section(self, title: str) -> None:
        self._print("")
        self.hr()
        self._print(f"  ▸ {title}")
        self.hr()

    def p(self, text: str, indent: int = 0) -> None:
        prefix = " " * indent
        wrapped = textwrap.fill(
            text,
            width=self.WIDTH - indent,
            initial_indent=prefix,
            subsequent_indent=prefix,
        )
        self._print(wrapped)

    def bullets(self, items: list[str], indent: int = 2) -> None:
        for item in items:
            wrapped = textwrap.fill(
                item,
                width=self.WIDTH - indent - 2,
                initial_indent=" " * indent + "• ",
                subsequent_indent=" " * (indent + 2),
            )
            self._print(wrapped)

    def pause(self, msg: str = "Press Enter to continue...") -> None:
        if self.auto:
            return
        self._print("")
        self._input(f"  [{msg}] ")

    def _score_bar(self, score: int) -> str:
        filled = "●" * score
        empty = "○" * (5 - score)
        return f"[{filled}{empty}] {score}/5"

    # ----------------------------------------------------------- MCQ core
    def ask_decision(self, dp: DecisionPoint, *, header: str = "") -> AnswerRecord:
        """Present one MCQ, score it, teach, record."""
        self._print("")
        if header:
            self.p(header, indent=2)
            self._print("")

        self.p(dp.prompt, indent=2)
        self._print("")

        # Optionally shuffle display order with stable per-decision seed
        # so best answer is not always the same letter.
        if self.shuffle_options:
            options = list(with_shuffled_options(dp).options)
        else:
            options = list(dp.options)
        display = [(o.key, o) for o in options]

        # Map display label -> original option
        label_to_opt: dict[str, ChoiceOption] = {}
        for label, opt in display:
            label_to_opt[label] = opt
            # wrap option text
            body = textwrap.fill(
                opt.text,
                width=self.WIDTH - 8,
                subsequent_indent=" " * 8,
            )
            self._print(f"    {label}) {body}")

        valid = set(label_to_opt.keys())
        chosen_label = self._read_choice(valid, display, label_to_opt)
        chosen = label_to_opt[chosen_label]
        best = dp.best()

        # Feedback panel
        self._print("")
        self.hr("·")
        self.p(f"Your score: {self._score_bar(chosen.score)}", indent=2)
        if chosen.tag:
            self.p(f"Tag: {chosen.tag}", indent=2)
        self._print("")
        self.p(f"Feedback: {chosen.feedback}", indent=2)

        if chosen.score < 5:
            self._print("")
            self.p(
                f"Closer thinking (score 5): [{best.key}] {best.text}",
                indent=2,
            )
            if best.feedback:
                self.p(f"Why it's stronger: {best.feedback}", indent=2)

        if dp.teaching_note:
            self._print("")
            self.p(f"Takeaway: {dp.teaching_note}", indent=2)
        self.hr("·")

        rec = AnswerRecord(
            decision_id=dp.id,
            prompt=dp.prompt,
            chosen_key=chosen.key,
            chosen_text=chosen.text,
            score=chosen.score,
            weight=dp.weight,
            best_key=best.key,
            best_text=best.text,
            feedback=chosen.feedback,
            teaching_note=dp.teaching_note,
            tag=chosen.tag,
        )
        self.journal.answers.append(rec)

        # running total
        j = self.journal
        self.p(
            f"Running total: {j.earned:.1f}/{j.maximum:.1f}  ({j.percent:.0f}%)",
            indent=2,
        )
        if not self.auto:
            self.pause("Enter for next…")
        return rec

    def _read_choice(
        self,
        valid: set[str],
        display: list[tuple[str, ChoiceOption]],
        label_to_opt: dict[str, ChoiceOption],
    ) -> str:
        if self.auto:
            return self._auto_pick(display, label_to_opt)

        while True:
            self._print("")
            raw = self._input(f"    Your choice ({'/'.join(sorted(valid))}): ")
            if raw is None:
                raw = ""
            ans = raw.strip().upper()
            # allow "A" or "a)" or "A."
            ans = ans.replace(")", "").replace(".", "").replace(" ", "")
            if ans in valid:
                return ans
            self.p(f"Please type one of: {', '.join(sorted(valid))}", indent=4)

    def _auto_pick(
        self,
        display: list[tuple[str, ChoiceOption]],
        label_to_opt: dict[str, ChoiceOption],
    ) -> str:
        strategy = self.auto_strategy
        if strategy == "best":
            label = max(display, key=lambda t: t[1].score)[0]
        elif strategy == "worst":
            label = min(display, key=lambda t: t[1].score)[0]
        elif strategy == "second":
            ordered = sorted(display, key=lambda t: t[1].score, reverse=True)
            label = ordered[1][0] if len(ordered) > 1 else ordered[0][0]
        else:  # random
            label = self._rng.choice(display)[0]
        opt = label_to_opt[label]
        self._print("")
        self.p(f"→ Auto-selected {label}) {opt.text}", indent=2)
        return label

    # -------------------------------------------------------------- pipeline
    def run(self) -> StudentJournal:
        c = self.case
        self.box(f"DSDS CASE  ·  {c.title}")
        if c.episode:
            self.p(f"Episode: {c.episode}", indent=2)
        self.p(f"Domain: {c.real_world_domain}", indent=2)
        self.p(
            f"Cognitive target: Level {c.difficulty} — "
            f"{COGNITIVE_LEVELS.get(c.difficulty, '?')}",
            indent=2,
        )
        self._print("")
        self.p(
            "How scoring works: each decision has 3–4 choices. "
            "You pick one. You immediately see a closeness score from 1 (far) "
            "to 5 (best engineering judgment for THIS stage), plus why. "
            "Farther choices score lower. Your case grade is the average of all decisions.",
            indent=2,
        )
        self.p(
            "There is often more than one 'okay' answer — scores capture distance, "
            "not only right/wrong. Constraints will change; the best choice can change too.",
            indent=2,
        )
        self.pause()

        self._phase_problem()
        self._phase_setup()
        self._phase_operations_reveal()
        self._phase_constraints()
        self._phase_closing()
        self._phase_reflect()
        if self.show_code and (c.algorithm_sketch or c.code_sketch):
            self._phase_implementation()
        self._phase_scoreboard()
        if self.show_debrief:
            self._phase_debrief()

        self.hr("═")
        self.p(
            "Case complete. The goal was the reasoning path — scores show how close each step was.",
            indent=2,
        )
        return self.journal

    def _phase_problem(self) -> None:
        c = self.case
        self.section("1. The Situation")
        if c.story:
            self.p(c.story, indent=2)
            self._print("")
        self.p(c.initial_problem, indent=2)
        if c.data_description:
            self._print("")
            self.p("Data in this world (read carefully):", indent=2)
            self.p(c.data_description, indent=4)

    def _phase_setup(self) -> None:
        if not self.case.setup_decisions:
            return
        self.section("2. Frame the problem")
        self.p(
            "Before naming any data structure, lock in what matters.",
            indent=2,
        )
        for i, dp in enumerate(self.case.setup_decisions, 1):
            self.ask_decision(dp, header=f"Setup decision {i}/{len(self.case.setup_decisions)}")

    def _phase_operations_reveal(self) -> None:
        c = self.case
        self.section("3. Operations the product needs")
        self.p(
            "Keep these in mind — hot paths should dominate your design choices.",
            indent=2,
        )
        for op in c.operations:
            flags = []
            if op.frequency:
                flags.append(op.frequency)
            if op.latency_sensitive:
                flags.append("latency-sensitive")
            flag_s = f" [{', '.join(flags)}]" if flags else ""
            self.p(f"{op.name}{flag_s}", indent=4)
            self.p(op.description, indent=6)

    def _phase_constraints(self) -> None:
        self.section("4. Progressive constraints")
        self.p(
            "The product evolves. After each change, choose how to organize the data. "
            "A choice that scored 5 earlier may score poorly later — that is the lesson.",
            indent=2,
        )
        for stage in self.case.stages:
            self._run_stage(stage)

    def _run_stage(self, stage: ConstraintStage) -> None:
        self._print("")
        self.hr("·")
        self.p(f"STAGE {stage.stage}: {stage.title}", indent=2)
        if stage.scale_hint:
            self.p(f"Scale: {stage.scale_hint}", indent=4)
        self._print("")
        self.p(stage.narrative, indent=4)
        self._print("")
        self.p(f"New constraint: {stage.constraint}", indent=4)
        if stage.forces_reconsideration_of:
            self.p(f"Under pressure: {stage.forces_reconsideration_of}", indent=4)

        self.ask_decision(
            stage.decision,
            header=f"Decision — Stage {stage.stage}",
        )

        if stage.best_path_summary:
            self.p(f"Design so far (best path): {stage.best_path_summary}", indent=2)

    def _phase_closing(self) -> None:
        if not self.case.closing_decisions:
            return
        self.section("5. Lock the design")
        for i, dp in enumerate(self.case.closing_decisions, 1):
            self.ask_decision(
                dp,
                header=f"Closing decision {i}/{len(self.case.closing_decisions)}",
            )

    def _phase_reflect(self) -> None:
        qs = self.case.reflection_questions
        if not qs:
            return
        self.section("6. Reflect")
        for i, rq in enumerate(qs, 1):
            self.ask_decision(rq.decision, header=f"Reflection {i}/{len(qs)}")

    def _phase_implementation(self) -> None:
        c = self.case
        self.section("7. Implementation sketch (after decisions)")
        self.p(
            "Code comes last on purpose. Compare with the path your high-scoring choices imply.",
            indent=2,
        )
        if c.algorithm_sketch:
            self._print("")
            self.p("Algorithm:", indent=2)
            for line in c.algorithm_sketch.strip().splitlines():
                self._print(f"    {line}")
        if c.code_sketch:
            self._print("")
            self.p("Code sketch:", indent=2)
            self._print("")
            for line in c.code_sketch.strip().splitlines():
                self._print(f"    {line}")

    def _phase_scoreboard(self) -> None:
        self.section("Your score report")
        self._print(self.journal.summary())

    def _phase_debrief(self) -> None:
        c = self.case
        self.section("Debrief (instructor / self-check)")
        self.p(f"Learning objective: {c.learning_objective}", indent=2)
        self.p(
            f"Decision category: {c.decision_category.value} — "
            f"{CATEGORY_DESCRIPTIONS.get(c.decision_category, '')}",
            indent=2,
        )
        self._print("")
        self.p("Expected reasoning arc:", indent=2)
        self.bullets(c.expected_reasoning, indent=4)

        self._print("")
        self.p("Candidate structures (names allowed now):", indent=2)
        for cand in c.candidates:
            tags = []
            if cand.is_strong_fit:
                tags.append("STRONG FIT")
            if cand.is_common_trap:
                tags.append("COMMON TRAP")
            tag_s = f" ({', '.join(tags)})" if tags else ""
            self.p(f"{cand.name}{tag_s}", indent=4)
            self.p(f"Fits when: {cand.when_it_fits}", indent=6)
            self.p(f"Fails when: {cand.when_it_fails}", indent=6)
            if cand.complexity_notes:
                self.p(f"Complexity: {cand.complexity_notes}", indent=6)

        if c.tradeoff_discussion:
            self._print("")
            self.p("Trade-off discussion:", indent=2)
            self.p(c.tradeoff_discussion, indent=4)

        if c.common_misconceptions:
            self._print("")
            self.p("Common misconceptions:", indent=2)
            for m in c.common_misconceptions:
                self.p(f'Belief: "{m.belief}"', indent=4)
                self.p(f"Why tempting: {m.why_tempting}", indent=6)
                self.p(f"Why wrong: {m.why_wrong}", indent=6)
                self.p(f"Better framing: {m.better_framing}", indent=6)

        if c.instructor_notes:
            self._print("")
            self.p("Instructor notes:", indent=2)
            self.p(c.instructor_notes, indent=4)

        if c.extension_challenge:
            self._print("")
            self.p("Extension challenge:", indent=2)
            self.p(c.extension_challenge, indent=4)
