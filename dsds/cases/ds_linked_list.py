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
    from dsds.web.vizspec import linked_list_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_linked_list",
        title="Photo Album Strip",
        episode="Unit 2 · Linked lists",
        learning_objective=(
            "See when a linked list (items joined by pointers) beats an array: insert "
            "or delete in the middle when you already hold the place, at the cost of "
            "slow lookup by position."
        ),
        objectives=[
            "Tell when a linked list beats an array: adding or removing in the middle.",
            "Name the cost of a linked list: finding the 10th item means walking.",
            "Choose pointers over a reshuffle when you already hold the spot.",
        ],
        difficulty=2,
        decision_category=DecisionCategory.SEQUENTIAL_ACCESS,
        real_world_domain="Photo album editor",
        structure="linked_list",
        story=(
            "You build a simple photo album. Photos sit in a line: first, second, third. "
            "Users often insert a photo between two others, or remove one from the "
            "middle. They rarely ask for 'photo number 500' by position. You already saw "
            "that inserting in the middle of an array forces many photos to move."
        ),
        initial_problem=(
            "How should you store the ordered photos when inserting and deleting in the "
            "middle happen a lot, and jumping to a position number is rare?"
        ),
        data_description=(
            "Each photo has an id and image data. The order is a sequence. Common jobs: "
            "go to the next or previous photo, insert after the photo you are viewing, "
            "delete the current photo. Rare job: open photo number i without walking."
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
                        "Insert and delete at the place you are already looking at, plus move next and previous.",
                        5,
                        "Yes. Editing at the current place in a sequence is the heart of this album problem.",
                        "best"),
                    opt("B",
                        "Jump to photo number i as the main job, with almost no inserts.",
                        2,
                        "That would favor an array again. Here middle insert and delete are common.",
                        "partial"),
                    opt("C",
                        "Only keep the single last photo the user added.",
                        1,
                        "An album needs the full ordered sequence, not one photo.",
                        "trap"),
                    opt("D",
                        "Only check whether a photo id was ever used, ignoring order.",
                        1,
                        "Knowing a photo exists is not enough to keep album order.",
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
                        "Arrays make next and previous impossible.",
                        1,
                        "Next and previous are easy on an array using i+1 and i-1. Insert cost is the problem.",
                        "trap"),
                    opt("D",
                        "Arrays are always slower than every other structure for every job.",
                        2,
                        "Not true. Arrays are faster for jumps by position. Here those jumps are rare.",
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
                    "While a photo is on screen, you keep track of that place in the "
                    "album. Inserting after it should not reshuffle the whole album."
                ),
                constraint="Inserting after the current photo must not shift a large block of items.",
                best_path_summary="Each node has a next pointer; inserting changes a few links.",
                decision=decision(
                    "ll_s1",
                    "Which storage idea avoids shifting a whole block when you insert after the current photo?",
                    [
                        opt("A",
                            "Store each photo in a node with a pointer (arrow) to the next node; "
                            "insert by changing a few links.",
                            5,
                            "That is a singly linked list. Inserting after a node you hold takes O(1) link changes.",
                            "best"),
                        opt("B",
                            "Keep one big array and shift all later photos on every insert.",
                            2,
                            "Works, but this is the cost we want to avoid when inserts are common.",
                            "partial"),
                        opt("C",
                            "Store photos in a set with no order links.",
                            1,
                            "A set does not keep album order or next and previous.",
                            "trap"),
                        opt("D",
                            "Store only a stack of deleted photos.",
                            1,
                            "That may help with undo, not with the main ordered album.",
                            "trap"),
                    ],
                    teaching_note="A linked list keeps order with pointers instead of moving a whole block.",
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Delete current",
                scale_hint="Remove the photo on screen",
                narrative=(
                    "Delete should also avoid shifting a large block of photos. You still "
                    "hold the current node (one item in the chain), and in a singly linked "
                    "list often the one before it."
                ),
                constraint="Delete current should change a few links, not move all later photos.",
                forces_reconsideration_of="Array delete that shifts items",
                best_path_summary="Unlink the node. In a singly linked list, keep the previous node or walk carefully.",
                decision=decision(
                    "ll_s2",
                    "How do you delete a photo from a linked list when you already hold its node?",
                    [
                        opt("A",
                            "Point the previous node at the next node, which unlinks the current one.",
                            5,
                            "Yes, a few pointer updates. A singly linked list needs the "
                            "previous node, or a careful walk.",
                            "best"),
                        opt("B",
                            "Copy every later photo one position left in a big array.",
                            2,
                            "That is how an array deletes. It works sometimes, but it is not the linked-list idea.",
                            "partial"),
                        opt("C",
                            "Delete is impossible without rebuilding the whole album from scratch every time.",
                            1,
                            "Changing a couple of links is enough for a linked list.",
                            "trap"),
                        opt("D",
                            "You must sort all photo ids after every delete.",
                            1,
                            "Order is already the chain order. No sort is needed for a delete.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Jump to photo number 200",
                scale_hint="Rare 'go to a number' feature",
                narrative=(
                    "The product adds a rare jump: open the 200th photo. On a linked list "
                    "you start at the head (first node) and walk about 200 steps."
                ),
                constraint="A jump by position is allowed to be slower, because it is rare.",
                forces_reconsideration_of="Expecting O(1) lookup by position on a plain linked list",
                best_path_summary=(
                    "Accept O(n) lookup by position on a linked list, or keep an array if jumps are common."
                ),
                decision=decision(
                    "ll_s3",
                    "How do you open the i-th photo in a plain linked list?",
                    [
                        opt("A",
                            "You walk from the start about i steps, which is slower than an array lookup.",
                            5,
                            "Correct. There is no direct jump to position i. That is the price of cheap middle insert.",
                            "best"),
                        opt("B",
                            "A linked list always opens position i in one step, like an array.",
                            1,
                            "It does not, unless you add extra structures to help lookups.",
                            "trap"),
                        opt("C",
                            "Looking up by position is impossible; the program must crash.",
                            1,
                            "It is possible by walking. It is just not cheap.",
                            "trap"),
                        opt("D",
                            "Looking up by position is free only if the list is empty.",
                            2,
                            "An empty list is a special case. For a list of length n, the cost grows with i.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Choose for this product",
                scale_hint="Inserts common · position jumps rare",
                narrative="You must pick the main structure for the album sequence.",
                constraint="Optimize for insert and delete at the current photo. Accept slower rare jumps by position.",
                best_path_summary="A linked list (a chain of nodes) as the main structure for the album.",
                decision=decision(
                    "ll_s4",
                    "Which structure should be the main one for this album?",
                    [
                        opt("A",
                            "A linked list of photo nodes with next (and maybe previous) links.",
                            5,
                            "It matches frequent insert and delete at the current photo, plus next and previous moves.",
                            "best"),
                        opt("B",
                            "Only an array that can grow, accepting frequent big shifts.",
                            2,
                            "Simpler code, but it fights the main need: frequent middle edits.",
                            "partial"),
                        opt("C",
                            "Only a hash map from photo id to image, with no links between photos.",
                            1,
                            "You lose a single album order and next and previous, unless you add more structure.",
                            "trap"),
                        opt("D",
                            "Only a heap of photos by file size (largest file on top).",
                            1,
                            "A heap orders by priority, not by the user's album order.",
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
                        "When you often insert or delete at a known place in a sequence, "
                        "and rarely need jumps by position.",
                        5,
                        "This is the classic case where a linked list wins.",
                        "best"),
                    opt("B",
                        "When you mostly need item number i and almost never edit the middle.",
                        1,
                        "That is the array case from Unit 1.",
                        "trap"),
                    opt("C",
                        "When you only need fast lookup by key with no order.",
                        2,
                        "That is closer to a hash map (a table that finds items by key).",
                        "partial"),
                    opt("D",
                        "Always, because linked lists are always better than arrays.",
                        1,
                        "No structure wins every job. Arrays win many common cases.",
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
                        "Cheap jump to position i and memory laid out in one block for fast scans.",
                        5,
                        "Following pointers versus reading one block of items. That is the core trade.",
                        "best"),
                    opt("B",
                        "The ability to store more than one photo.",
                        1,
                        "A linked list stores many nodes.",
                        "trap"),
                    opt("C",
                        "Nothing; linked lists beat arrays on every operation.",
                        1,
                        "False. Lookup by position and fast scans in order often favor arrays.",
                        "trap"),
                    opt("D",
                        "Only the ability to delete, which linked lists cannot do.",
                        1,
                        "Linked lists delete well when you already hold the place.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Main jobs: insert and delete at the current photo, plus next.",
            "A middle edit in an array shifts many items.",
            "A node with a next pointer changes only a few links.",
            "Lookup by position becomes an O(n) walk, acceptable if rare.",
        ],
        common_misconceptions=[
            Misconception(
                "Linked lists are always faster.",
                "They are taught after arrays as if they were better.",
                "They win on specific operations only.",
                "Compare the operations you do most.",
            ),
        ],
        candidates=[
            CandidateStructure(
                "Linked list",
                "Insert and delete at the current place, walking in order",
                "Frequent lookup by position",
                is_strong_fit=True,
            ),
            CandidateStructure(
                "Array that can grow",
                "Frequent lookup by position and adding at the end",
                "Many middle inserts",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Hash map only",
                "Lookup by key",
                "Ordered album sequence",
                is_common_trap=True,
            ),
        ],
        tradeoff_discussion=(
            "Linked lists buy cheap insert and delete at a place you already hold. "
            "Arrays buy fast lookup by position and fast reads in one block. Pick from "
            "the jobs you do most, not from fashion."
        ),
        instructor_notes="Compare directly to Unit 1. Students should feel the trade, not memorize a slogan.",
        extension_challenge=(
            "When would a doubly linked list (links forward and back) help more than "
            "a singly linked list in this album?"
        ),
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
    photos = ["P1", "P2", "P3", "P4", "P5"]
    viz = {
        "ll_setup_ops": F(
            "insert photo after current node",
            5,
            photos,
            cost=cost("O(1)", 2, "links"),
            touched=[2],
            option_costs=oc(A=("O(1)", 2), B=("O(n)", 5), C=("O(1)", 1), D=("O(1)", 1)),
            code=["new = Node(P6)", "new.next = cur.next", "cur.next = new"],
            outcomes={
                "A": {
                    "items": ["P1", "P2", "P3", "P6", "P4", "P5"],
                    "ops": 2,
                    "cost": "O(1)",
                }
            },
        ),
        "ll_setup_array_pain": F(
            "middle insert in an array shifts",
            5,
            photos,
            cost=cost("O(n)", 3, "shifts"),
            touched=[2, 3, 4],
            option_costs=oc(A=("O(n)", 3), B=("O(1)", 0), C=("O(1)", 0), D=("O(n)", 5)),
            code=[
                "arr.insert(2, P6)",
                "# items after index 2 move right",
                "for i in range(n, 2, -1): arr[i] = arr[i-1]",
            ],
            outcomes={
                "A": {
                    "items": ["P1", "P2", "P6", "P3", "P4", "P5"],
                    "ops": 3,
                    "cost": "O(n)",
                }
            },
        ),
        "ll_s1": F(
            "insert P6 after node P2",
            4,
            ["P1", "P2", "P3", "P4"],
            cost=cost("O(1)", 2, "links"),
            touched=[1],
            option_costs=oc(A=("O(1)", 2), B=("O(n)", 4), C=("O(1)", 1), D=("O(1)", 1)),
            code=["new = Node(P6)", "new.next = cur.next", "cur.next = new"],
            outcomes={
                "A": {
                    "items": ["P1", "P2", "P6", "P3", "P4"],
                    "ops": 2,
                    "cost": "O(1)",
                }
            },
        ),
        "ll_s2": F(
            "delete node P3 at index 2",
            5,
            photos,
            cost=cost("O(1)", 1, "link"),
            touched=[1, 2],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 3), C=("O(1)", 1), D=("O(1)", 0)),
            code=["prev.next = cur.next", "cur.next = None", "size -= 1"],
            outcomes={
                "A": {
                    "items": ["P1", "P2", "P4", "P5"],
                    "ops": 1,
                    "cost": "O(1)",
                }
            },
        ),
        "ll_s3": F(
            "walk from head to index 3",
            6,
            ["P1", "P2", "P3", "P4", "P5", "P6"],
            cost=cost("O(n)", 3, "hops"),
            touched=[0, 1, 2, 3],
            option_costs=oc(A=("O(n)", 3), B=("O(1)", 1), C=("O(1)", 0), D=("O(1)", 0)),
            code=["cur = head", "for step in range(3):", "    cur = cur.next"],
            outcomes={"A": {"ops": 3, "cost": "O(n)"}},
        ),
        "ll_s4": F(
            "choose primary structure for album",
            5,
            photos,
            cost=cost("O(1)", 2, "links"),
            touched=[2],
            option_costs=oc(A=("O(1)", 2), B=("O(n)", 4), C=("O(1)", 1), D=("O(1)", 0)),
            code=["insert_after(cur, x)  -> O(1)", "delete_after(prev)    -> O(1)", "open_by_index(i)      -> O(n)"],
            outcomes={"A": {"ops": 2, "cost": "O(1)"}},
        ),
        "ll_final": F(
            "choose linked list over array",
            5,
            photos,
            cost=cost("O(1)", 2, "links"),
            touched=[],
            option_costs=oc(A=("O(1)", 2), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 0)),
            code=[
                "# middle insert/delete at a known node",
                "cur.next = new        # O(1)",
                "# jump-to-index i     -> O(n) walk",
            ],
            outcomes={"A": {"ops": 2, "cost": "O(1)"}},
        ),
        "ll_ref_trade": F(
            "trade index speed for local edits",
            5,
            photos,
            cost=cost("O(n)", 3, "hops"),
            touched=[2],
            option_costs=oc(A=("O(n)", 3), B=("O(1)", 1), C=("O(1)", 0), D=("O(1)", 0)),
            code=["# linked: insert at node O(1)", "# array:  jump to index O(1)", "# linked: jump to index O(n)"],
            outcomes={"A": {"ops": 3, "cost": "O(n)"}},
        ),
    }
    return apply_viz(case, viz)
