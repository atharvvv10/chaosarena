"""Export a standalone dashboard snapshot from the project's recorded study files."""
import json
from pathlib import Path

from controller import api
from controller.detector_profiles import CANDIDATE_DIR
from controller.evidence import battle_from_evidence, decision_history_id
from reporter.redaction import redact_keys


def paired_battles(raw: str) -> list[dict]:
    candidate = json.loads((CANDIDATE_DIR / "frozen-models.json").read_text(encoding="utf-8"))["multi-session"]
    runs = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        trial = json.loads(line)
        if trial.get("model_sha256") != candidate or trial.get("gate_verdict") not in {"PROMOTE", "BLOCK"}:
            continue
        battle = battle_from_evidence(trial).as_dict()
        decision = {key: trial[key] for key in ("version", "attack", "target", "score", "grade")}
        decision.update(
            evaluated_at=trial["ended_at"],
            verdict=trial["gate_verdict"],
            reasons=trial["gate_reasons"],
            detector_profile="multi-session",
        )
        runs.append({"battle": battle, "decision": decision, "score": {
            "score": trial["score"], "grade": trial["grade"], "deductions": trial["deductions"],
        }})
    return runs


def export() -> dict:
    # Deliberately source fixed research archives instead of the live decision
    # log, active run snapshots, or local AI runtime directory.
    archives = [api._read_evidence(path) for path in api.ARCHIVED_BATTLES]
    if any(not bundle or not isinstance(bundle.get("decision"), dict) for bundle in archives):
        raise RuntimeError("The recorded demo battles are missing or invalid.")
    latest = archives[0]
    evidence = api._evidence_view(latest)
    if not evidence["paired_recovery"]:
        raise RuntimeError("The recorded paired recovery evidence is missing or invalid.")

    decisions = []
    details = {}
    raw = Path(api.PAIRED_RECOVERY_TRIALS_FILE).read_bytes().decode("utf-8")
    for bundle in sorted([*archives, *paired_battles(raw)], key=lambda item: item["decision"].get("evaluated_at", ""), reverse=True):
        decision = bundle["decision"]
        detail_id = decision_history_id(decision)
        details[detail_id] = api._history_detail(bundle)
        decisions.append({**decision, "detail_id": detail_id})

    ai = api._ai_reasoning_view(api._ai_files(include_runtime=False))
    ai["report"].pop("saved_to", None)
    report = evidence["last_battle"]["report"]
    return {
        "responses": {
            "/health": {"status": "ok"},
            "/lab/status": {"ready": False},
            "/evidence": evidence,
            "/gate/last": {"decision": latest["decision"]},
            "/gate/history": {"decisions": decisions},
            "/report/latest": report,
            "/rl/policy": api.rl_policy(),
            "/ai/reasoning": ai,
        },
        "details": details,
        "pairedTrials": raw,
    }


if __name__ == "__main__":
    serialized = json.dumps(export(), ensure_ascii=True, allow_nan=False)
    if redact_keys(serialized) != serialized:
        raise RuntimeError("A key-like value was found in the recorded evidence. The demo was not exported.")
    print(serialized)
