"""Unit 4 — Queue. FIFO waiting line."""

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
    from dsds.web.vizspec import queue_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_queue",
        title="Printer Waiting Line",
        episode="Unit 4 · Queues",
        learning_objective=(
            "Use a queue (first in, first out: the job that waited longest is served next). "
            "Compare it with a stack (newest first), which would be unfair for a shared printer."
        ),
        objectives=[
            "Say who goes next in a fair waiting line: the job that waited longest.",
            "Tell a queue (first in, first out) apart from a stack (newest first).",
            "Decide where a new job joins and where the next job leaves.",
        ],
        difficulty=3,
        decision_category=DecisionCategory.SCHEDULING,
        secondary_categories=[DecisionCategory.SEQUENTIAL_ACCESS],
        real_world_domain="School printer queue",
        structure="queue",
        story=(
            "The computer lab has one shared printer. Students send print jobs. "
            "The fair rule is simple: the job that arrived first should print first. "
            "Earlier you saw undo, where the latest change reverses first. "
            "Here the order is the other way around: the oldest waiting job goes first."
        ),
        initial_problem=(
            "How should you store waiting print jobs so the oldest waiting job is "
            "always the next one to print?"
        ),
        data_description=(
            "Each job has a student name, pages, and arrival time. Jobs wait in line. "
            "New jobs join the back. The printer takes from the front."
        ),
        operations=[
            Operation("arrive", "A new print job joins the back of the line.", "hot-path"),
            Operation("serve_next", "The printer takes the job at the front and prints it.", "hot-path", True),
            Operation("peek_wait_count", "How many jobs are waiting in line?", "common"),
        ],
        setup_decisions=[
            decision(
                "qu_setup_fair",
                "Job A arrives, then B, then C. Which job should print first?",
                [
                    opt("A",
                        "A — the job that arrived first.",
                        5,
                        "A waiting line serves whoever arrived first. That is fair for a shared printer.",
                        "best"),
                    opt("B",
                        "C — the job that arrived last.",
                        1,
                        "That is stack order. The newest job jumps ahead, so early students can wait a long time.",
                        "trap"),
                    opt("C",
                        "A random job each time.",
                        1,
                        "A random pick has no clear fairness rule. This problem states arrival order.",
                        "trap"),
                    opt("D",
                        "The largest job, ignoring arrival time.",
                        2,
                        "Size rules exist in some print systems, but the rule here is arrival order.",
                        "partial"),
                ],
            ),
            decision(
                "qu_setup_vs_stack",
                "How is this different from the undo stack in Unit 3?",
                [
                    opt("A",
                        "Undo removes the newest item first. The printer should remove the oldest job first.",
                        5,
                        "Same line of items, opposite end for removal. Undo is last in, first out; "
                        "the printer is first in, first out (FIFO).",
                        "best"),
                    opt("B",
                        "There is no difference; both remove the newest item first.",
                        1,
                        "Then the printer would serve the newest job first, which is unfair to students who waited.",
                        "trap"),
                    opt("C",
                        "Queues cannot hold more than one job.",
                        1,
                        "A queue holds many waiting jobs, one after another.",
                        "trap"),
                    opt("D",
                        "Stacks are only for numbers; queues are only for text.",
                        1,
                        "Both can hold any kind of item. The difference is which end you remove from.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Basic line",
                scale_hint="A few jobs",
                narrative="Students send jobs; the printer takes the next one when it is free.",
                constraint="Add at the back; take from the front.",
                best_path_summary="Queue. First in, first out (FIFO).",
                decision=decision(
                    "qu_s1",
                    "Which structure fits this printer line?",
                    [
                        opt("A",
                            "A queue: add at the back, remove from the front.",
                            5,
                            "A queue serves the oldest waiting job first, which is exactly the printer rule.",
                            "best"),
                        opt("B",
                            "A stack: add and remove at the top (newest first).",
                            1,
                            "Newest first breaks the fair print order.",
                            "trap"),
                        opt("C",
                            "A group of jobs with no arrival order.",
                            1,
                            "With no order, you cannot tell who waited longest.",
                            "trap"),
                        opt("D",
                            "One variable holding a single job; reject all others.",
                            2,
                            "That handles one job, not a line of many.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Busy morning",
                scale_hint="Many jobs arrive while one prints",
                narrative="Jobs pile up. Adding a job and taking a job must both stay cheap.",
                constraint="Arrive and serve_next should not scan the whole line each time.",
                forces_reconsideration_of="Scanning a plain list from the start every time the printer is free",
                best_path_summary="Queue with O(1) add and remove (1 step each), using a deque "
                "(a list you can use from both ends) or front/back markers.",
                decision=decision(
                    "qu_s2",
                    "How do you keep arrive and serve_next fast as the line grows?",
                    [
                        opt("A",
                            "Keep both ends of the line: add at the back, remove at the front, each in 1 step.",
                            5,
                            "A queue has two ends, so use both. A deque (a list you can use from both ends) "
                            "avoids shifting jobs.",
                            "best"),
                        opt("B",
                            "Store jobs in an array and remove index 0 by shifting everyone left.",
                            2,
                            "The order is right, but shifting every job makes serve_next O(n). "
                            "That is fine only for tiny lines.",
                            "partial"),
                        opt("C",
                            "Store jobs in a stack and pop the newest when the printer is free.",
                            1,
                            "That serves the newest job first, so the fairness rule breaks.",
                            "trap"),
                        opt("D",
                            "Sort the whole list by student name on every new arrival.",
                            1,
                            "Name order is not arrival order.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Someone cancels",
                scale_hint="Cancel a waiting job near the middle (rare)",
                narrative=(
                    "Sometimes a student cancels a job that is still waiting, and it is not at "
                    "the front. A plain queue has no fast way to find a job in the middle."
                ),
                constraint="Print order stays first in, first out; cancel by id can be slower or use extra help.",
                forces_reconsideration_of="Thinking a plain queue handles every extra feature",
                best_path_summary="Print order stays first in, first out. Cancel can scan the line "
                "or use a separate id lookup.",
                decision=decision(
                    "qu_s3",
                    "How should cancel-by-id work without breaking the line?",
                    [
                        opt("A",
                            "Keep the queue for print order. For cancel, mark the job cancelled "
                            "and skip it at the front.",
                            5,
                            "Do not throw away the line for a rare cancel. Skipping later, or a separate id lookup, "
                            "is common.",
                            "best"),
                        opt("B",
                            "Replace the queue with a structure that has no front or back.",
                            2,
                            "You still need arrival order to decide who prints next.",
                            "partial"),
                        opt("C",
                            "Refuse all cancels forever.",
                            2,
                            "That is a possible product choice, but this problem allows cancel.",
                            "partial"),
                        opt("D",
                            "Cancel by deleting the front job, whatever id was given.",
                            1,
                            "That cancels the wrong student's job.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Contrast check",
                scale_hint="Design review with a classmate",
                narrative="A classmate says 'just use a stack; it is also a line of jobs.'",
                constraint="Defend the queue choice using the printer rule.",
                best_path_summary="Queue, not stack, because the oldest job must go first.",
                decision=decision(
                    "qu_s4",
                    "A classmate says 'just use a stack'. What is your best reply?",
                    [
                        opt("A",
                            "A stack serves the newest job first, so an early student can wait forever "
                            "while new jobs keep cutting in.",
                            5,
                            "That is starvation: waiting jobs may never print. First in, first out protects "
                            "arrival order.",
                            "best"),
                        opt("B",
                            "Stacks cannot hold print jobs, only numbers.",
                            1,
                            "Type is not the issue. Order is.",
                            "trap"),
                        opt("C",
                            "Agree: a stack and a queue behave the same for printers.",
                            1,
                            "They do not. A stack would print the newest job next, not the oldest.",
                            "trap"),
                        opt("D",
                            "Stacks are slower at everything, so never use them in any program.",
                            1,
                            "Stacks are right for undo. They are the wrong tool here, not a useless one.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "qu_final",
                "When is a queue the right main structure?",
                [
                    opt("A",
                        "When items must leave in the order they arrived: waiting lines, holding areas, "
                        "and later, level-by-level graph search.",
                        5,
                        "First in, first out is the queue's promise.",
                        "best"),
                    opt("B",
                        "When you must undo the latest edit first.",
                        1,
                        "That is a stack (Unit 3).",
                        "trap"),
                    opt("C",
                        "When you need to find a record by student name in one step.",
                        2,
                        "That needs a hash map; a queue does not look things up by name.",
                        "partial"),
                    opt("D",
                        "When you need the most urgent job next, and urgency is not arrival time.",
                        2,
                        "That is a priority queue, usually built with a heap (a tree where the most urgent "
                        "item sits on top). Later unit.",
                        "partial"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "qu_ref_ends",
                "In one sentence, what is the difference between a stack and a queue?",
                [
                    opt("A",
                        "Stack: add and remove at the same end (newest first). "
                        "Queue: add at one end, remove at the other (oldest first).",
                        5,
                        "Both are lists with an order rule. The difference is which end you use.",
                        "best"),
                    opt("B",
                        "A stack stores text; a queue stores numbers.",
                        1,
                        "Both can store any kind of item.",
                        "trap"),
                    opt("C",
                        "There is no difference.",
                        1,
                        "There is a key difference in removal order.",
                        "trap"),
                    opt("D",
                        "Queues cannot be written in code.",
                        1,
                        "They are everywhere in real systems.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Fair printer → oldest job first → queue (first in, first out).",
            "A stack would serve the newest first → unfair.",
            "Keep a front and a back so both ends cost 1 step.",
            "Extra features like cancel should not break that order.",
        ],
        common_misconceptions=[
            Misconception(
                "Any list is a queue.",
                "People use the word 'queue' loosely for any group of items.",
                "A queue means a first-in, first-out rule, not just several items in a row.",
                "Say the rule out loud: add at the back, remove from the front.",
            ),
        ],
        candidates=[
            CandidateStructure("Queue / deque", "First in, first out", "Newest-first undo", is_strong_fit=True),
            CandidateStructure("Stack", "Last in, first out (undo)", "Fair printer line", is_common_trap=True),
            CandidateStructure("Array with shift-from-front", "Tiny queues", "Long lines (O(n) per serve)",
                               is_common_trap=True),
        ],
        tradeoff_discussion=(
            "A queue gives fairness by arrival. A stack reverses the latest item. "
            "A priority queue always hands you the most urgent item next. "
            "Learn to hear which rule the problem states."
        ),
        instructor_notes="Act out a lunch line vs a stack of plates. Body memory sticks.",
        extension_challenge="Two printers share one line. What stays a queue? What extra information do you need?",
        dna=DecisionDNA(
            insertion=Intensity.HIGH,
            deletion=Intensity.HIGH,
            ordering=Intensity.HIGH,
            tags=["queue", "fifo", "unit-4"],
        ),
        algorithm_sketch=(
            "q = deque()\n"
            "arrive(job): q.append(job)        # back\n"
            "serve(): return q.popleft()       # front"
        ),
        code_sketch='''from collections import deque

printer_line = deque()

def arrive(job: str) -> None:
    printer_line.append(job)

def serve_next() -> str | None:
    if not printer_line:
        return None
    return printer_line.popleft()
''',
    )
    jobs = ["JobA", "JobB", "JobC"]
    viz = {
        "qu_setup_fair": F(
            "serve front job",
            3,
            jobs,
            cost=cost("O(1)", 1, "dequeue"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(n)", 3)),
            code=["from collections import deque", "q = deque([JobA, JobB, JobC])", "job = q.popleft()  # JobA"],
            outcomes={
                "A": {"items": ["JobB", "JobC"], "ops": 1, "cost": "O(1)"},
                "B": {"items": ["JobA", "JobB"], "ops": 1, "cost": "O(1)"},
            },
        ),
        "qu_setup_vs_stack": F(
            "compare FIFO front vs LIFO top",
            3,
            jobs,
            cost=cost("O(1)", 1, "dequeue"),
            touched=[0, 2],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 0)),
            code=["# queue: popleft()  -> oldest", "# stack: pop()     -> newest", "printer = FIFO"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "qu_s1": F(
            "enqueue new job at rear",
            3,
            jobs,
            cost=cost("O(1)", 1, "enqueue"),
            touched=[2],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 0)),
            code=["q.append(job)      # rear", "q.popleft()        # front", "front, rear = 0, len(q) - 1"],
            outcomes={
                "A": {
                    "items": ["JobA", "JobB", "JobC", "JobD"],
                    "ops": 1,
                    "cost": "O(1)",
                }
            },
        ),
        "qu_s2": F(
            "dequeue front job",
            5,
            ["Job1", "Job2", "Job3", "Job4", "Job5"],
            cost=cost("O(1)", 1, "dequeue"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(n log n)", 10)),
            code=["job = q.popleft()   # front", "# deque keeps front/rear in O(1)", "front += 1"],
            outcomes={
                "A": {
                    "items": ["Job2", "Job3", "Job4", "Job5"],
                    "ops": 1,
                    "cost": "O(1)",
                },
                "B": {
                    "items": ["Job2", "Job3", "Job4", "Job5"],
                    "ops": 4,
                    "cost": "O(n)",
                },
            },
        ),
        "qu_s3": F(
            "cancel JobB while waiting",
            3,
            jobs,
            cost=cost("O(1)", 1, "flag"),
            touched=[1],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 3), C=("O(1)", 0), D=("O(1)", 1)),
            code=["if job.id == wanted:", "    job.cancelled = True  # skip at front", "serve(): skip cancelled jobs"],
            outcomes={
                "A": {"items": ["JobA", "JobC"], "ops": 1, "cost": "O(1)"},
                "D": {"items": ["JobB", "JobC"], "ops": 1, "cost": "O(1)"},
            },
        ),
        "qu_s4": F(
            "stack pop serves newest job",
            3,
            jobs,
            cost=cost("O(1)", 1, "pop"),
            touched=[2],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 1), D=("O(1)", 0)),
            code=["# stack: pop() -> JobC (newest)", "# early jobs can starve", "# queue: popleft() -> oldest"],
            outcomes={
                "A": {"items": ["JobA", "JobB"], "ops": 1, "cost": "O(1)"}
            },
        ),
        "qu_final": F(
            "choose queue for arrival order",
            3,
            jobs,
            cost=cost("O(1)", 1, "dequeue"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(log n)", 4)),
            code=["arrive: append right", "serve: popleft left", "# FIFO = arrival order"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "qu_ref_ends": F(
            "stack vs queue removal ends",
            3,
            jobs,
            cost=cost("O(1)", 1, "pop"),
            touched=[0, 2],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 0)),
            code=["stack: push/pop same end", "queue: add rear, remove front", "both are linear structures"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
    }
    return apply_viz(case, viz)
