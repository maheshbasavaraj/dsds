"""DSDS command-line interface — scored MCQ decision simulator."""

from __future__ import annotations

import argparse
import sys

from dsds.cases import all_cases, case_index, get_case
from dsds.engine import CaseRunner
from dsds.quality import evaluate_case


def cmd_list(_: argparse.Namespace) -> int:
    print("Available cases:\n")
    print(f"  {'ID':20s} {'Lv':>3s}  {'Category':22s} Title")
    print(f"  {'─'*20} {'─'*3}  {'─'*22} {'─'*40}")
    for cid, title, diff, cat in case_index():
        print(f"  {cid:20s} {diff:3d}  {cat:22s} {title}")
    print("\nRun:  python -m dsds run <id>")
    print("Demo: python -m dsds run <id> --auto")
    print("     python -m dsds run <id> --auto --strategy worst  # see low scores")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        case = get_case(args.case_id)
    except KeyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    runner = CaseRunner(
        case,
        auto=args.auto,
        auto_strategy=args.strategy,
        show_debrief=not args.no_debrief,
        show_code=not args.no_code,
        shuffle_options=not args.no_shuffle,
    )
    journal = runner.run()
    # always print compact final line for scripts
    print(
        f"\nFINAL: {journal.percent:.0f}%  "
        f"avg closeness {journal.average_closeness:.2f}/5  "
        f"({journal.band()})",
        file=sys.stdout,
    )
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    cases = all_cases()
    if args.case_id:
        cases = [get_case(args.case_id)]
    worst_fail = False
    for case in cases:
        score = evaluate_case(case)
        print(score.report())
        print()
        if not score.ok:
            worst_fail = True
        struct = case.validate_structure()
        if struct:
            print(f"  structure errors: {struct}")
            worst_fail = True
    if worst_fail:
        print("VALIDATION FAILED")
        return 1
    print(f"All {len(cases)} case(s) passed the quality rubric.")
    return 0


def cmd_dna(args: argparse.Namespace) -> int:
    try:
        case = get_case(args.case_id)
    except KeyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"Case: {case.id} — {case.title}")
    print(f"Category: {case.decision_category.value}")
    print(f"Decision points: {len(case.all_decision_points())}")
    print(f"Max weighted score: {case.max_weighted_score():.1f}")
    print(f"Dominant dimensions: {case.dna.dominant_dimensions()}")
    print(case.dna)
    return 0


def cmd_menu(_: argparse.Namespace) -> int:
    cases = all_cases()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║     Data Structure Design Studio (DSDS)                  ║")
    print("║     Choose → Score (1-5) → Learn why → Next constraint   ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()
    for i, c in enumerate(cases, 1):
        n = len(c.all_decision_points())
        print(f"  {i}. [{c.id}] {c.title}")
        print(f"     {c.episode or c.real_world_domain} · L{c.difficulty} · {n} scored decisions")
        print()
    print("  v. Validate all cases")
    print("  q. Quit")
    print()
    choice = input("Select case number (or v/q): ").strip().lower()
    if choice in ("q", "quit", "exit", ""):
        return 0
    if choice == "v":
        return cmd_validate(argparse.Namespace(case_id=None))
    try:
        idx = int(choice)
        case = cases[idx - 1]
    except (ValueError, IndexError):
        print("Invalid selection.")
        return 1
    mode = input("Mode: [i]nteractive or [a]uto-demo? [i]: ").strip().lower()
    auto = mode.startswith("a")
    strategy = "best"
    if auto:
        s = input("Auto strategy: [b]est / [w]orst / [s]econd / [r]andom? [b]: ").strip().lower()
        strategy = {"w": "worst", "s": "second", "r": "random"}.get(s[:1], "best")
    runner = CaseRunner(case, auto=auto, auto_strategy=strategy)
    j = runner.run()
    print(f"\nFINAL: {j.percent:.0f}%  avg {j.average_closeness:.2f}/5  ({j.band()})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dsds",
        description="Data Structure Design Studio — scored MCQ decision simulator",
    )
    sub = p.add_subparsers(dest="command")

    sub.add_parser("list", help="List gold-standard cases")

    run_p = sub.add_parser("run", help="Run a case")
    run_p.add_argument("case_id", help="Case id (see list)")
    run_p.add_argument("--auto", action="store_true", help="Auto-demo (no typing)")
    run_p.add_argument(
        "--strategy",
        choices=["best", "worst", "second", "random"],
        default="best",
        help="Auto-pick strategy (default: best)",
    )
    run_p.add_argument("--no-debrief", action="store_true")
    run_p.add_argument("--no-code", action="store_true")
    run_p.add_argument(
        "--no-shuffle",
        action="store_true",
        help="Keep option keys in author order (A=first written)",
    )

    val_p = sub.add_parser("validate", help="Run quality rubric on cases")
    val_p.add_argument("case_id", nargs="?", default=None)

    dna_p = sub.add_parser("dna", help="Show Decision DNA for a case")
    dna_p.add_argument("case_id")

    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    if not argv:
        return cmd_menu(argparse.Namespace())
    args = parser.parse_args(argv)
    if args.command == "list":
        return cmd_list(args)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "validate":
        return cmd_validate(args)
    if args.command == "dna":
        return cmd_dna(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
