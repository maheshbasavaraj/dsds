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
            "See when a simple ordered list is the right tool. An array (a list in "
            "numbered positions) stores items so you can read one by position. Learn why "
            "reading by position and adding at the end are fast, and why inserting in "
            "the middle is slow."
        ),
        objectives=[
            "Read a mark by its position in one step with an array.",
            "Explain why adding at the end is fast and inserting in the middle is slow.",
            "Choose a plain ordered list when that is all the job needs.",
        ],
        difficulty=1,
        decision_category=DecisionCategory.RANDOM_ACCESS,
        secondary_categories=[DecisionCategory.SEQUENTIAL_ACCESS],
        real_world_domain="School marks sheet",
        structure="array",
        story=(
            "You help a teacher keep marks for one class. At first there are only a few "
            "students. You store each mark in order by roll number. You often show one "
            "student's mark, add a new mark at the end, and print the whole list. You "
            "will choose how to store the numbers so these jobs stay easy."
        ),
        initial_problem=(
            "How should you store the marks so you can find one student's mark by its "
            "position in the list, add a new mark at the end, and read through all marks?"
        ),
        data_description=(
            "Each student has a roll number (0, 1, 2, …) and a mark. The order by roll "
            "number matters. Most of the time you read one mark by roll number, add a "
            "new student at the end, or print all marks from first to last."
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
                "What will you do most often with the marks list?",
                [
                    opt("A",
                        "Find the mark for a known roll number (its position) quickly, and read the list in order.",
                        5,
                        "Yes. Looking up a position and reading in order are the main jobs. "
                        "That points to a list with numbered positions.",
                        "best"),
                    opt("B",
                        "Always find the single highest mark only, and never look up a roll number.",
                        2,
                        "The highest mark may matter later, but the teacher also needs each "
                        "student's mark and the full list in order.",
                        "partial"),
                    opt("C",
                        "Only store unique marks and throw away who scored what.",
                        1,
                        "You must keep who scored what. Storing only unique values loses the link to each student.",
                        "trap"),
                    opt("D",
                        "Only reverse the last change the teacher made (undo).",
                        2,
                        "Undo is a different problem. Here the main jobs are storing, "
                        "looking up by position, and printing all.",
                        "partial"),
                ],
                teaching_note="Ask first how you will find items: by position, in order, or by name?",
            ),
            decision(
                "ar_setup_index",
                "Roll numbers are 0, 1, 2, … in a row. What does that suggest?",
                [
                    opt("A",
                        "Each mark can sit in a position numbered the same way as the roll number.",
                        5,
                        "That is index access: position i holds roll i, so a lookup jumps straight there.",
                        "best"),
                    opt("B",
                        "You must always start from the first student and walk one by one, even for roll 40.",
                        2,
                        "You can walk from the start, but with numbered positions you do "
                        "not have to for a known roll number.",
                        "partial"),
                    opt("C",
                        "Roll numbers cannot be used as positions at all.",
                        1,
                        "When roll numbers run 0..n-1 with no gaps, they map cleanly to positions.",
                        "trap"),
                    opt("D",
                        "You should store marks as separate variables mark0, mark1, mark2 by hand.",
                        2,
                        "That does not scale when the class grows. A list of numbered "
                        "positions is the same idea, automated.",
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
                best_path_summary="Use a list of marks in roll order that can grow when needed.",
                decision=decision(
                    "ar_s1",
                    "What is the best way to store the marks for this small class?",
                    [
                        opt("A",
                            "A list (array) of marks in roll order, so marks[i] is roll i.",
                            5,
                            "Simple, and it fits lookup by position, adding at the end, and printing all.",
                            "best"),
                        opt("B",
                            "A stack of marks (you can only touch the last one you added).",
                            2,
                            "A stack hides older marks. You cannot open roll 3 directly.",
                            "partial"),
                        opt("C",
                            "A set of marks that stores each number only once.",
                            1,
                            "A set drops repeated values and ignores roll order. Two students can share a mark.",
                            "trap"),
                        opt("D",
                            "A linked list: nodes in a chain, each with a pointer (arrow) to the next, and no index.",
                            3,
                            "Works for reading in order, but lookup by roll needs a walk "
                            "from the start. An array fits better here.",
                            "partial"),
                    ],
                    teaching_note="When you look up position i often, an array is the natural first choice.",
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
                forces_reconsideration_of="A fixed-size list with no room to grow",
                best_path_summary="A list that grows when full. Adding at the end is cheap on average, O(1).",
                decision=decision(
                    "ar_s2",
                    "How should the list grow when a student is added at the end?",
                    [
                        opt("A",
                            "Use a list that can grow: when full, make a bigger block and copy once, then add.",
                            5,
                            "This is how Python lists work. Adding at the end is cheap "
                            "on average, and lookup by position stays O(1).",
                            "best"),
                        opt("B",
                            "Make a brand new list one position bigger and copy everything each time you add.",
                            2,
                            "Correct, but slower than growing by a larger jump. It is "
                            "still an array idea with a weaker growth plan.",
                            "partial"),
                        opt("C",
                            "Stop using positions and walk a linked chain for every lookup.",
                            2,
                            "A chain grows easily, but you lose cheap lookup by roll number.",
                            "partial"),
                        opt("D",
                            "Refuse new students once the first block is full.",
                            1,
                            "The list must accept new students. It has to grow.",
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
                forces_reconsideration_of="Only ever adding at the end",
                best_path_summary="An array can insert in the middle, but later marks must move. Know that cost.",
                decision=decision(
                    "ar_s3",
                    "What really happens when you insert a mark in the middle of an array?",
                    [
                        opt("A",
                            "You must shift later marks one place to make room, which can touch many items.",
                            5,
                            "Correct. A middle insert or delete in an array moves up to "
                            "n items, written O(n). Fine if rare.",
                            "best"),
                        opt("B",
                            "Inserting in the middle is always as cheap as adding at the end, with no shifting.",
                            1,
                            "Not for an array. The items after the gap must move.",
                            "trap"),
                        opt("C",
                            "You cannot insert at all; an array is read-only forever.",
                            1,
                            "An array can insert. The problem is the cost, not whether it is possible.",
                            "trap"),
                        opt("D",
                            "Inserting is free if you store the new mark in a second array and never merge.",
                            2,
                            "That avoids shifting now, but it breaks one ordered list until you merge the two later.",
                            "partial"),
                    ],
                    teaching_note="Arrays give cheap lookup by position but costly middle insert and delete.",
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
                best_path_summary="One pass over the array is enough.",
                decision=decision(
                    "ar_s4",
                    "How do you get the average and highest mark from the array?",
                    [
                        opt("A",
                            "Walk the list once, keeping a running total and the highest mark so far.",
                            5,
                            "One pass does both. No extra structure is needed for this job.",
                            "best"),
                        opt("B",
                            "You must sort the whole list by mark before you can find the highest mark.",
                            2,
                            "Sorting works, but it is more work than one pass when you "
                            "only need the max and the total.",
                            "partial"),
                        opt("C",
                            "Only the last mark in the array can be the maximum.",
                            1,
                            "The order is by roll number, not by mark size.",
                            "trap"),
                        opt("D",
                            "The average needs a different data structure than a list of numbers.",
                            1,
                            "The average is the total divided by the count, over the same list.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "ar_final",
                "When is an array (a list with numbered positions) the right main structure?",
                [
                    opt("A",
                        "When you often need item i, add at the end, and read in order, and middle inserts are rare.",
                        5,
                        "That is where an array works best.",
                        "best"),
                    opt("B",
                        "When you only ever need the most recently added item.",
                        2,
                        "That suits a stack, where you only touch the newest item.",
                        "partial"),
                    opt("C",
                        "When you must look up by student name many times, and names are not positions.",
                        2,
                        "Name lookup wants a hash map (a table that finds items by key), not just a list of marks.",
                        "partial"),
                    opt("D",
                        "When every insert must be in the middle and must stay O(1) with no shifting.",
                        1,
                        "A plain array does not give O(1) middle insert.",
                        "trap"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "ar_ref_cost",
                "Reading a mark by roll number is fast, but inserting in the middle is slow. Why?",
                [
                    opt("A",
                        "Because position i jumps straight to the right place, while "
                        "opening a gap forces other items to move.",
                        5,
                        "Direct jump versus shifting. Same structure, different operations, different costs.",
                        "best"),
                    opt("B",
                        "Because insert is always slower than get in every data structure.",
                        2,
                        "Not true for all structures. A linked list inserts cheaply when you already hold the place.",
                        "partial"),
                    opt("C",
                        "Because arrays cannot store numbers, only text.",
                        1,
                        "Arrays can store any item type the language allows.",
                        "trap"),
                    opt("D",
                        "There is no difference; both cost the same on an array.",
                        1,
                        "They are not the same. This is a core array lesson.",
                        "trap"),
                ],
            ),
        ],
        expected_reasoning=[
            "Need lookup by position and order → array (list).",
            "Add at the end → the array grows when full.",
            "Middle insert shifts items; know the cost.",
            "Max and average → one pass, no new structure needed.",
        ],
        common_misconceptions=[
            Misconception(
                "An array can never grow.",
                "Some languages give you arrays of one fixed size.",
                "Growable arrays do grow, with an occasional copy.",
                "Separate a fixed-size block from a list that can grow.",
            ),
            Misconception(
                "If I need the max, I must not use an array.",
                "Heaps are taught for finding the max.",
                "One pass finds the max. A heap (a tree with the largest value on top) "
                "helps when data changes and you keep taking extremes.",
                "Match the structure to all the jobs you need.",
            ),
        ],
        candidates=[
            CandidateStructure(
                "Array that can grow",
                "Lookup by position, adding at the end, reading in order",
                "Many middle inserts or deletes",
                "get O(1), add at end O(1) on average, middle insert O(n)",
                is_strong_fit=True,
            ),
            CandidateStructure(
                "Linked list",
                "Many inserts when you already hold a pointer to the node",
                "Frequent lookup by position",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Stack",
                "Only the newest item",
                "Lookup by roll number",
                is_common_trap=True,
            ),
            CandidateStructure(
                "Set",
                "Unique values, checking membership",
                "Ordered marks per roll",
                is_common_trap=True,
            ),
        ],
        tradeoff_discussion=(
            "Arrays give fast lookup by position and fast reads in order. The price is "
            "shifting items on a middle insert or delete. Start here when positions matter."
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
            code=[
                "marks[i]          # jump to slot i",
                "# opening a hole shifts later items",
                "for j in range(size, i, -1): arr[j] = arr[j-1]",
            ],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
    }
    return apply_viz(case, viz)
