"""Unit 3 — Stack. LIFO undo / history."""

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
    from dsds.web.vizspec import stack_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_stack",
        title="Undo Typing",
        episode="Unit 3 · Stacks",
        learning_objective=(
            "Recognize last-in, first-out access: undo the latest action first. "
            "See why a queue (first-in, first-out) is the wrong default for undo."
        ),
        objectives=[
            "Say which end of the list Undo must take from: the newest action.",
            "Tell a stack (last in, first out) apart from a queue (first in, first out).",
            "Spot when a second structure is needed for undo and redo.",
        ],
        difficulty=3,
        decision_category=DecisionCategory.UNDO_HISTORY,
        real_world_domain="Text editor undo",
        structure="stack",
        story=(
            "You add Undo to a tiny text editor. The user types, deletes, and formats. "
            "When they press Undo, the latest change should reverse first. They may undo "
            "again, and later redo. You have practiced ordered lists. Now the key "
            "question is which end you remove from, not only how items sit in memory."
        ),
        initial_problem=(
            "How should you store past actions so Undo always reverses the most recent "
            "remaining action?"
        ),
        data_description=(
            "Each action can be done and undone (for example, insert text or delete text). "
            "Undo reverses the newest action first. Redo brings back something you just "
            "undid. A new edit after undo clears the redo path."
        ),
        operations=[
            Operation("do_action", "User makes an edit.", "hot-path"),
            Operation("undo", "Reverse the latest action that has not been undone.", "hot-path", True),
            Operation("redo", "Apply again an action you undid.", "common"),
        ],
        setup_decisions=[
            decision(
                "st_setup_order",
                "User does actions 1, then 2, then 3. They press Undo once. Which action reverses?",
                [
                    opt("A",
                        "Action 3 — the most recent one.",
                        5,
                        "Yes. Last done, first undone. That is last-in, first-out (LIFO).",
                        "best"),
                    opt("B",
                        "Action 1 — the oldest one.",
                        1,
                        "That would feel wrong in an editor. Oldest-first is queue order, not undo.",
                        "trap"),
                    opt("C",
                        "A random action from the three.",
                        1,
                        "Users need a clear rule: latest first.",
                        "trap"),
                    opt("D",
                        "All three actions at once only; step-by-step undo is not allowed.",
                        2,
                        "Some apps have 'reset', but normal undo is one step at a time from the end.",
                        "partial"),
                ],
                teaching_note="If the newest action comes off first, you are describing a stack.",
            ),
            decision(
                "st_setup_not_fifo",
                "Why is a queue (first in, first out) a poor choice for undo?",
                [
                    opt("A",
                        "Because it would undo the oldest action first, which is not what users expect.",
                        5,
                        "First-in, first-out is great for waiting lines, not for undo.",
                        "best"),
                    opt("B",
                        "Because a queue cannot store more than one item.",
                        1,
                        "A queue can store many items. The problem is the order of removal.",
                        "trap"),
                    opt("C",
                        "Because undo must never reverse anything.",
                        1,
                        "Undo exists to reverse actions.",
                        "trap"),
                    opt("D",
                        "Because first-in, first-out and last-in, first-out are the same order.",
                        1,
                        "They are opposite ends of the line.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="One-level undo only",
                scale_hint="First version: undo only the last action once",
                narrative="First version only undoes the single last action. No multi-step history yet.",
                constraint="Only one undo step. Keep the design as small as possible.",
                best_path_summary="One position holding the last action is enough.",
                decision=decision(
                    "st_s1",
                    "What is the simplest correct design for one-level undo?",
                    [
                        opt("A",
                            "Keep a single 'last action' record; clear it after undo.",
                            5,
                            "One level needs one position. Do not build a tall stack before you need depth.",
                            "best"),
                        opt("B",
                            "Build a complex multi-user history graph on day one.",
                            2,
                            "Too much for one-level undo. Extra machinery without a need.",
                            "partial"),
                        opt("C",
                            "Use a queue so the oldest edit undoes first.",
                            1,
                            "Wrong order for undo.",
                            "trap"),
                        opt("D",
                            "Store nothing; undo always reloads the whole file from disk.",
                            2,
                            "Possible, but heavy, and it still needs an older copy of the file to load.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Multi-step undo",
                scale_hint="Undo several times in a row",
                narrative="Users want to walk back several edits, always undoing the newest remaining one.",
                constraint="Many levels; always reverse the most recent remaining action.",
                forces_reconsideration_of="A single position holding only the last action",
                best_path_summary="A stack of actions, or of commands that know how to undo themselves.",
                decision=decision(
                    "st_s2",
                    "Which structure matches the order of multi-step undo?",
                    [
                        opt("A",
                            "A stack: add each action to the top; on undo, take the top action off and reverse it.",
                            5,
                            "A last-in, first-out stack is the standard model for undo history.",
                            "best"),
                        opt("B",
                            "A queue: add at the back; undo from the front (the oldest).",
                            1,
                            "Oldest-first is the opposite of undo.",
                            "trap"),
                        opt("C",
                            "A set of actions with no order.",
                            1,
                            "Without order you cannot know which action is the latest.",
                            "trap"),
                        opt("D",
                            "Only a hash map (id to action), ignoring time order.",
                            2,
                            "A map finds an action by id, but undo still needs a newest-first order.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Add redo",
                scale_hint="Undo, then redo; new type clears redo",
                narrative=(
                    "After undo, redo should bring the action back. If the user types "
                    "something new after undo, the old redo path is discarded."
                ),
                constraint="Support redo. A new edit after undo clears the redo path.",
                forces_reconsideration_of="A single stack that only takes items off",
                best_path_summary="An undo stack and a redo stack (or one list with a marker).",
                decision=decision(
                    "st_s3",
                    "Where do undone actions go so redo can find them?",
                    [
                        opt("A",
                            "Add them to a second stack (the redo stack); clear it when the user makes a new edit.",
                            5,
                            "Two stacks, or one list with a marker, give undo and redo with the usual editor rule.",
                            "best"),
                        opt("B",
                            "Throw undone actions away; redo is impossible by design.",
                            1,
                            "That drops the redo requirement.",
                            "trap"),
                        opt("C",
                            "Put undone actions at the bottom of the undo stack in random order.",
                            2,
                            "Messy order makes the redo rules hard to get right.",
                            "partial"),
                        opt("D",
                            "Move them into a queue and redo from the oldest forever.",
                            1,
                            "Wrong order again for normal redo.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="What to store on the stack",
                scale_hint="Long typing sessions",
                narrative=(
                    "Storing a full copy of the whole document on every key can use a lot "
                    "of memory. Most edits are small."
                ),
                constraint="Keep history light enough for long sessions.",
                forces_reconsideration_of="A full copy of the document on every key",
                best_path_summary="Store small undo records, or group many keystrokes into one action.",
                decision=decision(
                    "st_s4",
                    "What should you store on the stack to save memory?",
                    [
                        opt("A",
                            "Store small action records that know how to undo themselves; "
                            "group many keystrokes into one action.",
                            5,
                            "Small undo records keep history lighter than a full copy every time.",
                            "best"),
                        opt("B",
                            "Copy the entire document into the stack after every keypress.",
                            2,
                            "Simple and correct for tiny documents, but it gets heavy fast.",
                            "partial"),
                        opt("C",
                            "Store nothing on the stack; guess the previous text.",
                            1,
                            "Not reliable. Guesswork cannot bring back text the user deleted.",
                            "trap"),
                        opt("D",
                            "Only store the file name, never the edit.",
                            1,
                            "Not enough to reverse an edit.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "st_final",
                "Which design fits undo and redo in a local editor?",
                [
                    opt("A",
                        "An undo stack of actions that undo themselves, plus a redo "
                        "stack (or a history list with a marker).",
                        5,
                        "It matches last-in, first-out undo, redo, and clearing redo after a new edit.",
                        "best"),
                    opt("B",
                        "A single first-in, first-out queue of all actions forever.",
                        1,
                        "Wrong removal order for undo.",
                        "trap"),
                    opt("C",
                        "Only an array of characters with no history structure.",
                        2,
                        "You still need a history structure for multi-step undo.",
                        "partial"),
                    opt("D",
                        "Only a set of past texts with no order.",
                        1,
                        "Order is the whole point of undo.",
                        "trap"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "st_ref_trace",
                "Do A, do B, undo, do C. What should undo contain after C?",
                [
                    opt("A",
                        "A then C (B was undone and then dropped when C happened).",
                        5,
                        "Redo held B after undo. A new edit C clears redo, so undo has A, then C.",
                        "best"),
                    opt("B",
                        "A, B, and C, all still on undo.",
                        2,
                        "B should not stay on undo after it was undone and replaced by a new edit.",
                        "partial"),
                    opt("C",
                        "Only B.",
                        1,
                        "That does not match the sequence.",
                        "trap"),
                    opt("D",
                        "Empty always.",
                        1,
                        "A and C should still be undoable.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Undo newest first → last in, first out.",
            "One level → one position; many levels → a stack.",
            "Redo → a second stack or a marker; a new edit clears redo.",
            "Store small undo records, not a full copy every time.",
        ],
        common_misconceptions=[
            Misconception(
                "Undo should use a queue because actions happen in time order.",
                "Time order feels like a line.",
                "Undo removes actions in reverse time order.",
                "Separate the order you store items from the order undo needs.",
            ),
        ],
        candidates=[
            CandidateStructure(
                "Stack (+ redo stack)",
                "Last-in, first-out undo and redo",
                "Need oldest-first processing",
                is_strong_fit=True,
            ),
            CandidateStructure("Queue", "First-in, first-out waiting lines", "Undo button", is_common_trap=True),
            CandidateStructure("Array of chars only", "Document text", "History of actions", is_common_trap=True),
        ],
        tradeoff_discussion=(
            "Stacks match undo. Queues match fair waiting. Both hold a list of items; "
            "the difference is which end you remove from."
        ),
        instructor_notes="Physically stack plates. Students should feel LIFO before the word stack.",
        extension_challenge="How would multi-user undo on one shared document change this design?",
        dna=DecisionDNA(
            insertion=Intensity.HIGH,
            deletion=Intensity.HIGH,
            ordering=Intensity.HIGH,
            tags=["stack", "lifo", "unit-3"],
        ),
        algorithm_sketch=(
            "undo, redo = stacks\n"
            "do(a): apply a; push undo; clear redo\n"
            "undo: a=pop undo; invert a; push redo\n"
            "redo: a=pop redo; apply a; push undo"
        ),
        code_sketch='''undo_stack = []
redo_stack = []

def do(action):
    action.apply()
    undo_stack.append(action)
    redo_stack.clear()

def undo():
    if not undo_stack:
        return
    action = undo_stack.pop()
    action.invert()
    redo_stack.append(action)
''',
    )
    viz = {
        "st_setup_order": F(
            "undo pops the newest action",
            3,
            ["Act1", "Act2", "Act3"],
            cost=cost("O(1)", 1, "pop"),
            touched=[2],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 3), C=("O(1)", 1), D=("O(n)", 3)),
            code=["undo_stack = [Act1, Act2, Act3]", "a = undo_stack.pop()   # Act3", "a.invert()"],
            outcomes={
                "A": {"items": ["Act1", "Act2"], "ops": 1, "cost": "O(1)"},
                "B": {"items": ["Act2", "Act3"], "ops": 3, "cost": "O(n)"},
                "D": {"ops": 3, "cost": "O(n)"},
            },
        ),
        "st_setup_not_fifo": F(
            "compare FIFO front vs LIFO top",
            3,
            ["Act1", "Act2", "Act3"],
            cost=cost("O(1)", 1, "pops"),
            touched=[0, 2],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 0)),
            code=["# FIFO: pop front (oldest)", "# LIFO: pop top (newest)", "undo = LIFO"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "st_s1": F(
            "one-level undo slot",
            1,
            ["Edit1"],
            cost=cost("O(1)", 1, "step"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 1), C=("O(1)", 1), D=("O(n)", 5)),
            code=["last = action", "undo(): action = last; last = None"],
            outcomes={"A": {"items": [], "ops": 1, "cost": "O(1)"}},
        ),
        "st_s2": F(
            "pop latest action on undo",
            3,
            ["Act1", "Act2", "Act3"],
            cost=cost("O(1)", 1, "pop"),
            touched=[2],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 3), C=("O(1)", 0), D=("O(1)", 1)),
            code=["action = undo_stack.pop()", "action.invert()", "redo_stack.append(action)"],
            outcomes={
                "A": {"items": ["Act1", "Act2"], "ops": 1, "cost": "O(1)"},
                "B": {"items": ["Act2", "Act3"], "ops": 3, "cost": "O(n)"},
            },
        ),
        "st_s3": F(
            "push undone action onto redo stack",
            1,
            ["Act3"],
            cost=cost("O(1)", 1, "push"),
            touched=[0],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 1), D=("O(1)", 1)),
            code=["redo_stack = []", "# undo: redo_stack.append(action)", "# new edit: redo_stack.clear()"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}, "B": {"items": [], "ops": 0, "cost": "O(1)"}},
        ),
        "st_s4": F(
            "push small inverse action",
            4,
            ["Act1", "Act2", "Act3", "Act4"],
            cost=cost("O(1)", 1, "push"),
            touched=[3],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 0), D=("O(1)", 0)),
            code=[
                "undo_stack.append(inverse)",
                "# inverse holds old text, not whole doc",
                "batch keystrokes -> one action",
            ],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "st_final": F(
            "choose undo/redo design",
            3,
            ["Act1", "Act2", "Act3"],
            cost=cost("O(1)", 1, "pop"),
            touched=[2],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 3), C=("O(1)", 1), D=("O(1)", 0)),
            code=["undo_stack.append(a)", "undo: a = undo_stack.pop()", "redo: a = redo_stack.pop()"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "st_ref_trace": F(
            "trace undo stack after do A, do B, undo, do C",
            2,
            ["A", "C"],
            cost=cost("O(1)", 1, "push"),
            touched=[1],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 0)),
            code=["do A: undo=[A]", "do B: undo=[A,B]", "undo B; do C: undo=[A,C]"],
            outcomes={
                "A": {"ops": 1, "cost": "O(1)"},
                "B": {"items": ["A", "B", "C"], "ops": 3, "cost": "O(1)"},
                "C": {"items": ["B"], "ops": 1, "cost": "O(1)"},
                "D": {"items": [], "ops": 0, "cost": "O(1)"},
            },
        ),
    }
    return apply_viz(case, viz)
