"""The release gate: promote only if the score and safety checks both pass."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .score import BattleResult, ScoreResult

DEFAULT_THRESHOLD = 70
DECISION_LOG = Path("ml/gate_decisions.jsonl")


@dataclass(frozen=True)
class GateCheck:
    name: str
    passed: bool
    detail: str


@dataclass
class GateDecision:
    verdict: str
    promote: bool
    score: int
    threshold: int
    grade: str
    version: str
    attack: str
    target: str
    reasons: list[str] = field(default_factory=list)
    evaluated_at: str = ""
    checks: list[GateCheck] = field(default_factory=list)
    max_recovery_seconds: int | None = None
    run_id: str = field(default_factory=lambda: uuid4().hex)
    detector_profile: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate_gate(
    result: BattleResult,
    scored: ScoreResult,
    threshold: int = DEFAULT_THRESHOLD,
    *,
    max_recovery_seconds: int | None = None,
) -> GateDecision:
    """Require detection, recovery, cleanup and a passing score."""
    score_passed = scored.score >= threshold
    detected = result.detected is True
    recovered = result.recovered is True
    recovery_detail = "recovery was confirmed" if recovered else "recovery was not confirmed"
    if recovered and result.final_score is not None and result.defender_threshold is not None:
        if result.final_score > result.defender_threshold:
            recovered = False
            recovery_detail = "final anomaly score is still above the recovery threshold"
    cleanup_ok = result.cleanup_ok is True
    count = result.chaos_objects_remaining
    count_is_zero = type(count) is int and count == 0
    if count_is_zero:
        count_detail = "no chaos objects left behind"
    elif type(count) is int and count > 0:
        count_detail = f"{count} chaos objects left behind"
    else:
        count_detail = "remaining chaos object count was missing or invalid"

    checks = [
        GateCheck("Score", score_passed, (
            f"score {scored.score} meets threshold {threshold}" if score_passed
            else f"score {scored.score} is below threshold {threshold}"
        )),
        GateCheck("Detection", detected, "fault was detected" if detected else "fault was not detected"),
        GateCheck("Recovery", recovered, recovery_detail),
        GateCheck("Cleanup", cleanup_ok, "attack cleanup succeeded" if cleanup_ok else "attack cleanup failed"),
        GateCheck("Remaining objects", count_is_zero, count_detail),
    ]
    attack_detail = "fault injection reported no error"
    if result.attack_error:
        attack_detail = f"attacker error: {result.attack_error}"
    elif result.attack_error is not None:
        attack_detail = "fault injection reported an invalid error status"
    checks.append(GateCheck("Fault injection", result.attack_error is None, attack_detail))

    if max_recovery_seconds is not None:
        if type(max_recovery_seconds) is not int or max_recovery_seconds <= 0:
            raise ValueError("recovery limit must be a positive whole number of seconds")
        seconds = result.recovery_seconds
        if not recovered or type(seconds) not in (int, float) or not (0 <= seconds < float("inf")):
            checks.append(GateCheck("Recovery time", False, "confirmed recovery time was not measured"))
        else:
            within_limit = seconds <= max_recovery_seconds
            checks.append(GateCheck("Recovery time", within_limit, (
                f"recovery took {seconds:g}s, within the {max_recovery_seconds}s limit"
                if within_limit else f"recovery took {seconds:g}s and exceeds the {max_recovery_seconds}s limit"
            )))

    promote = all(check.passed for check in checks)

    return GateDecision(
        verdict="PROMOTE" if promote else "BLOCK",
        promote=promote,
        score=scored.score,
        threshold=threshold,
        grade=scored.grade,
        version=result.version,
        attack=result.attack,
        target=result.target,
        reasons=[check.detail for check in checks],
        evaluated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        checks=checks,
        max_recovery_seconds=max_recovery_seconds,
    )


def add_gate_arguments(parser: argparse.ArgumentParser) -> None:
    def positive_seconds(value: str) -> int:
        seconds = int(value)
        if seconds <= 0:
            raise argparse.ArgumentTypeError("use a positive whole number of seconds")
        return seconds

    parser.add_argument("--threshold", type=int, choices=range(101), metavar="0–100", default=DEFAULT_THRESHOLD)
    parser.add_argument("--max-recovery-seconds", type=positive_seconds, help="require confirmed recovery within this limit")


def record_decision(decision: GateDecision, path: Path | str = DECISION_LOG) -> Path:
    """Append one decision so every gate result can be audited later."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(decision.as_dict()) + "\n")
    return target


def last_decision(path: Path | str = DECISION_LOG) -> dict | None:
    target = Path(path)
    if not target.exists():
        return None
    lines = [line for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else None


def recent_decisions(limit: int = 10, path: Path | str = DECISION_LOG) -> list[dict]:
    """Newest-first decision history for the dashboard."""
    if limit <= 0:
        return []
    target = Path(path)
    if not target.exists():
        return []
    lines = [line for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines[-limit:][::-1]]
