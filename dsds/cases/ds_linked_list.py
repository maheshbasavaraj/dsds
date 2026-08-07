"""Unit 2 — Linked lists. When middle insert matters more than index access."""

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
        id="ds_linked_list",
        title="Photo Album Strip",
        episode="Unit 2 · Linked lists",
        learning_objective=(
            "See when a linked list beats an array: insert/delete in the middle "
            "if you already hold the place, at the cost of slow access by position number."
        ),
        difficulty=2,
        decision_category=DecisionCategory.SEQUENTIAL_ACCESS,
        real_world_domain="Photo album editor",
        story=(
            "You build a simple photo album. Photos sit in a line: first, second, third. "
            "Users often insert a photo between two others, or remove one photo from the "
            "middle. They rarely ask for 'photo number 500' by index. You already saw "
            "that inserting in the middle of a plain block of slots forces many items to move."
        ),
        initial_problem=(
            "How should you store the ordered photos when middle insert and delete "
            "happen a lot, and jump-to-index is rare?"
        ),
        data_description=(
            "Each photo has an id and image data. Order is a sequence. Common jobs: "
            "go to next/previous, insert after the photo you are viewing, delete the "
            "current photo. Rare job: open photo number i without walking."
        ),
        operations=[
            Operation("next_photo", "Move to the next photo in order.", "hot-path", True),
            Operation("insert_after_current", "Insert a photo after the one on screen.", "hot-path"),
            Operation("delete_current", "Remove the photo on screen.", "common"),
            Operation("open_by_index", "Open the i-th photo by number.", "rare"),
        ],
        setup_decisions=[
            decision(
                "ll_setup_ops",
                "Which pair of jobs is most important here?",
                [
                    opt("A",
                        "Insert and delete at the place you are already looking at, plus move next/prev.",
                        5,
                        "Yes. Local edit in a sequence is the heart of this album problem.",
                        "best"),
                    opt("B",
                        "Jump to photo number i as the main hot path, with almost no inserts.",
                        2,
                        "That would favor an array again. Here insert/delete in the middle are common.",
                        "partial"),
                    opt("C",
                        "Only keep the single last photo the user added.",
                        1,
                        "An album needs the full ordered sequence, not one photo.",
                        "trap"),
                    opt("D",
                        "Only check whether a photo id was ever used, ignoring order.",
                        1,
                        "Membership alone is not an album order.",
                        "trap"),
                ],
            ),
            decision(
                "ll_setup_array_pain",
                "Why can a plain array hurt on this album?",
                [
                    opt("A",
                        "Every middle insert or delete may shift many photos in the block.",
                        5,
                        "That is the array cost you learned in Unit 1. Frequent middle edits make it painful.",
                        "best"),
                    opt("B",
                        "Arrays cannot store photos at all.",
                        1,
                        "They can. The issue is the cost of middle edits, not the type of data.",
                        "trap"),
                    opt("C",
                        "Arrays make next/prev impossible.",
                        1,
                        "Next/prev is easy on arrays with i+1 / i-1. Insert cost is the problem.",
                        "trap"),
                    opt("D",
                        "Arrays are always slower than every other structure for every job.",
                        2,
                        "Not true. Arrays are faster for index jumps. Here those jumps are rare.",
                        "partial"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Hold the current place",
                scale_hint="User is viewing one photo and edits there",
                narrative=(
                    "While a photo is on screen, you keep a handle to that place in the "
                    "sequence. Insert after it should not reshuffle the whole album."
                ),
                constraint="Insert after the current photo must not shift a large block of items.",
                best_path_summary="Nodes with next pointers; insert rewires a few links.",
                decision=decision(
                    "ll_s1",
                    "What storage idea avoids shifting a whole block on insert-after-current?",
                    [
                        opt("A",
                            "Store each photo in a node that points to the next node; insert by changing a few links.",
                            5,
                            "That is a singly linked list. Insert after a known node is O(1) link changes.",
                            "best"),
                        opt("B",
                            "Keep one big array and shift all later photos on every insert.",
                            2,
                            "Works, but this is the cost we are trying to avoid when inserts are common.",
                            "partial"),
                        opt("C",
                            "Store photos in a set with no order links.",
                            1,
                            "A set does not keep album order or next/prev.",
                            "trap"),
                        opt("D",
                            "Store only a stack of deleted photos.",
                            1,
                            "That helps undo maybe, not the main ordered album.",
                            "trap"),
                    ],
                    teaching_note="Linked list = sequence via pointers, not via moving a block.",
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Delete current",
                scale_hint="Remove the photo on screen",
                narrative=(
                    "Delete should also avoid shifting a large array block. You still "
                    "hold the current node (and for singly linked lists, often the previous)."
                ),
                constraint="Delete current should rewire links, not move all later photos.",
                forces_reconsideration_of="Array shift-delete",
                best_path_summary="Unlink the node; with singly linked list, keep prev or use tricks.",
                decision=decision(
                    "ll_s2",
                    "How does delete work in a linked list when you know the place?",
                    [
                        opt("A",
                            "Point the previous node at the next node, unlinking the current one.",
                            5,
                            "Yes. A few pointer updates. (Singly linked lists need prev or a careful walk.)",
                            "best"),
                        opt("B",
                            "Copy every later photo one slot left in a big array.",
                            2,
                            "That is array delete. Fine sometimes, not the linked-list lesson.",
                            "partial"),
                        opt("C",
                            "Delete is impossible without rebuilding the whole album from scratch every time.",
                            1,
                            "Link rewiring is enough for a list.",
                            "trap"),
                        opt("D",
                            "You must sort all photo ids after every delete.",
                            1,
                            "Order is already the chain order; no sort required for delete.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Jump to photo number 200",
                scale_hint="Rare 'go to index' feature",
                narrative=(
                    "Product adds a rare jump: open the 200th photo. On a linked list "
                    "you start at the head and walk 200 steps."
                ),
                constraint="Index jump is allowed to be slower; it is rare.",
                forces_reconsideration_of="Expecting O(1) index on a plain linked list",
                best_path_summary="Accept O(n) index on linked list, or keep an array if jumps dominate.",
                decision=decision(
                    "ll_s3",
                    "What is true about open_by_index on a plain linked list?",
                    [
                        opt("A",
                            "You walk from the start about i steps; it is slower than an array index.",
                            5,
                            "Correct. No direct slot i. That is the trade for cheap middle insert.",
                            "best"),
                        opt("B",
                            "Linked lists always open index i in one step like arrays.",
                            1,
                            "They do not, unless you add extra index structures.",
                            "trap"),
                        opt("C",
                            "Index access is impossible; the program must crash.",
                            1,
                            "It is possible by walking; just not cheap.",
                            "trap"),
                        opt("D",
                            "Index access is free only if the list is empty.",
                            2,
                            "Empty is a special case. For length n, cost grows with i.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Choose for this product",
                scale_hint="Inserts common · index rare",
                narrative="You must pick the main structure for the album sequence.",
                constraint="Optimize for insert/delete at cursor; accept slower rare index jumps.",
                best_path_summary="Linked list (or similar node chain) as the sequence backbone.",
                decision=decision(
                    "ll_s4",
                    "Best primary structure for this album?",
                    [
                        opt("A",
                            "A linked list of photo nodes with next (and maybe prev) links.",
                            5,
                            "Matches hot insert/delete at current place and next/prev moves.",
                            "best"),
                        opt("B",
                            "Only a dynamic array, accepting frequent big shifts.",
                            2,
                            "Simpler code, but fights the stated hot path of middle edits.",
                            "partial"),
                        opt("C",
                            "Only a hash map from photo id to image, with no sequence links.",
                            1,
                            "You lose a single album order and next/prev unless you add more structure.",
                            "trap"),
                        opt("D",
                            "Only a max-heap of photos by file size.",
                            1,
                            "Heap order is by priority, not the user's album order.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "ll_final",
                "When should you prefer a linked list over an array?",
                [
                    opt("A",
                        "When you often insert/delete at a known place in a sequence, and rarely need jump-to-index.",
                        5,
                        "Classic linked-list win condition.",
                        "best"),
                    opt("B",
                        "When you mostly need item number i and almost never edit the middle.",
                        1,
                        "That is the array case from Unit 1.",
                        "trap"),
                    opt("C",
                        "When you only need fast search by key with no order.",
                        2,
                        "That is closer to a hash map.",
                        "partial"),
                    opt("D",
                        "Always, because linked lists are always better than arrays.",
                        1,
                        "No structure wins all jobs. Arrays win many common cases.",
                        "trap"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "ll_ref_trade",
                "You gain cheap middle insert. What did you give up compared to an array?",
                [
                    opt("A",
                        "Cheap jump to position i and tight packed memory scans.",
                        5,
                        "Pointer chasing vs contiguous slots. That is the core trade.",
                        "best"),
                    opt("B",
                        "The ability to store more than one photo.",
                        1,
                        "Lists store many nodes.",
                        "trap"),
                    opt("C",
                        "Nothing; linked lists beat arrays on every operation.",
                        1,
                        "False. Index access and scan locality often favor arrays.",
                        "trap"),
                    opt("D",
                        "Only the ability to delete, which lists cannot do.",
                        1,
                        "Lists delete well when you hold the place.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Hot path = insert/delete at cursor + next.",
            "Array middle edit shifts many items.",
            "Node + next pointer rewires locally.",
            "Index becomes O(n) walk — acceptable if rare.",
        ],
        common_misconceptions=[
            Misconception(
                "Linked lists are always faster.",
                "They are taught after arrays as 'better'.",
                "They win on specific operations only.",
                "Compare the hot operations.",
            ),
        ],
        candidates=[
            CandidateStructure(
                "Singly/doubly linked list",
                "Cursor insert/delete, sequential walk",
                "Frequent random index access",
                is_strong_fit=True,
            ),
            CandidateStructure(
                "Dynamic array",
                "Index + append heavy workloads",
                "Many middle inserts",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Hash map only",
                "Key lookup",
                "Ordered album sequence",
                is_common_trap=True,
            ),
        ],
        tradeoff_discussion=(
            "Linked lists buy local insert/delete. Arrays buy index speed and cache-friendly "
            "scans. Pick from the hot operations, not from fashion."
        ),
        instructor_notes="Compare directly to Unit 1. Students should feel the trade, not memorize a slogan.",
        extension_challenge="When would a doubly linked list help more than a singly linked list in this album?",
        dna=DecisionDNA(
            insertion=Intensity.HIGH,
            deletion=Intensity.HIGH,
            sequential_scan=Intensity.HIGH,
            lookup=Intensity.LOW,
            ordering=Intensity.HIGH,
            tags=["linked-list", "unit-2"],
        ),
        algorithm_sketch=(
            "node = {photo, next}\n"
            "insert_after(cur, new): new.next = cur.next; cur.next = new\n"
            "delete_after(prev): prev.next = prev.next.next\n"
            "index i: walk from head i times"
        ),
        code_sketch='''class Node:
    def __init__(self, photo):
        self.photo = photo
        self.next = None

def insert_after(cur: Node, photo) -> Node:
    n = Node(photo)
    n.next = cur.next
    cur.next = n
    return n
''',
    )
