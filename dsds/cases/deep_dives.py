"""Short real-world examples for each DSDS decision (#64 "Go deeper").

One plain-English example per decision id, shown in a collapsed disclosure after
the student answers. Kept separate from the case builders so the learning
content is easy to review and translate.
"""

from __future__ import annotations

DEEP_DIVES: dict[str, str] = {
    # --- Unit 1: Arrays (class marks list) ---------------------------------
    "ar_setup_need": (
        "A school gradebook in a spreadsheet works by column position: "
        "finding the mark for roll number 7 means jumping straight to row 7, "
        "which is what an array does best."
    ),
    "ar_setup_index": (
        "Python's list stores items in numbered slots starting at 0, so "
        "roll numbers and seat numbers line up with positions; this is why "
        "exam results and timetables are usually kept in ordered arrays."
    ),
    "ar_s1": (
        "A teacher's marks sheet kept in a Python list or Java array maps "
        "roll number to position directly, so printing the whole class or "
        "reading one student's mark is simple and fast."
    ),
    "ar_s2": (
        "Python's list and C++'s std::vector keep spare capacity and double "
        "it when full, so adding a student at the end costs one copy "
        "instead of reallocating on every insert."
    ),
    "ar_s3": (
        "Inserting a new row at the top of a spreadsheet shifts every row "
        "below it down one place; arrays do the same, which is why bulk "
        "middle inserts are slow even though lookups are instant."
    ),
    "ar_s4": (
        "Sum and maximum are computed in one pass over the array, the same "
        "way a spreadsheet's AVERAGE and MAX formulas scan the selected "
        "column once rather than re-reading it per cell."
    ),
    "ar_final": (
        "Spreadsheets, image pixel buffers and audio samples are arrays: "
        "they are read by index, mostly appended to, and rarely inserted "
        "in the middle, which is exactly the array sweet spot."
    ),
    "ar_ref_cost": (
        "In C and Rust an array element sits at a fixed offset from its "
        "start, so index i is one address calculation; inserting forces "
        "memmove of the tail, which benchmarks show is linear in length."
    ),
    # --- Unit 2: Linked lists (photo album strip) --------------------------
    "ll_setup_ops": (
        "Photo editors and text editors let you insert or delete right where "
        "the cursor is and step to the next or previous item, so working "
        "around a current node matters more than jumping to item 500."
    ),
    "ll_setup_array_pain": (
        "In a photo strip stored as a plain list, dropping one picture in "
        "the middle forces every later picture to shift, just like "
        "inserting a slide mid-deck repaginates all following slides."
    ),
    "ll_s1": (
        "Git's commit history and a browser's tab strip link each item to "
        "the next by pointer, so adding one item only rewires a couple of "
        "links instead of moving everything after it."
    ),
    "ll_s2": (
        "Unlinking a node by pointing its neighbour past it is how many "
        "in-memory caches and allocator free-lists remove an item they "
        "already hold, without scanning the whole sequence."
    ),
    "ll_s3": (
        "Reading the i-th item of a linked list means following i pointers "
        "from the head, like walking through a chain of tabs; that is why "
        "linked lists are a poor fit for random access by index."
    ),
    "ll_s4": (
        "Photo and video editors commonly keep the strip as a doubly linked "
        "list of clips so trimming, reordering and deleting near the "
        "selection stay cheap even with thousands of clips."
    ),
    "ll_final": (
        "Music playlists with frequent insert and delete near a known song, "
        "or an operating system's list of ready processes, favour linked "
        "lists because they rarely need lookup by position."
    ),
    "ll_ref_trade": (
        "A linked list loses the array's single contiguous block, so CPUs "
        "cannot prefetch ahead and index i needs i pointer hops; this is "
        "why contiguous arrays win for scanning."
    ),
    # --- Unit 3: Stacks (undo typing) --------------------------------------
    "st_setup_order": (
        "Every desktop editor, from Word to VS Code, undoes the most recent "
        "keystroke first; pressing Ctrl+Z repeatedly walks backwards "
        "through your actions in reverse order."
    ),
    "st_setup_not_fifo": (
        "If undo worked like a printer queue, pressing Ctrl+Z would erase "
        "the first word you ever typed while leaving your latest mistake; "
        "that is clearly not what users want."
    ),
    "st_s1": (
        "A one-step undo feature, like a form's single 'revert last change' "
        "button, only needs to keep the previous value until it is used, "
        "then clear it."
    ),
    "st_s2": (
        "Photoshop and Figma keep undo history as a stack of actions: "
        "each new edit goes on top, and each Ctrl+Z pops the newest one "
        "off and reverses it."
    ),
    "st_s3": (
        "Editors such as VS Code pair an undo stack with a redo stack: "
        "Ctrl+Shift+Z pops from redo, and typing a fresh character clears "
        "the redo stack just like a new edit does."
    ),
    "st_s4": (
        "Text editors group rapid typing into a single undo unit and store "
        "small change records instead of whole documents, which keeps "
        "undo history tiny even after long editing sessions."
    ),
    "st_final": (
        "Browser back and forward buttons, Ctrl+Z / Ctrl+Y in editors, and "
        "call-stack return addresses all behave like paired stacks with a "
        "marker for the current position."
    ),
    "st_ref_trace": (
        "In a text editor, type 'A', type 'B', undo (removes B), type 'C': "
        "the next undo removes C and the one after removes A, because B "
        "was discarded when new typing began."
    ),
    # --- Unit 4: Queues (school printer line) ------------------------------
    "qu_setup_fair": (
        "Print spoolers and supermarket checkout lines serve the job or "
        "person who arrived first; cutting in makes waiting time unfair "
        "and unpredictable."
    ),
    "qu_setup_vs_stack": (
        "Undo reverses the newest action first, while a printer must finish "
        "the oldest job first; browsers' tab history and printers handle "
        "oldest-next service with a queue, not a stack."
    ),
    "qu_s1": (
        "Operating systems queue print jobs in a spooler: documents join "
        "the back when sent and leave the front when the printer is free."
    ),
    "qu_s2": (
        "Message brokers like RabbitMQ and Kafka keep a head and tail "
        "pointer on their queues so producers append at the back and "
        "consumers pop at the front in constant time."
    ),
    "qu_s3": (
        "Print spoolers and task runners let you cancel a queued job by "
        "marking it cancelled and skipping it when it reaches the front, "
        "instead of ripping it out of the middle."
    ),
    "qu_s4": (
        "A ticket line that used a stack would serve the newest arrival "
        "first, so a customer who arrived at 9:00 could keep being passed "
        "by people arriving at 9:05; ticks and DMV queues use FIFO for "
        "this reason."
    ),
    "qu_final": (
        "Printer spoolers, keyboard input buffers, call-centre holding "
        "queues and breadth-first search all process items in arrival "
        "order, which is a queue."
    ),
    "qu_ref_ends": (
        "A stack of plates takes the top one off (last in, first out); a "
        "queue at a ticket counter serves the front person (first in, "
        "first out) — one end versus two ends."
    ),
    # --- Unit 5: Hash maps (student ID lookup) -----------------------------
    "hm_setup_key": (
        "School records and bank accounts are looked up by an ID or account "
        "number, not by row position; this is why phone books and school "
        "databases are keyed by a label rather than an index."
    ),
    "hm_setup_scan": (
        "Searching a paper list of students line by line gets slower as "
        "the school grows, whereas a dictionary-style lookup finds the "
        "record in roughly the same time at 100 or 100,000 students."
    ),
    "hm_s1": (
        "Python's dict, Java's HashMap and JavaScript objects map a key "
        "such as a student ID to its record, which is exactly how school "
        "administration systems find a student file."
    ),
    "hm_s2": (
        "A hash set answers 'is this ID already registered?' in constant "
        "average time; signup forms and databases use the same key-exists "
        "check to block duplicate accounts."
    ),
    "hm_s3": (
        "Word-count tools and web analytics keep a map from word or route "
        "code to count, incrementing one bucket per occurrence in a single "
        "pass over the data."
    ),
    "hm_s4": (
        "Visited-page checks use a set of URLs, while a cache stores a map "
        "from URL to the cached page; the set answers yes/no, the map "
        "answers what goes with the key."
    ),
    "hm_final": (
        "A contact list, a school office database or a DNS cache combines "
        "a key-to-record map with key-existence checks and per-key counts, "
        "the same mix as this office system."
    ),
    "hm_ref_array": (
        "A spreadsheet column or a class marks array still beats a hash map "
        "when the key is a small row number and almost every access is "
        "'give me item i' or 'scan them all'."
    ),
    # --- Unit 6: Heaps (ER triage board) -----------------------------------
    "hp_setup_rule": (
        "Hospital emergency rooms and 911 dispatch use triage rules where "
        "a chest-pain patient is seen before a sprained ankle, no matter "
        "who signed in first."
    ),
    "hp_setup_not_fifo": (
        "An ER that served strictly first-come-first-served could let a "
        "critical patient wait behind dozens of minor cases, so it uses "
        "urgency rather than arrival order."
    ),
    "hp_s1": (
        "With a handful of patients, a triage nurse can just look at the "
        "short list and pick the sickest one; the work is small because "
        "there are only a few rows."
    ),
    "hp_s2": (
        "Operating-system schedulers and route planners use a binary heap "
        "as a priority queue: they add jobs constantly and always need the "
        "highest-priority item next."
    ),
    "hp_s3": (
        "Dijkstra's shortest-path algorithm and job schedulers keep a heap "
        "instead of re-sorting everything: sorting on each arrival is "
        "O(n log n) per event, while a heap update is O(log n)."
    ),
    "hp_s4": (
        "A call stack answers 'what was last done', a queue answers 'who "
        "waited longest', and a priority queue answers 'who is most "
        "urgent' — three questions, three structures."
    ),
    "hp_final": (
        "Emergency-department triage boards and ambulance dispatch run a "
        "priority queue ordered by severity, with arrival time breaking "
        "ties so equal-urgency patients are seen fairly."
    ),
    "hp_ref_fifo_priority": (
        "A school printer or ticket counter treats every job as equally "
        "important, so a plain FIFO queue is the right and simpler choice; "
        "priority only pays off when items differ in urgency."
    ),
}
