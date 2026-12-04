"""Persist the full evidence bundle for one battle.

Phase 4's decision log records only the decision. The incident reporter needs
the battle facts too, so the controller writes one combined JSON file as well.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import fields
from pathlib import Path

from .score import BattleResult
from .storage import replace_text

LAST_BATTLE = Path("ml/last_battle.json")
RUN_HISTORY = Path("ml/run_history")
RUN_ID = re.compile(r"[0-9a-f]{32}")
HISTORY_ID = re.compile(r"(?:legacy-)?[0-9a-f]{32}")


def decision_history_id(decision: dict) -> str:
    run_id = decision.get("run_id")
    if isinstance(run_id, str) and RUN_ID.fullmatch(run_id):
        return run_id

    fields = ("evaluated_at", "version", "attack", "target", "verdict", "score")
    identity = json.dumps([decision.get(field) for field in fields], separators=(",", ":"))
    return "legacy-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]


def battle_from_evidence(payload: object) -> BattleResult:
    """Read recorded facts from a bundle or a bare battle object."""
    battle = payload.get("battle", payload) if isinstance(payload, dict) else payload
    if not isinstance(battle, dict):
        raise ValueError("evidence must contain a battle object")

    for name in ("attack", "target"):
        if not isinstance(battle.get(name), str) or not battle[name].strip():
            raise ValueError(f"battle requires a non-empty {name}")
    for name in ("detected", "recovered", "cleanup_ok"):
        if name in battle and type(battle[name]) is not bool:
            raise ValueError(f"{name} must be a boolean")
    count = battle.get("chaos_objects_remaining")
    if type(count) is not int or count < 0:
        raise ValueError("chaos_objects_remaining must be a non-negative integer")
    for name in ("detection_seconds", "recovery_seconds", "final_score", "defender_threshold"):
        value = battle.get(name)
        if value is not None and (type(value) not in (int, float) or not (-float("inf") < value < float("inf"))):
            raise ValueError(f"{name} must be a finite number or null")
        if name.endswith("_seconds") and value is not None and value < 0:
            raise ValueError(f"{name} must be non-negative")
    if battle.get("attack_error") is not None and not isinstance(battle["attack_error"], str):
        raise ValueError("attack_error must be a string or null")

    allowed = {item.name for item in fields(BattleResult)}
    return BattleResult(**{key: value for key, value in battle.items() if key in allowed})


def record_battle(payload: dict, path: Path | str = LAST_BATTLE) -> Path:
    target = Path(path)
    text = json.dumps(payload, indent=2) + "\n"
    run_id = (payload.get("decision") or {}).get("run_id")
    if target.resolve() == LAST_BATTLE.resolve() and isinstance(run_id, str) and RUN_ID.fullmatch(run_id):
        replace_text(RUN_HISTORY / f"{run_id}.json", text)
    replace_text(target, text)
    return target


def load_battle(path: Path | str = LAST_BATTLE) -> dict | None:
    target = Path(path)
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding="utf-8"))


def latest_evaluation(path: Path | str = LAST_BATTLE) -> dict | None:
    """Return the current snapshot when it carries an evaluation ID."""
    try:
        payload = load_battle(path)
    except (OSError, ValueError):
        return None
    decision = payload.get("decision") if isinstance(payload, dict) else None
    return payload if isinstance(decision, dict) and decision.get("run_id") else None


def paired_recovery_results(path: Path) -> dict | None:
    """Project the confirmed, clean recovery times from the recorded trial pairs."""
    try:
        trials = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return None

    modes = ("defender-enabled", "observe-only")
    by_pair: dict[int, dict[str, float | None]] = {}
    for trial in trials:
        if not isinstance(trial, dict):
            return None
        number = trial.get("trial")
        mode = trial.get("configuration")
        if type(number) is not int or number < 1 or mode not in modes:
            return None

        pair = by_pair.setdefault(number, {})
        if mode in pair:
            return None
        seconds = trial.get("recovery_seconds")
        verified = (
            trial.get("recovered") is True
            and trial.get("cleanup_ok") is True
            and type(trial.get("chaos_objects_remaining")) is int
            and trial["chaos_objects_remaining"] == 0
            and trial.get("attack_error") is None
            and type(seconds) in (int, float)
            and 0 <= seconds < float("inf")
        )
        pair[mode] = seconds if verified else None

    pairs = []
    for number, pair in sorted(by_pair.items()):
        enabled, observe_only = (pair.get(mode) for mode in modes)
        if enabled is not None and observe_only is not None:
            pairs.append({
                "trial": number,
                "defender_enabled_seconds": enabled,
                "observe_only_seconds": observe_only,
                "seconds_saved": round(observe_only - enabled, 1),
            })
    return {"detector": "multi-session", "pairs": pairs, "total_pairs": len(by_pair)} if trials else None
