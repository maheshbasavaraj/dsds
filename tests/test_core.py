"""Tests for scored-MCQ DSDS core — progressive DS curriculum."""

from __future__ import annotations

import io
from collections import Counter

from dsds.cases import all_cases, get_case, case_index
from dsds.cases._mcq import with_shuffled_options
from dsds.engine import CaseRunner
from dsds.models.dna import DecisionDNA, Intensity
from dsds.quality import evaluate_case


CURRICULUM_IDS = [
    "ds_arrays",
    "ds_linked_list",
    "ds_stack",
    "ds_queue",
    "ds_hashmap",
    "ds_heap",
]


def test_all_cases_registered_in_order():
    idx = case_index()
    ids = [c[0] for c in idx]
    assert ids == CURRICULUM_IDS
    # difficulty non-decreasing along the track
    diffs = [c[2] for c in idx]
    assert diffs == sorted(diffs)


def test_every_case_passes_rubric():
    failures = []
    for case in all_cases():
        score = evaluate_case(case)
        if not score.ok:
            failures.append(score.report())
        struct = case.validate_structure()
        if struct:
            failures.append(f"{case.id} structure: {struct}")
    assert not failures, "\n\n".join(failures)


def test_every_decision_is_scored_mcq():
    for case in all_cases():
        dps = case.all_decision_points()
        assert len(dps) >= 6, case.id
        for dp in dps:
            assert 3 <= len(dp.options) <= 4
            scores = [o.score for o in dp.options]
            assert 5 in scores, dp.id
            assert min(scores) <= 2, f"{dp.id} needs a weak option"
            for o in dp.options:
                assert 1 <= o.score <= 5
                assert len(o.feedback) >= 20


def test_best_auto_scores_perfect():
    for case in all_cases():
        buf = io.StringIO()
        j = CaseRunner(
            case, auto=True, auto_strategy="best", stdout=buf, shuffle_options=True
        ).run()
        assert j.average_closeness == 5.0, case.id
        assert j.percent == 100.0, case.id
        assert all(a.score == 5 for a in j.answers)


def test_worst_auto_scores_low():
    case = get_case("ds_arrays")
    buf = io.StringIO()
    j = CaseRunner(
        case, auto=True, auto_strategy="worst", stdout=buf, shuffle_options=True
    ).run()
    assert j.average_closeness <= 2.5
    assert j.percent < 60


def test_runner_shows_score_feedback():
    case = get_case("ds_stack")
    buf = io.StringIO()
    CaseRunner(
        case, auto=True, auto_strategy="second", stdout=buf, shuffle_options=True
    ).run()
    text = buf.getvalue()
    assert "Your score:" in text
    assert "/5" in text
    assert "Feedback:" in text
    assert "Running total:" in text


def test_option_shuffle_moves_best_key():
    """Best answer should not always land on the same letter across decisions."""
    letters = []
    for case in all_cases():
        for dp in case.all_decision_points():
            sh = with_shuffled_options(dp)
            letters.append(sh.best().key)
    counts = Counter(letters)
    # At least 3 different letters used for best answers overall
    assert len(counts) >= 3, counts
    # No single letter monopolizes (>70%)
    total = sum(counts.values())
    for letter, n in counts.items():
        assert n / total < 0.7, f"{letter} has {n}/{total}: {counts}"


def test_dna_dominant_dimensions():
    dna = DecisionDNA(
        lookup=Intensity.HIGH,
        ordering=Intensity.CRITICAL,
        priority=Intensity.LOW,
    )
    dom = dna.dominant_dimensions(Intensity.HIGH)
    assert "lookup" in dom and "ordering" in dom
    assert "priority" not in dom


def test_no_structure_spoiler_in_story():
    spoilers = (
        "hashmap",
        "hash map",
        "binary heap",
        "priority queue",
        "linked list",
        "adjacency list",
        "bloom filter",
    )
    for case in all_cases():
        blob = (case.story + " " + case.initial_problem).lower()
        for s in spoilers:
            assert s not in blob, f"{case.id} spoils with '{s}'"


def test_get_case_unknown():
    try:
        get_case("nope_not_real")
        assert False, "should raise"
    except KeyError:
        pass


def test_stages_have_decisions():
    for case in all_cases():
        assert len(case.stages) >= 3
        for s in case.stages:
            assert s.decision is not None
            assert s.decision.options
