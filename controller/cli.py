"""Command line: python -m controller.cli <command>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import get_args

from .battle import KNOWN_ATTACKS, BattleRunner, ControllerError
from .detector_profiles import DetectorProfile, DetectorUnavailable, detector_files
from .evidence import latest_evaluation, record_battle
from .gate import DEFAULT_THRESHOLD, add_gate_arguments, evaluate_gate, last_decision, record_decision
from .run_lock import EvaluationBusy, evaluation_slot
from .score import BattleResult, score_battle
from reporter.report import write_report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m controller.cli",
        description="Phase 4 Arena Controller: battle, resilience score and release gate.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("guard", help="print the controller's hard boundaries")

    evaluate = sub.add_parser("evaluate", help="run a battle and decide on promotion")
    evaluate.add_argument("--attack", choices=sorted(KNOWN_ATTACKS), default="network-latency")
    evaluate.add_argument("--target", default="payment-service")
    evaluate.add_argument("--duration", type=int, default=30)
    add_gate_arguments(evaluate)
    evaluate.add_argument("--settle", type=int, default=45, help="seconds to wait for metrics to settle")
    evaluate.add_argument("--version", default="candidate")
    evaluate.add_argument("--detector", choices=get_args(DetectorProfile), default="default")

    score = sub.add_parser("score", help="score a saved battle JSON file")
    score.add_argument("result", help="path to a JSON BattleResult")

    sub.add_parser("last", help="show the last recorded gate decision")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "guard":
        print(json.dumps({
            "known_attacks": sorted(KNOWN_ATTACKS),
            "default_threshold": DEFAULT_THRESHOLD,
            "attacker_interface": "attacker.cli",
            "defender_interface": "defender.cli",
            "imports_attacker_or_defender_modules": False,
        }, indent=2))
        return 0

    if args.command == "evaluate":
        try:
            with evaluation_slot():
                return _evaluate(args)
        except (EvaluationBusy, DetectorUnavailable, ControllerError) as exc:
            print(exc, file=sys.stderr)
            return 2

    if args.command == "score":
        payload = json.loads(Path(args.result).read_text(encoding="utf-8"))
        scored = score_battle(BattleResult(**payload))
        print(json.dumps(scored.as_dict(), indent=2))
        return 0

    if args.command == "last":
        saved = latest_evaluation()
        decision = saved["decision"] if saved else last_decision()
        print(json.dumps({"decision": decision}, indent=2))
        return 0

    parser.error(f"unknown command {args.command!r}")  # pragma: no cover
    return 2  # pragma: no cover


def _evaluate(args: argparse.Namespace) -> int:
    model, data = detector_files(args.detector)
    result = BattleRunner(settle_seconds=args.settle, defender_model=model, defender_data=data).run(
        attack=args.attack,
        target=args.target,
        duration=args.duration,
        version=args.version,
        require_normal_start=model is not None,
    )
    scored = score_battle(result)
    decision = evaluate_gate(
        result, scored, threshold=args.threshold,
        max_recovery_seconds=args.max_recovery_seconds,
    )
    decision.detector_profile = args.detector
    payload = {
        "battle": result.as_dict(),
        "score": scored.as_dict(),
        "decision": decision.as_dict(),
    }
    record_battle(payload)
    try:
        record_decision(decision)
    except OSError:
        print("The evaluation was saved. The decision history could not be updated.", file=sys.stderr)
    try:
        write_report(payload)
    except OSError:
        print("The gate decision was saved. The Markdown file could not be saved.", file=sys.stderr)
    print(json.dumps(payload, indent=2))
    return 0 if decision.promote else 1


if __name__ == "__main__":
    sys.exit(main())
