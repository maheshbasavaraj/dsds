"""Unit 6 — Heap / priority queue. Next most important item."""

from __future__ import annotations

from dsds.models import (
    Case,
    CandidateStructure,
    ConstraintStage,
    DecisionCategory,
    DecisionDNA,
    Intensity,
    Misconception,
    Operation,
)
from dsds.cases._mcq import decision, opt, reflection


def build() -> Case:
    from dsds.web.vizspec import heap_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_heap",
        title="ER Triage Board",
        episode="Unit 6 · Heaps (priority queues)",
        learning_objective=(
            "When the next item must be the most urgent (not the oldest, not the newest), "
            "use a priority queue (it always hands you the most urgent item next), usually built as a binary heap "
            "(a tree where the most urgent value sits on top). Contrast with queues and stacks."
        ),
        objectives=[
            "Pick the most urgent item next, not the oldest or the newest.",
            "Tell a priority queue (heap) apart from a queue and a stack.",
            "Say what a heap keeps true at its top, and what that buys you.",
        ],
        difficulty=5,
        decision_category=DecisionCategory.PRIORITY_HANDLING,
        real_world_domain="Hospital emergency triage",
        structure="heap",
        story=(
            "In a small clinic ER, each patient gets an urgency score from 1 to 10. Doctors must "
            "always treat the most urgent waiting patient next — not simply the one who arrived first, "
            "and not simply the one who arrived last. Urgency is a new rule for 'who is next?'."
        ),
        initial_problem=(
            "How should you store waiting patients so you can always take the highest "
            "urgency patient next, while new patients keep arriving?"
        ),
        data_description=(
            "Each waiting patient has a name, urgency score, and arrival time (for ties). "
            "Jobs: add a patient, take the current highest urgency patient, peek who is next."
        ),
        operations=[
            Operation("patient_arrives", "Add a waiting patient with an urgency score.", "hot-path"),
            Operation("treat_next", "Remove and return the most urgent waiting patient.", "hot-path", True),
            Operation("peek_next", "See who would be treated next without removing them.", "common"),
        ],
        setup_decisions=[
            decision(
                "hp_setup_rule",
                "Patient A (urgency 3) arrives first, then B (urgency 9). Who should be treated next?",
                [
                    opt("A",
                        "B — higher urgency, even though A waited longer.",
                        5,
                        "Triage follows urgency, not arrival order.",
                        "best"),
                    opt("B",
                        "A — because A arrived first.",
                        2,
                        "First in, first out is fair for printers; in this ER, urgency wins.",
                        "partial"),
                    opt("C",
                        "B only if B is the newest; otherwise newest first like a stack.",
                        1,
                        "Stack order ignores the urgency scores.",
                        "trap"),
                    opt("D",
                        "A random patient.",
                        1,
                        "Not safe for medical triage.",
                        "trap"),
                ],
            ),
            decision(
                "hp_setup_not_fifo",
                "Why is a normal waiting line not enough here?",
                [
                    opt("A",
                        "First in, first out always takes the oldest arrival, so a critical patient can wait "
                        "behind mild cases.",
                        5,
                        "The rule must be 'highest urgency', not 'longest wait' alone.",
                        "best"),
                    opt("B",
                        "Queues cannot store patient names.",
                        1,
                        "They can. The rule of who leaves first is the issue.",
                        "trap"),
                    opt("C",
                        "A waiting line already picks the highest urgency automatically.",
                        1,
                        "It does not look at urgency scores.",
                        "trap"),
                    opt("D",
                        "A waiting line and a priority order are the same thing.",
                        1,
                        "Only when priority equals arrival time.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Tiny waiting room",
                scale_hint="2–5 patients",
                narrative="With few patients, even a simple scan for the highest urgency works.",
                constraint="Correctness first; the room is tiny.",
                best_path_summary="Even a list plus a scan for the highest urgency is fine when the room is tiny.",
                decision=decision(
                    "hp_s1",
                    "With only a few patients, what must treat_next do?",
                    [
                        opt("A",
                            "Find and remove the waiting patient with the highest urgency (break ties by arrival).",
                            5,
                            "That is the operation. The structure can start simple when the room is small.",
                            "best"),
                        opt("B",
                            "Always remove the patient who arrived first, ignoring urgency.",
                            1,
                            "That breaks triage. A critical patient could stay at the back of the line.",
                            "trap"),
                        opt("C",
                            "Always remove the patient who arrived last.",
                            1,
                            "That is stack order, not triage.",
                            "trap"),
                        opt("D",
                            "Remove a random patient to keep things fair.",
                            1,
                            "That is not the medical rule in this problem.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Busy evening",
                scale_hint="Dozens of waiting patients · many arrivals",
                narrative=(
                    "Scanning the whole waiting list for the highest score on every treat_next "
                    "starts to lag. Arrivals keep coming."
                ),
                constraint="Both arrive and treat_next should take about O(log n) time (a few steps more as the list "
                "doubles), not scan the whole list.",
                forces_reconsideration_of="An unordered list plus a scan for the maximum every time",
                best_path_summary="Binary heap (a tree where the most urgent item sits on top) used as a "
                "priority queue.",
                decision=decision(
                    "hp_s2",
                    "Which structure handles many arrivals and many 'take the most urgent' calls?",
                    [
                        opt("A",
                            "A binary heap used as a priority queue: it always takes the most urgent patient next.",
                            5,
                            "A heap adds and removes the top item in O(log n) time, even as the waiting list grows.",
                            "best"),
                        opt("B",
                            "A waiting line only.",
                            1,
                            "It ignores urgency. A critical patient waits behind everyone who arrived earlier.",
                            "trap"),
                        opt("C",
                            "Keep an unsorted list and scan for the max every treat_next.",
                            2,
                            "Fine for a tiny room; it fails the speed rule now.",
                            "partial"),
                        opt("D",
                            "A hash map from name to urgency only.",
                            2,
                            "A map finds one patient's score by name. It cannot find the most urgent patient "
                            "without scanning all scores.",
                            "partial"),
                    ],
                    teaching_note="A priority queue is the idea: always give me the most urgent item next. "
                    "A binary heap is a common way to build it.",
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Fully sort every time?",
                scale_hint="Classmate suggestion",
                narrative=(
                    "A classmate says: keep the list fully sorted by urgency after every "
                    "arrival, so the first item is always the most urgent."
                ),
                constraint="Arrivals are frequent; you only need the most urgent patient, not a full sorted list "
                "every time.",
                forces_reconsideration_of="Fully sorting the list on every arrival",
                best_path_summary="A heap keeps just enough order to hand you the most urgent patient again and again.",
                decision=decision(
                    "hp_s3",
                    "Why is a heap often better than fully sorting on every arrival?",
                    [
                        opt("A",
                            "You only need the top patient each time; a heap keeps just enough order for that.",
                            5,
                            "A full sort does more work than you use. The heap only keeps the top item easy to reach.",
                            "best"),
                        opt("B",
                            "Sorting is always free.",
                            1,
                            "Sorting costs more as the list grows.",
                            "trap"),
                        opt("C",
                            "Heaps cannot find a maximum at all.",
                            1,
                            "Finding the most urgent item is a heap's main job.",
                            "trap"),
                        opt("D",
                            "You must fully sort because hospitals legally require alphabetical order for treatment.",
                            1,
                            "That is not the rule in this problem; urgency is the rule.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Compare the three rules",
                scale_hint="End of track checkpoint",
                narrative="Connect stack, queue, and priority queue by the question each one answers.",
                constraint="Pick the rule that matches the problem sentence.",
                best_path_summary="Stack: newest. Queue: oldest. Priority queue: best score.",
                decision=decision(
                    "hp_s4",
                    "Match the structure to the question it answers best.",
                    [
                        opt("A",
                            "Stack: what was last done? Queue: who waited longest? Priority queue: who is most urgent?",
                            5,
                            "Three different 'next item' rules. Hear the question in the story.",
                            "best"),
                        opt("B",
                            "All three always return the same next item.",
                            1,
                            "Only in special cases.",
                            "trap"),
                        opt("C",
                            "Priority queues are only for sorting letters A–Z.",
                            1,
                            "They work for any ordered score.",
                            "trap"),
                        opt("D",
                            "Queues are only for undo; stacks are only for printers.",
                            1,
                            "That is the opposite of the earlier units.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "hp_final",
                "Best design for the ER board under load?",
                [
                    opt("A",
                        "A priority queue (binary heap) ordered by urgency, with arrival time breaking ties.",
                        5,
                        "Handles fast arrivals and fast 'treat the most urgent' under load.",
                        "best"),
                    opt("B",
                        "A waiting line only.",
                        1,
                        "It ignores urgency. A critical patient waits behind everyone who arrived earlier.",
                        "trap"),
                    opt("C",
                        "A stack only.",
                        1,
                        "Newest first, not most urgent.",
                        "trap"),
                    opt("D",
                        "A hash map only, scanning all patients to find the max each time.",
                        2,
                        "Lookup by name is fine; repeated full scans for the most urgent patient get slow.",
                        "partial"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "hp_ref_fifo_priority",
                "When would you choose a plain waiting line instead of a heap?",
                [
                    opt("A",
                        "When all items have equal priority and fairness by arrival is the rule (like the printer).",
                        5,
                        "Do not use a heap when a queue already matches the rule.",
                        "best"),
                    opt("B",
                        "Never; heaps should replace every queue in every program.",
                        1,
                        "That is overkill and wrong when priority is equal.",
                        "trap"),
                    opt("C",
                        "Only when urgency scores are all different.",
                        2,
                        "Even with different scores, if the rule is arrival order, use a queue.",
                        "partial"),
                    opt("D",
                        "When you need undo of text edits.",
                        1,
                        "That is a stack. A stack would remove the newest edit first, not the oldest.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Next = most urgent → not a waiting line, not a stack.",
            "Tiny room: a scan for the max is fine.",
            "Large room: heap / priority queue.",
            "Avoid a full sort if you only need the most urgent item again and again.",
            "Choose the structure by the 'who is next?' rule.",
        ],
        common_misconceptions=[
            Misconception(
                "Heap means memory heap only.",
                "The word 'heap' is also used for a pool of memory in an operating system.",
                "Here a heap means the tree-shaped priority queue structure.",
                "Say 'priority queue' if the word confuses.",
            ),
            Misconception(
                "Sort after every insert.",
                "Sorted arrays feel safe.",
                "You pay for a full sort when you only need the most urgent item again and again.",
                "A heap keeps just enough order on purpose.",
            ),
        ],
        candidates=[
            CandidateStructure("Binary heap priority queue", "Take the most (or least) urgent again and again",
                               "Need a full sorted list every time", is_strong_fit=True),
            CandidateStructure("Waiting line (queue)", "Equal priority, arrival fairness", "Urgency triage",
                               is_common_trap=True),
            CandidateStructure("Stack", "Undo, newest first", "Triage", is_common_trap=True),
            CandidateStructure("Unordered list + scan for max", "Tiny rooms", "Big rooms with frequent takes",
                               is_common_trap=True),
        ],
        tradeoff_discussion=(
            "A priority queue answers 'who is most important next?'. A queue answers 'who waited longest?'. "
            "A stack answers 'what happened last?'. A heap is the usual way to build a priority queue."
        ),
        instructor_notes=(
            "Capstone of the lists-and-lines track before trees and graphs. Make students say the "
            "next-item rule out loud before naming the structure."
        ),
        extension_challenge=(
            "A patient's urgency goes up while they wait. What heap operation (or simple trick) do you need?"
        ),
        dna=DecisionDNA(
            insertion=Intensity.HIGH,
            deletion=Intensity.HIGH,
            priority=Intensity.CRITICAL,
            tags=["heap", "priority-queue", "unit-6"],
        ),
        algorithm_sketch=(
            "pq = max-heap of (urgency, -arrival_time, patient)\n"
            "arrive(p): push p\n"
            "treat_next(): return extract_max()"
        ),
        code_sketch='''import heapq
import itertools

# Python heapq is a min-heap; store negative urgency for max behavior
_h: list[tuple] = []
_seq = itertools.count()

def arrive(name: str, urgency: int) -> None:
    heapq.heappush(_h, (-urgency, next(_seq), name))

def treat_next() -> str | None:
    if not _h:
        return None
    _, _, name = heapq.heappop(_h)
    return name
''',
    )
    viz = {
        "hp_setup_rule": F(
            "peek highest urgency patient",
            2,
            ["9:B", "3:A"],
            cost=cost("O(1)", 1, "peek"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 1)),
            code=["# max-heap: root = most urgent", "peek() -> 9:B", "treat_next() -> extract_max()"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hp_setup_not_fifo": F(
            "FIFO oldest vs max urgency",
            2,
            ["9:B", "3:A"],
            cost=cost("O(1)", 1, "peek"),
            touched=[0, 1],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 0)),
            code=["# FIFO would serve A (arrived first)", "# triage serves B (urgency 9)", "priority = highest score"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hp_s1": F(
            "scan for max urgency then remove",
            4,
            ["9:B", "3:A", "5:C", "7:D"],
            cost=cost("O(n)", 4, "compares"),
            touched=[0, 1, 2, 3],
            option_costs=oc(A=("O(n)", 4), B=("O(n)", 4), C=("O(n)", 4), D=("O(1)", 1)),
            code=["best = max(waiting, key=urgency)", "waiting.remove(best)", "# tiny n: scan is fine"],
            outcomes={
                "A": {
                    "items": ["7:D", "5:C", "3:A"],
                    "ops": 4,
                    "cost": "O(n)",
                }
            },
        ),
        "hp_s2": F(
            "extract-max and sift down",
            5,
            ["9:B", "7:D", "5:C", "3:A", "4:E"],
            cost=cost("O(log n)", 3, "compares"),
            touched=[0, 1, 2],
            option_costs=oc(A=("O(log n)", 3), B=("O(1)", 1), C=("O(n)", 5), D=("O(n)", 5)),
            code=["top = heap[0]", "heap[0] = heap.pop()", "sift_down(0)   # O(log n)"],
            outcomes={
                "A": {
                    "items": ["7:D", "4:E", "5:C", "3:A"],
                    "ops": 3,
                    "cost": "O(log n)",
                }
            },
        ),
        "hp_s3": F(
            "insert patient 8:F and sift up",
            6,
            ["9:B", "7:D", "5:C", "3:A", "4:E", "8:F"],
            cost=cost("O(log n)", 3, "swaps"),
            touched=[5, 2, 0],
            option_costs=oc(A=("O(log n)", 3), B=("O(n log n)", 12), C=("O(1)", 1), D=("O(n log n)", 12)),
            code=["heap.append('8:F')", "sift_up(last)   # O(log n) swaps", "# only root order is promised"],
            outcomes={
                "A": {
                    "items": ["9:B", "7:D", "8:F", "3:A", "4:E", "5:C"],
                    "ops": 3,
                    "cost": "O(log n)",
                },
                "B": {
                    "items": ["9:B", "8:F", "7:D", "5:C", "4:E", "3:A"],
                    "ops": 12,
                    "cost": "O(n log n)",
                },
            },
        ),
        "hp_s4": F(
            "match next-item rule to structure",
            3,
            ["9:B", "7:D", "5:C"],
            cost=cost("O(1)", 1, "peek"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(n)", 3), D=("O(1)", 0)),
            code=["stack  -> last done", "queue  -> waited longest", "heap   -> most urgent"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hp_final": F(
            "choose heap for urgency order",
            3,
            ["9:B", "7:D", "5:C"],
            cost=cost("O(log n)", 3, "compares"),
            touched=[0],
            option_costs=oc(A=("O(log n)", 3), B=("O(1)", 1), C=("O(1)", 1), D=("O(n)", 3)),
            code=["arrive(p): heappush(heap, p)", "treat_next(): heappop(heap)", "# O(log n) arrive / extract"],
            outcomes={"A": {"ops": 3, "cost": "O(log n)"}},
        ),
        "hp_ref_fifo_priority": F(
            "equal priority FIFO service",
            3,
            ["5:A", "5:B", "5:C"],
            cost=cost("O(1)", 1, "dequeue"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 0)),
            code=["# all urgency 5 -> arrival order", "# queue: popleft() O(1)", "# heap only when priority differs"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
    }
    return apply_viz(case, viz)
