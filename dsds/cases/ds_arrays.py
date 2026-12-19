"""Unit 1 — Arrays / dynamic lists. First structure in the track."""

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
    from dsds.web.vizspec import array_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_arrays",
        title="Class Marks List",
        episode="Unit 1 · Arrays",
        learning_objective=(
            "See when a simple ordered list (array / dynamic array) is the right tool: "
            "index access, append, scan. Learn what gets slow when you insert or delete "
            "in the middle."
        ),
        difficulty=1,
        decision_category=DecisionCategory.RANDOM_ACCESS,
        secondary_categories=[DecisionCategory.SEQUENTIAL_ACCESS],
        real_world_domain="School marks sheet",
        structure="array",
        story=(
            "You help a teacher keep marks for one class. At first there are only a few "
            "students. You need to store each mark in order (by roll number), show the "
            "mark for one student quickly, and later print the whole list. You will "
            "choose how to store the numbers so these jobs stay easy."
        ),
        initial_problem=(
            "How should you store the marks so you can find one student's mark by "
            "position, add a new mark at the end, and walk through all marks?"
        ),
        data_description=(
            "Each student has a roll number (0, 1, 2, …) and a mark. Order by roll "
            "number matters. You mostly read one mark by roll number, add a new student "
            "at the end, or print all marks from first to last."
        ),
        operations=[
            Operation("get_by_roll", "Get the mark for roll number i.", "hot-path", True),
            Operation("add_at_end", "Add a new student mark at the end of the list.", "common"),
            Operation("print_all", "Print every mark from start to end.", "common"),
            Operation("insert_middle", "Insert a late student into the middle of the order.", "rare"),
        ],
        setup_decisions=[
            decision(
                "ar_setup_need",
                "What do you need most often in this marks list?",
                [
                    opt("A",
                        "Find the mark for a known roll number (position) quickly, and walk the list in order.",
                        5,
                        "Yes. Position access and ordered scan are the main jobs. That points toward a list with indexes.",
                        "best"),
                    opt("B",
                        "Always find the single highest mark only, and never look up a roll number.",
                        2,
                        "Highest mark can matter later, but the teacher also needs each roll number and the full ordered list.",
                        "partial"),
                    opt("C",
                        "Only store unique marks and throw away who scored what.",
                        1,
                        "You must keep who scored what. Unique values alone lose the student link.",
                        "trap"),
                    opt("D",
                        "Only reverse the last change the teacher made (undo).",
                        2,
                        "Undo is a different problem. Here the main jobs are store, look up by position, and list all.",
                        "partial"),
                ],
                teaching_note="Name the access pattern first: by position, in order, or by name/key?",
            ),
            decision(
                "ar_setup_index",
                "Roll numbers are 0, 1, 2, … in a row. What does that suggest?",
                [
                    opt("A",
                        "Each mark can sit in a slot numbered the same way as the roll number.",
                        5,
                        "That is index access. Slot i holds roll i. Looking up is direct.",
                        "best"),
                    opt("B",
                        "You must always start from the first student and walk one by one, even for roll 40.",
                        2,
                        "You can walk from the start, but with slots you do not have to for a known roll number.",
                        "partial"),
                    opt("C",
                        "Roll numbers cannot be used as positions at all.",
                        1,
                        "When roll numbers are dense 0..n-1, they map cleanly to positions.",
                        "trap"),
                    opt("D",
                        "You should store marks as separate variables mark0, mark1, mark2 by hand.",
                        2,
                        "That does not scale when the class grows. A list of slots is the same idea, automated.",
                        "partial"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Small class",
                scale_hint="About 10 students",
                narrative=(
                    "The class is small. You need something simple that keeps order and "
                    "lets you open any roll number."
                ),
                constraint="Keep it simple. Fast lookup by roll number. Easy to print in order.",
                best_path_summary="Use a dynamic array / list of marks in roll order.",
                decision=decision(
                    "ar_s1",
                    "Best way to store the marks for this small class?",
                    [
                        opt("A",
                            "A list (array) of marks in roll order, so marks[i] is roll i.",
                            5,
                            "Simple and fits get-by-position, append, and print-all.",
                            "best"),
                        opt("B",
                            "A stack of marks (only touch the last one you added).",
                            2,
                            "A stack hides older marks. You cannot open roll 3 directly.",
                            "partial"),
                        opt("C",
                            "A set of marks that only stores each number once.",
                            1,
                            "Sets drop duplicates and ignore roll order. Two students can share a mark.",
                            "trap"),
                        opt("D",
                            "A chain of nodes where each node points to the next (linked list), with no index.",
                            3,
                            "Works for walking in order, but get-by-roll needs a walk from the start. An array is a better first fit here.",
                            "partial"),
                    ],
                    teaching_note="When you need slot i often, an array is the natural first choice.",
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Class grows",
                scale_hint="About 40 students · add new students at the end",
                narrative=(
                    "New students join. You add them at the end of the roll list. "
                    "You still look up by roll number often."
                ),
                constraint="Adding at the end must stay cheap. Lookup by roll must stay cheap.",
                forces_reconsideration_of="Fixed-size only storage with no room to grow",
                best_path_summary="Dynamic array that grows; append at end is amortized cheap.",
                decision=decision(
                    "ar_s2",
                    "How should the list grow when a student is added at the end?",
                    [
                        opt("A",
                            "Use a growable list (dynamic array): when full, make a bigger block and copy once, then append.",
                            5,
                            "This is how Python lists and similar arrays work. Append is cheap on average; index lookup stays O(1).",
                            "best"),
                        opt("B",
                            "Make a brand new list one slot bigger and copy every time you add one student.",
                            2,
                            "Correct but slower than growing by a bigger jump (doubling). Still an array idea, just a weaker growth plan.",
                            "partial"),
                        opt("C",
                            "Stop using positions and only walk a linked chain for every lookup.",
                            2,
                            "You can grow a chain easily, but you lose cheap get-by-roll.",
                            "partial"),
                        opt("D",
                            "Refuse new students once the first block is full.",
                            1,
                            "The product must accept new students. Growth is required.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Insert in the middle",
                scale_hint="A student with roll 12 arrives late; others shift",
                narrative=(
                    "A transfer student must sit at roll 12. Everyone after them must "
                    "move one place to keep roll order."
                ),
                constraint="Insert in the middle while keeping one block of ordered marks.",
                forces_reconsideration_of="Only ever appending",
                best_path_summary="Array can insert mid-list but must shift elements — know the cost.",
                decision=decision(
                    "ar_s3",
                    "What is the honest cost of inserting into the middle of an array?",
                    [
                        opt("A",
                            "You must shift later marks one step to free a slot; that can touch many items.",
                            5,
                            "Correct. Middle insert/delete in an array is O(n) moves. Still fine if rare.",
                            "best"),
                        opt("B",
                            "Insert in the middle is always as cheap as append, with no shifting.",
                            1,
                            "Not for a plain array. Items after the hole must move.",
                            "trap"),
                        opt("C",
                            "You cannot insert at all; arrays are read-only forever.",
                            1,
                            "Arrays can insert; the issue is cost, not possibility.",
                            "trap"),
                        opt("D",
                            "Insert is free if you only store the new mark in a second separate array and never merge.",
                            2,
                            "That avoids shifting now but breaks one ordered roll list unless you merge later.",
                            "partial"),
                    ],
                    teaching_note="Arrays trade cheap index access for costly middle insert/delete.",
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Find average and max",
                scale_hint="End of term report",
                narrative=(
                    "The teacher wants the class average and the highest mark. "
                    "The list is already in roll order, not sorted by mark."
                ),
                constraint="Compute average and max from the stored marks.",
                best_path_summary="One linear scan over the array is enough.",
                decision=decision(
                    "ar_s4",
                    "How do you get average and highest mark from the array?",
                    [
                        opt("A",
                            "Walk the list once: keep a running sum and a running max.",
                            5,
                            "One scan does both. No extra structure needed for this job.",
                            "best"),
                        opt("B",
                            "You must sort the whole list by mark before you can find the max.",
                            2,
                            "Sorting works but is more work than one scan when you only need max and sum.",
                            "partial"),
                        opt("C",
                            "Only the last mark in the array can be the maximum.",
                            1,
                            "Order is by roll number, not by mark size.",
                            "trap"),
                        opt("D",
                            "Average needs a different data structure than a list of numbers.",
                            1,
                            "Average is sum/count over the same list.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "ar_final",
                "When is an array (list with indexes) the right main structure?",
                [
                    opt("A",
                        "When you often need item number i, append at the end, and scan in order — and middle insert is rare or acceptable to pay for.",
                        5,
                        "That is the array sweet spot.",
                        "best"),
                    opt("B",
                        "When you only ever need the most recently added item.",
                        2,
                        "That is closer to a stack pattern.",
                        "partial"),
                    opt("C",
                        "When you must look up by student name many times and names are not positions.",
                        2,
                        "Name lookup wants a map (hash map), not only an array of marks.",
                        "partial"),
                    opt("D",
                        "When every insert must be in the middle and must stay O(1) with no shifting.",
                        1,
                        "Plain arrays do not give O(1) middle insert.",
                        "trap"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "ar_ref_cost",
                "get_by_roll is cheap on an array. insert_middle is not. Why the difference?",
                [
                    opt("A",
                        "Because index i jumps straight to a memory slot, but opening a hole in the middle forces other items to move.",
                        5,
                        "Random access vs shifting. Same structure, different operations, different costs.",
                        "best"),
                    opt("B",
                        "Because insert is always slower than get in every data structure.",
                        2,
                        "Not true for all structures. Linked lists insert cheaply if you already sit at the node.",
                        "partial"),
                    opt("C",
                        "Because arrays cannot store numbers, only text.",
                        1,
                        "Arrays store any item type your language allows.",
                        "trap"),
                    opt("D",
                        "There is no difference; both are the same cost on arrays.",
                        1,
                        "They are not. This is a core array lesson.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Need position access and order → array/list.",
            "Append at end → dynamic array growth.",
            "Middle insert shifts items — know the cost.",
            "Max/average → one scan, no new structure required.",
        ],
        common_misconceptions=[
            Misconception(
                "Arrays never grow.",
                "Fixed-size arrays in some languages.",
                "Dynamic arrays grow (with occasional copy).",
                "Separate fixed buffer from growable list idea.",
            ),
            Misconception(
                "If I need max, I must not use an array.",
                "Heaps are taught for max.",
                "One scan finds max; heaps help when you repeatedly extract extremes under heavy updates.",
                "Match structure to the full set of operations.",
            ),
        ],
        candidates=[
            CandidateStructure(
                "Dynamic array / list",
                "Index access, append, ordered scan",
                "Many middle inserts/deletes",
                "get O(1), append amortized O(1), mid insert O(n)",
                is_strong_fit=True,
            ),
            CandidateStructure(
                "Linked list",
                "Many inserts if you hold a node pointer",
                "Frequent get-by-index",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Stack",
                "Only last-in access",
                "Random roll lookup",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Set",
                "Unique values, membership",
                "Ordered marks per roll",
                is_common_trap=True,
            ),
        ],
        tradeoff_discussion=(
            "Arrays give fast index access and good scan speed. They pay with shifting "
            "on middle insert/delete. Start here when positions matter."
        ),
        instructor_notes=(
            "First unit: celebrate the array. Do not rush to linked lists. "
            "Stress operation costs, not buzzwords."
        ),
        extension_challenge=(
            "Marks are sparse roll numbers (1001, 2040, 9002). Is a plain array still best?"
        ),
        dna=DecisionDNA(
            lookup=Intensity.HIGH,
            insertion=Intensity.MEDIUM,
            ordering=Intensity.HIGH,
            sequential_scan=Intensity.HIGH,
            tags=["array", "list", "unit-1"],
            notes="Index access + append + scan.",
        ),
        algorithm_sketch=(
            "marks = []  # dynamic array\n"
            "get(i): return marks[i]\n"
            "add_end(x): marks.append(x)\n"
            "insert(i,x): shift right from end down to i; marks[i]=x\n"
            "max/avg: one for-loop"
        ),
        code_sketch='''marks = [72, 81, 65]  # roll 0,1,2

def get_mark(roll: int) -> int:
    return marks[roll]

def add_student(mark: int) -> None:
    marks.append(mark)

def class_max() -> int:
    best = marks[0]
    for m in marks:
        if m > best:
            best = m
    return best
''',
    )
    marks = ["72", "65", "88", "91", "80", "70"]
    viz = {
        "ar_setup_need": F(
            "scan for position and order",
            6,
            marks,
            cost=cost("O(n)", 6, "scans"),
            touched=[],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 6), C=("O(1)", 1), D=("O(n)", 6)),
            code=["marks[i]          # direct slot", "for m in marks:    # ordered scan", "    visit(m)"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "ar_setup_index": F(
            "index access marks[3]",
            6,
            marks,
            cost=cost("O(1)", 1, "step"),
            touched=[3],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(n)", 6)),
            code=["i = 3", "return marks[i]    # one slot jump"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "ar_s1": F(
            "store marks in ordered slots",
            4,
            marks[:4],
            cost=cost("O(1)", 1, "slot"),
            touched=[],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(1)", 1), D=("O(n)", 4)),
            code=["marks = [72, 65, 88, 91]", "marks[2]           # roll 2 -> 88"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "ar_s2": F(
            "append mark 75 at end",
            5,
            ["72", "65", "88", "91", "80"],
            cost=cost("O(1)", 1, "writes"),
            touched=[4],
            pointers={"size": 5, "capacity": 8},
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 5), C=("O(n)", 5), D=("O(1)", 0)),
            code=["if size == capacity: grow()", "arr[size] = 75", "size += 1"],
            outcomes={
                "A": {
                    "items": ["72", "65", "88", "91", "80", "75"],
                    "pointers": {"size": 6, "capacity": 8},
                    "ops": 1,
                    "cost": "O(1)",
                },
                "B": {
                    "items": ["72", "65", "88", "91", "80", "75"],
                    "pointers": {"size": 6, "capacity": 8},
                    "ops": 5,
                    "cost": "O(n)",
                },
                "C": {
                    "items": ["72", "65", "88", "91", "80", "75"],
                    "pointers": {"size": 6, "capacity": 8},
                    "ops": 5,
                    "cost": "O(n)",
                },
                "D": {"ops": 0, "cost": "O(1)"},
            },
        ),
        "ar_s3": F(
            "insert 74 at index 2",
            6,
            marks,
            cost=cost("O(n)", 4, "shifts"),
            touched=[2, 3, 4, 5],
            option_costs=oc(A=("O(n)", 4), B=("O(1)", 0), C=("O(1)", 0), D=("O(1)", 1)),
            code=["for i in range(size, 2, -1):", "    arr[i] = arr[i-1]", "arr[2] = 74; size += 1"],
            outcomes={
                "A": {
                    "items": ["72", "65", "74", "88", "91", "80", "70"],
                    "ops": 4,
                    "cost": "O(n)",
                },
                "B": {"ops": 0, "cost": "O(1)"},
                "C": {"ops": 0, "cost": "O(1)"},
                "D": {"ops": 1, "cost": "O(1)"},
            },
        ),
        "ar_s4": F(
            "scan for max and average",
            6,
            marks,
            cost=cost("O(n)", 6, "compares"),
            touched=[0, 1, 2, 3, 4, 5],
            option_costs=oc(A=("O(n)", 6), B=("O(n log n)", 15), C=("O(1)", 1), D=("O(n)", 6)),
            code=["best = marks[0]; total = 0", "for m in marks:", "    total += m; best = max(best, m)"],
            outcomes={"A": {"ops": 6, "cost": "O(n)"}},
        ),
        "ar_final": F(
            "choose structure for marks",
            6,
            marks,
            cost=cost("O(1)", 1, "lookups"),
            touched=[],
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(n)", 6), D=("O(n)", 4)),
            code=["marks[i]          -> O(1)", "marks.append(x)    -> O(1)*", "insert(i, x)       -> O(n)"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "ar_ref_cost": F(
            "get(3) vs insert at index 3",
            6,
            marks,
            cost=cost("O(n)", 3, "shifts"),
            touched=[3, 4, 5],
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(1)", 0)),
            code=["marks[i]          # jump to slot i", "# opening a hole shifts later items", "for j in range(size, i, -1): arr[j] = arr[j-1]"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
    }
    return apply_viz(case, viz)
