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
    return Case(
        id="ds_stack",
        title="Undo Typing",
        episode="Unit 3 · Stacks",
        learning_objective=(
            "Recognize last-in, first-out access: undo the latest action first. "
            "See why a queue (first-in, first-out) is the wrong default for undo."
        ),
        difficulty=3,
        decision_category=DecisionCategory.UNDO_HISTORY,
        real_world_domain="Text editor undo",
        story=(
            "You add Undo to a tiny text editor. The user types, deletes, and formats. "
            "When they press Undo, the latest change should reverse first. Then they may "
            "undo again, and later redo. You already practiced ordered lists; now the "
            "key is which end you remove from, not only how items sit in memory."
        ),
        initial_problem=(
            "How should you store past actions so Undo always reverses the most recent "
            "remaining action?"
        ),
        data_description=(
            "Each action can be done and undone (for example: insert text, delete text). "
            "Undo reverses the newest action first. Redo brings back something you just undid. "
            "A new edit after undo clears the redo path."
        ),
        operations=[
            Operation("do_action", "User makes an edit.", "hot-path"),
            Operation("undo", "Reverse the most recent action still active.", "hot-path", True),
            Operation("redo", "Re-apply an action you undid.", "common"),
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
                "Why is a first-in, first-out line a poor default for undo?",
                [
                    opt("A",
                        "Because it would undo the oldest action first, which is not what users expect.",
                        5,
                        "FIFO is great for waiting lines, not for undo.",
                        "best"),
                    opt("B",
                        "Because a queue cannot store more than one item.",
                        1,
                        "Queues can store many items. The problem is the order of removal.",
                        "trap"),
                    opt("C",
                        "Because undo must never reverse anything.",
                        1,
                        "Undo exists to reverse actions.",
                        "trap"),
                    opt("D",
                        "Because FIFO and LIFO are the same order.",
                        1,
                        "They are opposite ends.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="One-level undo only",
                scale_hint="MVP: undo just the last send/edit once",
                narrative="First version only undoes the single last action. No multi-step history yet.",
                constraint="Only one undo step. Keep the design as small as possible.",
                best_path_summary="One slot holding the last action is enough.",
                decision=decision(
                    "st_s1",
                    "Simplest correct design for one-level undo?",
                    [
                        opt("A",
                            "Keep a single 'last action' record; clear it after undo.",
                            5,
                            "One level needs one slot. Do not build a tall stack before you need depth.",
                            "best"),
                        opt("B",
                            "Build a complex multi-user history graph on day one.",
                            2,
                            "Too much for one-level undo. Extra machinery without a requirement.",
                            "partial"),
                        opt("C",
                            "Use a queue so the oldest edit undoes first.",
                            1,
                            "Wrong order for undo.",
                            "trap"),
                        opt("D",
                            "Store nothing; undo always reloads the whole file from disk.",
                            2,
                            "Possible but heavy and still needs a prior version to load.",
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
                forces_reconsideration_of="Single last-action slot",
                best_path_summary="Stack of actions (or inverse commands).",
                decision=decision(
                    "st_s2",
                    "What structure matches multi-step undo order?",
                    [
                        opt("A",
                            "A stack: push when the user does an action; pop and reverse on undo.",
                            5,
                            "LIFO stack is the standard model for undo history.",
                            "best"),
                        opt("B",
                            "A queue: push at the back; undo from the front (oldest).",
                            1,
                            "Oldest-first is the opposite of undo.",
                            "trap"),
                        opt("C",
                            "A set of actions with no order.",
                            1,
                            "Without order you cannot know which action is latest.",
                            "trap"),
                        opt("D",
                            "Only a hash map from action id to action, ignoring time order.",
                            2,
                            "Maps help find by id, but undo still needs a newest-first order on top.",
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
                constraint="Support redo; a new do after undo clears the future path.",
                forces_reconsideration_of="Single stack that only pops forever",
                best_path_summary="Undo stack + redo stack (or one list with a cursor).",
                decision=decision(
                    "st_s3",
                    "Where do undone actions go so redo can find them?",
                    [
                        opt("A",
                            "Push them onto a second stack (redo); clear redo when the user does a new edit.",
                            5,
                            "Two stacks (or list + cursor) give undo/redo with the usual editor rule.",
                            "best"),
                        opt("B",
                            "Throw undone actions away; redo is impossible by design.",
                            1,
                            "That drops the redo requirement.",
                            "trap"),
                        opt("C",
                            "Put undone actions at the bottom of the undo stack in random order.",
                            2,
                            "Messy order makes redo rules hard to get right.",
                            "partial"),
                        opt("D",
                            "Move them into a queue and redo from the oldest forever.",
                            1,
                            "Wrong order again for typical redo.",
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
                forces_reconsideration_of="Full document snapshot on every key",
                best_path_summary="Store inverse commands (or small diffs); batch typing.",
                decision=decision(
                    "st_s4",
                    "Better stack contents for memory?",
                    [
                        opt("A",
                            "Store small action records that know how to undo themselves; batch many keystrokes into one action.",
                            5,
                            "Command / inverse actions keep history smaller than full copies every time.",
                            "best"),
                        opt("B",
                            "Copy the entire document into the stack after every keypress.",
                            2,
                            "Simple and correct for tiny docs; gets heavy fast.",
                            "partial"),
                        opt("C",
                            "Store nothing on the stack; guess the previous text.",
                            1,
                            'Not reliable.  Think about the access order this option would create.',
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
                "Best overall design for local editor undo/redo?",
                [
                    opt("A",
                        "Undo stack of inverse actions plus a redo stack (or history list + cursor).",
                        5,
                        "Matches LIFO undo, redo, and clear-future-on-new-edit.",
                        "best"),
                    opt("B",
                        "A single FIFO queue of all actions forever.",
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
                        "Redo held B after undo; new do C clears redo; undo has A, then C.",
                        "best"),
                    opt("B",
                        "A, B, and C all still on undo.",
                        2,
                        "B should not remain on undo after it was undone and replaced by a new branch.",
                        "partial"),
                    opt("C",
                        "Only B.",
                        1,
                        "Does not match the sequence.",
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
            "Undo newest first → LIFO.",
            "One level → one slot; many levels → stack.",
            "Redo → second stack / cursor; new edit clears future.",
            "Store inverses or diffs, not only giant snapshots.",
        ],
        common_misconceptions=[
            Misconception(
                "Undo should use a queue because actions happen in time order.",
                "Time order feels like a line.",
                "Removal order for undo is reverse time order.",
                "Separate storage order from undo order.",
            ),
        ],
        candidates=[
            CandidateStructure("Stack (+ redo stack)", "LIFO undo/redo", "Need oldest-first processing", is_strong_fit=True),
            CandidateStructure("Queue", "FIFO waiting lines", "Undo button", is_common_trap=True),
            CandidateStructure("Array of chars only", "Document text", "History of actions", is_common_trap=True),
        ],
        tradeoff_discussion=(
            "Stacks match undo. Queues match fair waiting. Same 'list of items', different end you remove from."
        ),
        instructor_notes="Physically stack plates. Students should feel LIFO before the word stack.",
        extension_challenge="How would multi-user undo on one shared doc change this design?",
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
