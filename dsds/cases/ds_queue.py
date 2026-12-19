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
            "Recognize first-in, first-out: the job that waited longest is served next. "
            "Contrast with a stack (newest first), which is unfair for a shared printer."
        ),
        difficulty=3,
        decision_category=DecisionCategory.SCHEDULING,
        secondary_categories=[DecisionCategory.SEQUENTIAL_ACCESS],
        real_world_domain="School printer queue",
        structure="queue",
        story=(
            "The computer lab has one shared printer. Students send print jobs. "
            "The fair rule is simple: the job that arrived first should print first. "
            "Earlier you saw undo, where the latest change reverses first. "
            "Here the order is the other way around: oldest waiting job first."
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
            Operation("arrive", "A new print job joins the line.", "hot-path"),
            Operation("serve_next", "Printer takes the next job to print.", "hot-path", True),
            Operation("peek_wait_count", "How many jobs are waiting?", "common"),
        ],
        setup_decisions=[
            decision(
                "qu_setup_fair",
                "Job A arrives, then B, then C. Which should print first?",
                [
                    opt("A",
                        "A — the one that arrived first.",
                        5,
                        "Fair shared service uses first-come, first-served.",
                        "best"),
                    opt("B",
                        "C — the one that arrived last.",
                        1,
                        "That is stack order. Newest-first starves early waiters.",
                        "trap"),
                    opt("C",
                        "A random job each time.",
                        1,
                        "Random is not a clear fairness rule for a lab printer.",
                        "trap"),
                    opt("D",
                        "Only the largest job, ignoring arrival time.",
                        2,
                        "Size-based rules exist in some systems, but the stated rule here is arrival order.",
                        "partial"),
                ],
            ),
            decision(
                "qu_setup_vs_stack",
                "How is this different from the undo stack in Unit 3?",
                [
                    opt("A",
                        "Undo removes the newest item first; the printer should remove the oldest waiting item first.",
                        5,
                        "Same 'line of items', opposite end for removal. LIFO vs FIFO.",
                        "best"),
                    opt("B",
                        "There is no difference; both always remove the newest item.",
                        1,
                        "That would make the printer unfair.",
                        "trap"),
                    opt("C",
                        "Queues cannot store more than one job.",
                        1,
                        "Queues hold many waiting jobs.",
                        "trap"),
                    opt("D",
                        "Stacks are only for numbers; queues are only for text.",
                        1,
                        "Both store any kind of item. The difference is access order.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Basic line",
                scale_hint="A few jobs",
                narrative="Students send jobs; the printer pulls the next one when free.",
                constraint="Add at the back; take from the front.",
                best_path_summary="Queue (FIFO).",
                decision=decision(
                    "qu_s1",
                    "Best structure for this printer line?",
                    [
                        opt("A",
                            "A queue: enqueue at the back, dequeue from the front.",
                            5,
                            "Classic FIFO queue matches first-come, first-served.",
                            "best"),
                        opt("B",
                            "A stack: push and pop only at the top (newest first).",
                            1,
                            "Newest-first is wrong for fair print order.",
                            "trap"),
                        opt("C",
                            "A set of jobs with no arrival order.",
                            1,
                            "Without order you cannot know who waited longest.",
                            "trap"),
                        opt("D",
                            "Only a single variable holding one job; reject all others.",
                            2,
                            "Works for one job, not a waiting line of many.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Busy morning",
                scale_hint="Many jobs arrive while one prints",
                narrative="Jobs pile up. Add and remove must both stay cheap.",
                constraint="Arrive and serve_next should not scan the whole line each time.",
                forces_reconsideration_of="Scanning a plain list from the start on every serve",
                best_path_summary="Queue with O(1) enqueue/dequeue (deque or head/tail pointers).",
                decision=decision(
                    "qu_s2",
                    "How do you keep arrive and serve_next fast as the line grows?",
                    [
                        opt("A",
                            "Keep front and back ends: add at back, remove at front, both in constant time (for example a deque).",
                            5,
                            "Two ends are the point of a queue. Avoid O(n) remove-from-front on a plain dynamic array if the language makes that slow.",
                            "best"),
                        opt("B",
                            "Store jobs in an array and always remove index 0 by shifting everyone left.",
                            2,
                            "Correct order, but shifting makes serve_next O(n). Fine for tiny lines only.",
                            "partial"),
                        opt("C",
                            "Store jobs in a stack and pop the newest when the printer is free.",
                            1,
                            "Wrong fairness again.",
                            "trap"),
                        opt("D",
                            "Sort the entire list by student name on every new arrival.",
                            1,
                            "Name order is not arrival order.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Someone cancels",
                scale_hint="Cancel a waiting job by id (less common)",
                narrative=(
                    "Sometimes a student cancels a job that is still waiting, not at the "
                    "front. Pure queues do not search the middle well."
                ),
                constraint="Main path stays FIFO; cancel-by-id can be slower or use extra help.",
                forces_reconsideration_of="Believing a bare queue solves every side feature",
                best_path_summary="FIFO remains primary; cancel may scan or use an extra id index.",
                decision=decision(
                    "qu_s3",
                    "What is a sound approach to cancel-by-id?",
                    [
                        opt("A",
                            "Keep the queue for print order; for cancel, mark the job cancelled and skip it when it reaches the front, or scan/remove with extra bookkeeping.",
                            5,
                            "Do not throw away FIFO for a rare cancel. Lazy skip or secondary index are common.",
                            "best"),
                        opt("B",
                            "Replace the queue with a structure that has no front/back idea at all.",
                            2,
                            "You still need arrival order for serving.",
                            "partial"),
                        opt("C",
                            "Refuse all cancels forever.",
                            2,
                            "Possible product choice, but the prompt allows cancel.",
                            "partial"),
                        opt("D",
                            "Cancel by always deleting the front job, ignoring the id.",
                            1,
                            "That cancels the wrong student.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Contrast check",
                scale_hint="Design review with a classmate",
                narrative="A classmate says 'just use a stack; it is also a line of jobs.'",
                constraint="Defend the FIFO choice with the printer rule.",
                best_path_summary="Queue, not stack, because oldest must go first.",
                decision=decision(
                    "qu_s4",
                    "Best reply to 'just use a stack'?",
                    [
                        opt("A",
                            "A stack serves the newest job first, so early students can wait forever while new jobs keep jumping in.",
                            5,
                            "Starvation / unfairness. FIFO protects arrival order.",
                            "best"),
                        opt("B",
                            "Stacks cannot hold print jobs, only integers.",
                            1,
                            "Type is not the issue. Order is.",
                            "trap"),
                        opt("C",
                            "Agree: stack and queue behave the same for printers.",
                            1,
                            'They do not.  Think about the access order this option would create.',
                            "trap"),
                        opt("D",
                            "Stacks are slower at everything, so never use them in any program.",
                            1,
                            "Stacks are right for undo. Wrong tool here, not a useless tool.",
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
                        "When items must leave in the same order they arrived (fair waiting lines, buffers, breadth-first search later).",
                        5,
                        "FIFO is the queue contract.",
                        "best"),
                    opt("B",
                        "When you must reverse the latest user edit first.",
                        1,
                        "That is a stack (Unit 3).",
                        "trap"),
                    opt("C",
                        "When you need lookup by student name in one step.",
                        2,
                        "That needs a map; a queue alone does not index by name.",
                        "partial"),
                    opt("D",
                        "When you need the highest priority job next, and priority is not arrival time.",
                        2,
                        "That is a priority queue / heap (later unit).",
                        "partial"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "qu_ref_ends",
                "In one sentence, what is the difference between stack and queue?",
                [
                    opt("A",
                        "Stack: add and remove on the same end (newest out first). Queue: add on one end, remove on the other (oldest out first).",
                        5,
                        "Same family of linear structures; different end rules.",
                        "best"),
                    opt("B",
                        "Stack stores text; queue stores numbers.",
                        1,
                        "Both store any items.",
                        "trap"),
                    opt("C",
                        "There is no difference.",
                        1,
                        "There is a critical difference in order.",
                        "trap"),
                    opt("D",
                        "Queues cannot be implemented in code.",
                        1,
                        "They are everywhere in real systems.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Fair printer → oldest first → FIFO.",
            "Stack would serve newest first → unfair.",
            "Implement with two ends (deque / head-tail).",
            "Side features like cancel should not destroy FIFO core.",
        ],
        common_misconceptions=[
            Misconception(
                "Any list is a queue.",
                "People use 'queue' loosely.",
                "Queue means FIFO operations, not just 'several items'.",
                "Name the ends: back in, front out.",
            ),
        ],
        candidates=[
            CandidateStructure("Queue / deque", "FIFO waiting", "Newest-first undo", is_strong_fit=True),
            CandidateStructure("Stack", "LIFO undo", "Fair printer line", is_common_trap=True),
            CandidateStructure("Array with shift-from-front", "Tiny queues", "Long lines (O(n) serve)", is_common_trap=True),
        ],
        tradeoff_discussion=(
            "Queue = fairness by arrival. Stack = reverse latest. Priority queue = 'most important' next. "
            "Learn to hear which rule the problem states."
        ),
        instructor_notes="Act out a lunch line vs a stack of plates. Body memory sticks.",
        extension_challenge="Two printers share one line. What stays a queue? What extra state do you need?",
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
