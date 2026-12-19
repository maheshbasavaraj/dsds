"""Unit 5 — Hash map + set. Fast lookup by key / membership."""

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
    from dsds.web.vizspec import hashmap_fields as F, apply_viz, cost, option_costs as oc

    case = Case(
        id="ds_hashmap",
        title="Student ID Lookup",
        episode="Unit 5 · Hash maps & sets",
        learning_objective=(
            "Use a hash map when you must find a record by key (id/name) quickly. "
            "Use a set when you only care whether something already appeared. "
            "See why scanning a list gets slow as n grows."
        ),
        difficulty=4,
        decision_category=DecisionCategory.FAST_LOOKUP,
        secondary_categories=[DecisionCategory.DEDUPLICATION, DecisionCategory.FREQUENCY_COUNTING],
        real_world_domain="School office records",
        structure="hashmap",
        story=(
            "The school office stores student records by student id (like 'S1042'). "
            "Staff type an id and need the record right away. Later they also need to "
            "block duplicate ids when enrolling, and count how many times a bus route "
            "code appears on forms. Lists you used in Unit 1 can do this by scanning, "
            "but scanning every record on every search gets slow."
        ),
        initial_problem=(
            "How should you store records so lookup by student id stays fast as the "
            "school grows?"
        ),
        data_description=(
            "Each student has a unique id string and a record (name, class, …). "
            "Common job: get record by id. Also: check if an id already exists; "
            "count how often a route code appears in a list of forms."
        ),
        operations=[
            Operation("get_by_id", "Fetch a student record by id.", "hot-path", True),
            Operation("add_student", "Insert a new id → record pair.", "common"),
            Operation("id_exists", "Is this id already in the system?", "hot-path", True),
            Operation("count_route", "How many forms used route code X?", "common"),
        ],
        setup_decisions=[
            decision(
                "hm_setup_key",
                "Staff search by student id, not by position 0,1,2. What does that mean?",
                [
                    opt("A",
                        "You need a key-based lookup, not only 'item number i' in an array.",
                        5,
                        "Ids are keys. Arrays give positions; maps give key → value.",
                        "best"),
                    opt("B",
                        "Position i is always the same as student id, so an array is enough forever.",
                        2,
                        "Only if ids are dense 0..n-1. Real ids like S1042 are not array indexes.",
                        "partial"),
                    opt("C",
                        "You should only ever print all students; never look up one id.",
                        1,
                        "The office needs single-id lookup all day.",
                        "trap"),
                    opt("D",
                        "Keys are useless; random search is fine at any size.",
                        1,
                        "Random or full scans do not stay fast as n grows.",
                        "trap"),
                ],
            ),
            decision(
                "hm_setup_scan",
                "If you keep a plain list of pairs (id, record) and search by scanning, what happens as n grows?",
                [
                    opt("A",
                        "Each lookup may check more and more entries, so average time grows with n.",
                        5,
                        "Linear scan cost scales with list length. That is why maps exist.",
                        "best"),
                    opt("B",
                        "Scan time stays the same for 10 or 10 million students.",
                        1,
                        "Longer lists take longer to scan.",
                        "trap"),
                    opt("C",
                        "Scanning always finds the answer in one step.",
                        1,
                        "Only a direct index/map step does that (on average for maps).",
                        "trap"),
                    opt("D",
                        "Lists cannot store pairs of id and record.",
                        1,
                        "They can; speed is the issue.",
                        "trap"),
                ],
            ),
        ],
        stages=[
            ConstraintStage(
                stage=1,
                title="Fast get by id",
                scale_hint="Thousands of students",
                narrative="Typing an id must return the record quickly.",
                constraint="get_by_id must stay fast as the school grows (near constant time average).",
                best_path_summary="Hash map: id → record.",
                decision=decision(
                    "hm_s1",
                    "Best primary structure for id → record?",
                    [
                        opt("A",
                            "A hash map (dictionary): key = student id, value = record.",
                            5,
                            "Built for fast key lookup and insert.",
                            "best"),
                        opt("B",
                            "A plain list of records; scan from the start every time.",
                            2,
                            "Works when n is tiny; fails the growth constraint.",
                            "partial"),
                        opt("C",
                            "A stack of records only.",
                            1,
                            "Stack only gives the latest pushed record, not arbitrary id lookup.",
                            "trap"),
                        opt("D",
                            "A queue of records only.",
                            1,
                            "Queue serves oldest waiting item, not lookup by id.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=2,
                title="Block duplicate ids",
                scale_hint="Enrollment desk",
                narrative="When adding a student, you must reject an id that already exists.",
                constraint="id_exists must be fast, same as get.",
                forces_reconsideration_of="Scanning the full list to test membership",
                best_path_summary="Map keys (or a set of ids) give fast membership.",
                decision=decision(
                    "hm_s2",
                    "How do you test 'is this id already used?' quickly?",
                    [
                        opt("A",
                            "Ask the hash map whether the key exists (or keep a set of ids).",
                            5,
                            "Membership on map keys / sets is the common fast approach.",
                            "best"),
                        opt("B",
                            "Walk the whole list of students every time.",
                            2,
                            "Correct but slow at scale.",
                            "partial"),
                        opt("C",
                            "Only check the last enrolled student.",
                            1,
                            "Duplicates could be anywhere, not only last.",
                            "trap"),
                        opt("D",
                            "Sort all ids alphabetically after every enrollment before checking.",
                            2,
                            "Sorted arrays can binary search, but re-sorting every time is costly; a map is a better fit here.",
                            "partial"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=3,
                title="Count route codes",
                scale_hint="Stack of paper forms",
                narrative=(
                    "Each form has a bus route code. You need how many forms used each "
                    "code. Codes repeat. Order of forms does not matter for the count."
                ),
                constraint="Count frequencies of many codes efficiently.",
                best_path_summary="Hash map code → count (or Counter).",
                decision=decision(
                    "hm_s3",
                    "Best way to count how often each route code appears?",
                    [
                        opt("A",
                            "A hash map from code → integer count; add 1 each time you see the code.",
                            5,
                            "Classic frequency map. One pass over the forms.",
                            "best"),
                        opt("B",
                            "A set of codes only (no numbers).",
                            2,
                            "A set tells you which codes appeared, not how many times.",
                            "partial"),
                        opt("C",
                            "A queue of codes; never store counts.",
                            1,
                            "A queue remembers order of waiting, not frequencies.",
                            "trap"),
                        opt("D",
                            "One array slot only, holding a single total of all forms.",
                            1,
                            "That is one number, not per-code counts.",
                            "trap"),
                    ],
                ),
            ),
            ConstraintStage(
                stage=4,
                title="Set vs map",
                scale_hint="Design review",
                narrative="A classmate says 'always use a set' or 'always use a map'.",
                constraint="Pick the thinner structure when it is enough.",
                best_path_summary="Set for membership only; map when values or counts matter.",
                decision=decision(
                    "hm_s4",
                    "When is a set enough, and when do you need a map?",
                    [
                        opt("A",
                            "Set: only 'have I seen this id/code?'. Map: 'what record/count goes with this key?'.",
                            5,
                            "Use the smaller tool when you only need yes/no membership.",
                            "best"),
                        opt("B",
                            "Sets and maps are identical in every program.",
                            1,
                            "Maps store values; sets do not.",
                            "trap"),
                        opt("C",
                            "You should never use a set if a map exists in the language.",
                            2,
                            "Sets make intent clearer for pure membership and can use less memory.",
                            "partial"),
                        opt("D",
                            "Maps cannot test whether a key exists.",
                            1,
                            "They can; that is a basic operation.",
                            "trap"),
                    ],
                ),
            ),
        ],
        closing_decisions=[
            decision(
                "hm_final",
                "Best design for the office system overall?",
                [
                    opt("A",
                        "Hash map id → student record for lookup; use map keys or a set for 'id exists'; map code → count for frequencies.",
                        5,
                        "One family of hashing tools covers lookup, membership, and counting.",
                        "best"),
                    opt("B",
                        "Only a linked list of students forever.",
                        1,
                        "Lookup by id becomes a long walk.",
                        "trap"),
                    opt("C",
                        "Only a stack of the most recent enrollments.",
                        1,
                        "Cannot open an arbitrary id.",
                        "trap"),
                    opt("D",
                        "Only a sorted array, rebuilt from scratch after every insert, no map.",
                        2,
                        "Binary search can help lookups, but heavy rebuilds lose to a hash map for this workload.",
                        "partial"),
                ],
                weight=1.5,
            ),
        ],
        reflection_questions=[
            reflection(
                "hm_ref_array",
                "When would an array still beat a hash map?",
                [
                    opt("A",
                        "When keys are positions 0..n-1 and you mostly need item i, append, and scan in order.",
                        5,
                        "Unit 1 case. Maps shine for arbitrary keys; arrays shine for dense indexes.",
                        "best"),
                    opt("B",
                        "Never; maps are always better for every problem.",
                        1,
                        "No structure wins all jobs.",
                        "trap"),
                    opt("C",
                        "Only when the data is text, not numbers.",
                        1,
                        "Type is not the deciding rule.",
                        "trap"),
                    opt("D",
                        "Only when you need FIFO waiting lines.",
                        2,
                        "That is a queue problem, not the array-vs-map question.",
                        "partial"),
                ],
            ),
        ],
        expected_reasoning=[
            "Lookup by arbitrary id → hash map.",
            "List scan grows with n.",
            "Membership → map keys or set.",
            "Frequencies → map to counts.",
            "Set when value is not needed.",
        ],
        common_misconceptions=[
            Misconception(
                "Hash maps keep items sorted.",
                "People see printed dicts look ordered sometimes.",
                "Order is not the contract; lookup is. Use ordered maps/trees if you need sorted keys.",
                "Separate lookup needs from ordering needs.",
            ),
        ],
        candidates=[
            CandidateStructure("Hash map", "Key → value lookup, counts", "Need sorted order by key as main feature", is_strong_fit=True),
            CandidateStructure("Set", "Membership / uniqueness", "Need associated records or counts", is_strong_fit=True),
            CandidateStructure("Array + linear scan", "Tiny n", "Large n hot lookup", is_common_trap=True),
            CandidateStructure("Stack/queue only", "LIFO/FIFO access", "Key lookup", is_common_trap=True),
        ],
        tradeoff_discussion=(
            "Maps trade a little memory and hashing work for fast key access. "
            "Arrays still win for dense indexes and tight loops. Sets are maps without values."
        ),
        instructor_notes="Show list scan with a stopwatch vs dict lookup. Make the slowness felt.",
        extension_challenge="What breaks if two different students are given the same id by mistake?",
        dna=DecisionDNA(
            lookup=Intensity.CRITICAL,
            insertion=Intensity.HIGH,
            duplicates=Intensity.HIGH,
            tags=["hashmap", "set", "unit-5"],
        ),
        algorithm_sketch=(
            "students = {}  # id -> record\n"
            "get(id): return students[id]\n"
            "exists(id): return id in students\n"
            "counts = {}; counts[code] = counts.get(code,0)+1"
        ),
        code_sketch='''students: dict[str, dict] = {}

def add_student(sid: str, record: dict) -> bool:
    if sid in students:
        return False  # duplicate id
    students[sid] = record
    return True

def get_student(sid: str) -> dict | None:
    return students.get(sid)

def count_routes(forms: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for code in forms:
        counts[code] = counts.get(code, 0) + 1
    return counts
''',
    )
    ids = ["S1042", "S1088", "S1103", "S1177"]
    viz = {
        "hm_setup_key": F(
            "lookup record by key S1103",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[2],
            pointers={"bucket": 2, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 1), C=("O(n)", 4), D=("O(n)", 4)),
            code=["idx = hash('S1103') % 8", "bucket = table[idx]", "return bucket['S1103']"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hm_setup_scan": F(
            "linear scan for key S1177",
            4,
            ids,
            cost=cost("O(n)", 4, "compares"),
            touched=[0, 1, 2, 3],
            pointers={"bucket": 0, "size": 4},
            option_costs=oc(A=("O(n)", 4), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 0)),
            code=["for sid, rec in records:", "    if sid == 'S1177': return rec", "# worst case checks all n"],
            outcomes={"A": {"ops": 4, "cost": "O(n)"}},
        ),
        "hm_s1": F(
            "insert key S1103 -> record",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[2],
            pointers={"bucket": 2, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(1)", 1)),
            code=["students['S1103'] = record", "# hash key -> bucket", "# average O(1) insert"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hm_s2": F(
            "id_exists('S1103')",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[2],
            pointers={"bucket": 2, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(n log n)", 6)),
            code=["if 'S1103' in students:", "    reject_duplicate()", "# set/map membership ~ O(1)"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hm_s3": F(
            "increment count for route R2",
            3,
            ["R1:2", "R2:5", "R3:1"],
            cost=cost("O(1)", 2, "steps"),
            touched=[1],
            pointers={"bucket": 1, "size": 3},
            option_costs=oc(A=("O(1)", 2), B=("O(1)", 1), C=("O(1)", 1), D=("O(1)", 1)),
            code=["counts['R2'] = counts.get('R2', 0) + 1", "# one map update per form", "# O(n) for all forms total"],
            outcomes={
                "A": {
                    "items": ["R1:2", "R2:6", "R3:1"],
                    "ops": 2,
                    "cost": "O(1)",
                }
            },
        ),
        "hm_s4": F(
            "set membership vs map key->value",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[0],
            pointers={"bucket": 0, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 1), D=("O(1)", 0)),
            code=["seen = set()          # yes/no", "students = {}         # key -> record", "if sid in seen: ..."],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hm_final": F(
            "choose hashing family for the office",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[],
            pointers={"bucket": 0, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(n)", 4), C=("O(1)", 1), D=("O(n log n)", 8)),
            code=["students[sid] = record      # get/add", "sid in students             # exists", "counts[code] += 1           # count"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
        "hm_ref_array": F(
            "dense index vs arbitrary key lookup",
            4,
            ids,
            cost=cost("O(1)", 1, "probe"),
            touched=[2],
            pointers={"bucket": 2, "size": 4},
            option_costs=oc(A=("O(1)", 1), B=("O(1)", 0), C=("O(1)", 0), D=("O(n)", 4)),
            code=["marks[i]            # dense index O(1)", "students['S1103']   # key lookup O(1)*", "# pick structure by key shape"],
            outcomes={"A": {"ops": 1, "cost": "O(1)"}},
        ),
    }
    return apply_viz(case, viz)
