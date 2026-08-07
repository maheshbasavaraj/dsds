"""Decision taxonomy — categorize cases by engineering decision, not by DS name."""

from __future__ import annotations

from enum import Enum


class DecisionCategory(str, Enum):
    """Engineering decisions students should learn to recognize as patterns."""

    FAST_LOOKUP = "fast_lookup"
    ORDERING = "ordering"
    PRIORITY_HANDLING = "priority_handling"
    SEQUENTIAL_ACCESS = "sequential_access"
    RANDOM_ACCESS = "random_access"
    MEMORY_CONSTRAINTS = "memory_constraints"
    STREAMING_DATA = "streaming_data"
    UNDO_HISTORY = "undo_history"
    SCHEDULING = "scheduling"
    CONNECTIVITY = "connectivity"
    HIERARCHY = "hierarchy"
    FREQUENCY_COUNTING = "frequency_counting"
    CACHING = "caching"
    RANGE_QUERIES = "range_queries"
    SPATIAL_DATA = "spatial_data"
    GRAPH_TRAVERSAL = "graph_traversal"
    DEDUPLICATION = "deduplication"


# Cognitive levels = reasoning maturity, not problem size.
COGNITIVE_LEVELS: dict[int, str] = {
    1: "Identify the data",
    2: "Identify operations",
    3: "Recognize constraints",
    4: "Compare alternatives",
    5: "Justify trade-offs",
    6: "Design the algorithm",
    7: "Implement",
}


CATEGORY_DESCRIPTIONS: dict[DecisionCategory, str] = {
    DecisionCategory.FAST_LOOKUP: "Find something quickly by key or identity",
    DecisionCategory.ORDERING: "Preserve or impose a meaningful order",
    DecisionCategory.PRIORITY_HANDLING: "Always process the most important next",
    DecisionCategory.SEQUENTIAL_ACCESS: "Walk data in sequence (forward/back)",
    DecisionCategory.RANDOM_ACCESS: "Jump to any index in constant time",
    DecisionCategory.MEMORY_CONSTRAINTS: "Fit within tight memory / disk budgets",
    DecisionCategory.STREAMING_DATA: "Process data that never fully fits in memory",
    DecisionCategory.UNDO_HISTORY: "Reverse recent actions or keep a trail",
    DecisionCategory.SCHEDULING: "Decide when work runs",
    DecisionCategory.CONNECTIVITY: "Model relationships and reachability",
    DecisionCategory.HIERARCHY: "Parent/child or nested structure",
    DecisionCategory.FREQUENCY_COUNTING: "Track how often things occur",
    DecisionCategory.CACHING: "Keep hot data close; evict cold data",
    DecisionCategory.RANGE_QUERIES: "Answer questions about intervals of data",
    DecisionCategory.SPATIAL_DATA: "Query by location / proximity",
    DecisionCategory.GRAPH_TRAVERSAL: "Walk a network of nodes and edges",
    DecisionCategory.DEDUPLICATION: "Detect or remove duplicates efficiently",
}
