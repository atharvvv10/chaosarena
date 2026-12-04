"""Regression tests for the final correctness fixes."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

import pytest

from controller import api, run_lock
from controller import battle as battle_module
from controller.battle import ControllerError, BattleRunner, recovery_confirmed
from controller.evidence import record_battle
from controller.score import BattleResult

ROOT = Path(__file__).resolve().parents[1]


def _perfect() -> BattleResult:
    return BattleResult(
        attack="network-latency",
        target="payment-service",
        version="v9.9.9",
        detected=True,
        detection_seconds=9.5,
        recovered=True,
        final_score=0.56,
        defender_threshold=0.74,
        cleanup_ok=True,
        chaos_objects_remaining=0,
        diagnosis={"category": "latency_spike", "service": "order-service"},
        action_taken={"action": "restart", "service": "order-service"},
    )


def test_recovery_requires_normal_final_measurement():
    assert recovery_confirmed({"score": 0.56, "anomaly": False}, 0.74) is True
    assert recovery_confirmed({"score": 0.81, "anomaly": False}, 0.74) is False
    assert recovery_confirmed({"score": 0.56, "anomaly": True}, 0.74) is False


def test_missing_or_invalid_final_measurements_never_confirm_recovery():
    valid = {"score": 0.56, "anomaly": False}
    invalid = [
        {},
        {"score": 0.56},
        {"anomaly": False},
        {"score": "not-a-number", "anomaly": False},
        {"score": float("nan"), "anomaly": False},
        {"score": float("inf"), "anomaly": False},
        {"score": True, "anomaly": False},
        {"score": 0.56, "anomaly": "false"},
        {"score": 0.56, "anomaly": None},
        None,
    ]

    assert recovery_confirmed(valid, 0.74) is True
    for final in invalid:
        assert recovery_confirmed(final, 0.74) is False


def test_earlier_verification_cannot_override_abnormal_final_measurement(
    monkeypatch, tmp_path
):
    detections = iter(
        [
            {"score": 0.3, "threshold": 0.7, "anomaly": False},
            {"score": 0.9, "threshold": 0.7, "anomaly": True},
            {"score": 0.8, "threshold": 0.7, "anomaly": True},
        ]
    )
    verification_calls: list[dict] = []

    def fake_run_cli(module: str, *args: str, **kwargs: object) -> dict:
        if module == "attacker.cli" and args[0] == "status":
            return {"chaos_objects": []}
        if module == "defender.cli" and args[0] == "detect":
            return next(detections)
        if module == "defender.cli" and args[0] == "run":
            verification_calls.append({"recovered": True})
            return {"verification": {"recovered": True}}
        raise AssertionError(f"unexpected CLI call: {module} {args}")

    class FakeProcess:
        def __init__(self) -> None:
            self.polls = 0

        def poll(self) -> int | None:
            self.polls += 1
            return None if self.polls == 1 else 0

        def wait(self, timeout: float | None = None) -> int:
            return 0

    def fake_popen(command: list[str], **kwargs: object) -> FakeProcess:
        handle = kwargs["stdout"]
        handle.write(json.dumps({"ok": True, "cleanup_ok": True}) + "\n")
        return FakeProcess()

    monkeypatch.setattr(battle_module, "run_cli", fake_run_cli)
    monkeypatch.setattr(battle_module.subprocess, "Popen", fake_popen)

    runner = BattleRunner(
        poll_interval=0.01,
        defender_wait=1.0,
        settle_seconds=0,
        startup_settle_seconds=0,
        log_path=tmp_path / "last_attack.json",
    )
    result = runner.run()

    assert verification_calls == [{"recovered": True}]
    assert result.detected is True
    assert result.recovered is False
    assert result.final_score == 0.8
    assert result.recovery_seconds is None


def test_new_evaluation_refreshes_the_incident_report(monkeypatch, tmp_path):
    result = _perfect()
    result.attack = "pod-kill"
    report_path = tmp_path / "incident_report.md"

    monkeypatch.setattr(api, "REPORT_FILE", report_path)
    monkeypatch.setattr(
        api,
        "BattleRunner",
        lambda **kwargs: SimpleNamespace(run=lambda **run_kwargs: result),
    )
    monkeypatch.setattr(api, "record_decision", lambda decision: None)
    monkeypatch.setattr(api, "record_battle", lambda payload: None)

    response = TestClient(api.app).post(
        "/gate/evaluate",
        json={"attack": "pod-kill", "version": "v9.9.9", "threshold": 70},
    )

    assert response.status_code == 200
    text = report_path.read_text(encoding="utf-8")
    assert "pod-kill" in text
    assert "v9.9.9" in text
    assert response.json()["report"]["text"] == text


def test_gate_api_and_cli_use_the_selected_frozen_detector(monkeypatch, capsys):
    from controller import cli
    from controller.detector_profiles import CANDIDATE_DIR

    calls = []
    def runner(**configuration):
        def run(**arguments):
            calls.append((configuration, arguments))
            return _perfect()
        return SimpleNamespace(run=run)

    monkeypatch.setattr(api, "_refresh_report", lambda payload: {})
    monkeypatch.setattr(cli, "write_report", lambda payload: None)
    for module in (api, cli):
        monkeypatch.setattr(module, "BattleRunner", runner)
        monkeypatch.setattr(module, "record_decision", lambda decision: None)
        monkeypatch.setattr(module, "record_battle", lambda payload: None)

    client = TestClient(api.app)
    response = client.post("/gate/evaluate", json={"detector": "multi-session"})
    assert response.status_code == 200
    assert response.json()["decision"]["detector_profile"] == "multi-session"
    assert client.post("/gate/evaluate", json={"detector": "custom.joblib"}).status_code == 422

    assert cli.main(["evaluate", "--detector", "multi-session"]) == 0
    assert json.loads(capsys.readouterr().out)["decision"]["detector_profile"] == "multi-session"
    assert len(calls) == 2
    for configuration, arguments in calls:
        assert configuration["defender_model"] == CANDIDATE_DIR / "candidate.joblib"
        assert configuration["defender_data"] == CANDIDATE_DIR / "calibration.csv"
        assert arguments["require_normal_start"] is True

    default = client.post("/gate/evaluate", json={})
    assert default.json()["decision"]["detector_profile"] == "default"
    assert calls[-1][0]["defender_model"] is None
    assert calls[-1][1]["require_normal_start"] is False


def test_gate_lock_rejects_concurrent_api_and_cli_requests(tmp_path, monkeypatch, capsys):
    from controller import cli

    def unexpected_runner(*args, **kwargs):
        pytest.fail("a busy lab must not start a second battle")

    monkeypatch.setattr(run_lock, "LOCK_FILE", tmp_path / "evaluation.lock")
    monkeypatch.setattr(api, "BattleRunner", unexpected_runner)
    monkeypatch.setattr(cli, "BattleRunner", unexpected_runner)
    with run_lock.evaluation_slot():
        response = TestClient(api.app).post("/gate/evaluate", json={})
        assert response.status_code == 409
        assert "Another gate evaluation is running" in response.json()["detail"]
        assert cli.main(["evaluate"]) == 2
        assert "Another gate evaluation is running" in capsys.readouterr().err


def test_gate_lock_is_shared_across_processes_and_released_after_failure(tmp_path, monkeypatch):
    lock_path = tmp_path / "evaluation.lock"
    monkeypatch.setattr(run_lock, "LOCK_FILE", lock_path)
    script = """
import sys
from pathlib import Path
from controller import run_lock

run_lock.LOCK_FILE = Path(sys.argv[1])
try:
    with run_lock.evaluation_slot():
        pass
except run_lock.EvaluationBusy:
    sys.exit(2)
"""
    command = [sys.executable, "-c", script, str(lock_path)]
    with pytest.raises(RuntimeError, match="simulated failure"):
        with run_lock.evaluation_slot():
            assert subprocess.run(command, cwd=ROOT, check=False, timeout=10).returncode == 2
            raise RuntimeError("simulated failure")
    assert subprocess.run(command, cwd=ROOT, check=False, timeout=10).returncode == 0


def test_evidence_publish_failure_keeps_the_last_complete_snapshot(tmp_path, monkeypatch):
    target = tmp_path / "last_battle.json"
    record_battle({"decision": {"version": "previous"}}, target)
    before = target.read_bytes()

    def replace_fails(path, destination):
        raise PermissionError("simulated replace failure")

    monkeypatch.setattr(Path, "replace", replace_fails)
    with pytest.raises(PermissionError):
        record_battle({"decision": {"version": "next"}}, target)
    assert target.read_bytes() == before
    assert list(tmp_path.iterdir()) == [target]


def test_snapshot_drives_report_and_latest_decision_when_exports_fail(monkeypatch, tmp_path):
    result = _perfect()
    battle_path = tmp_path / "last_battle.json"
    stale_report = tmp_path / "incident_report.md"
    stale_report.write_text("Previous run report", encoding="utf-8")

    def failed_write(*args, **kwargs):
        raise OSError("simulated write failure")

    monkeypatch.setattr(run_lock, "LOCK_FILE", tmp_path / "evaluation.lock")
    monkeypatch.setattr(api, "LAST_BATTLE_FILE", battle_path)
    monkeypatch.setattr(api, "REPORT_FILE", stale_report)
    monkeypatch.setattr(api, "BattleRunner", lambda **kwargs: SimpleNamespace(run=lambda **args: result))
    monkeypatch.setattr(api, "record_battle", lambda payload: record_battle(payload, battle_path))
    monkeypatch.setattr(api, "record_decision", failed_write)
    monkeypatch.setattr(api, "write_report", failed_write)
    monkeypatch.setattr(api, "recent_decisions", lambda limit: [{"version": "previous"}])
    client = TestClient(api.app)
    response = client.post("/gate/evaluate", json={})
    assert response.status_code == 200
    payload = response.json()
    decision = payload["decision"]
    assert decision["run_id"]
    assert payload["warnings"]
    assert "v9.9.9" in payload["report"]["text"]
    assert payload["report"]["warning"]
    snapshot = client.get("/evidence").json()["last_battle"]
    assert snapshot["decision"] == decision
    assert snapshot["report"]["text"] == payload["report"]["text"]
    assert client.get("/gate/last").json()["decision"] == decision
    assert client.get("/gate/history?limit=1").json()["decisions"] == [
        {**decision, "detail_id": decision["run_id"]},
    ]
    assert client.get("/report/latest").json()["text"] == payload["report"]["text"]
    assert stale_report.read_text(encoding="utf-8") == "Previous run report"


def test_latest_report_uses_the_shared_report_file_constant(monkeypatch, tmp_path):
    report_path = tmp_path / "incident_report.md"
    report_path.write_text("# Current incident\n", encoding="utf-8")
    monkeypatch.setattr(api, "REPORT_FILE", report_path)

    client = TestClient(api.app)
    present = client.get("/report/latest")
    assert present.status_code == 200
    assert present.json() == {
        "file": str(report_path),
        "text": "# Current incident\n",
    }

    monkeypatch.setattr(api, "REPORT_FILE", tmp_path / "missing.md")
    absent = client.get("/report/latest")
    assert absent.status_code == 200
    assert absent.json() == {"file": str(tmp_path / "missing.md"), "text": None}


def test_cli_evaluation_also_refreshes_the_report(monkeypatch, tmp_path):
    from controller import cli as controller_cli
    from reporter.report import write_report as real_write_report

    result = _perfect()
    result.attack = "cpu-stress"
    report_path = tmp_path / "cli_incident_report.md"

    monkeypatch.setattr(
        controller_cli,
        "BattleRunner",
        lambda **kwargs: SimpleNamespace(run=lambda **run_kwargs: result),
    )
    monkeypatch.setattr(controller_cli, "record_decision", lambda decision: None)
    monkeypatch.setattr(controller_cli, "record_battle", lambda payload: None)
    monkeypatch.setattr(
        controller_cli,
        "write_report",
        lambda payload: real_write_report(payload, report_path),
    )

    code = controller_cli.main(
        ["evaluate", "--attack", "cpu-stress", "--version", "v9.9.9"]
    )

    assert code == 0
    text = report_path.read_text(encoding="utf-8")
    assert "cpu-stress" in text
    assert "v9.9.9" in text


def test_lab_status_is_distinct_from_api_health(monkeypatch):
    def fake_run_cli(module: str, *args: str, **kwargs: object) -> dict:
        if module == "attacker.cli":
            raise ControllerError("kubectl: no cluster")
        if module == "defender.cli":
            return {"ready": True, "url": "http://localhost:9090"}
        raise AssertionError(f"unexpected CLI call: {module} {args}")

    monkeypatch.setattr(api, "run_cli", fake_run_cli)
    client = TestClient(api.app)

    assert client.get("/health").json()["status"] == "ok"
    payload = client.get("/lab/status").json()
    assert payload["ready"] is False
    assert payload["kubernetes"] == {
        "ready": False,
        "detail": "kubectl: no cluster",
    }
    assert payload["prometheus"] == {
        "ready": True,
        "detail": "http://localhost:9090",
    }


def test_frontend_distinguishes_api_from_lab_readiness():
    api_js = (ROOT / "dashboard" / "src" / "api.js").read_text(encoding="utf-8")
    app = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "dashboard" / "src").glob("*.jsx"))

    assert "getLabStatus" in api_js
    assert "'/lab/status'" in api_js
    assert "labReady" in app
    assert "Replay mode" in app
    assert "API offline" in app
    assert "Lab ready" in app


def test_validation_aborts_before_fault_when_the_starting_metrics_are_anomalous(monkeypatch, tmp_path):
    def run_cli(module, command, **kwargs):
        if (module, command) == ("attacker.cli", "status"):
            return {"chaos_objects": []}
        if (module, command) == ("defender.cli", "detect"):
            return {"score": 0.9, "threshold": 0.7, "anomaly": True}
        pytest.fail(f"unexpected command: {module} {command}")

    monkeypatch.setattr(battle_module, "run_cli", run_cli)
    log = tmp_path / "fault.json"
    runner = BattleRunner(startup_settle_seconds=0, log_path=log)
    with pytest.raises(ControllerError, match="baseline remained anomalous"):
        runner.run(require_normal_start=True)
    assert not log.exists()


def test_observe_only_battle_polls_without_diagnosing_or_acting(monkeypatch, tmp_path):
    detections = iter(
        [
            {"score": 0.3, "threshold": 0.7, "anomaly": False},
            {"score": 0.9, "threshold": 0.7, "anomaly": True},
            {"score": 0.3, "threshold": 0.7, "anomaly": False},
        ]
    )
    run_calls: list[tuple[str, ...]] = []

    def fake_run_cli(module: str, *args: str, **kwargs: object) -> dict:
        if module == "attacker.cli" and args[0] == "status":
            return {"chaos_objects": []}
        if module == "defender.cli" and args[0] == "detect":
            return next(detections)
        if module == "defender.cli" and args[0] == "run":
            run_calls.append(args)
            raise AssertionError("observe-only trial must not run remediation")
        raise AssertionError(f"unexpected CLI call: {module} {args}")

    class FakeProcess:
        def __init__(self) -> None:
            self.polls = 0

        def poll(self) -> int | None:
            self.polls += 1
            return None if self.polls == 1 else 0

        def wait(self, timeout: float | None = None) -> int:
            return 0

    def fake_popen(command: list[str], **kwargs: object) -> FakeProcess:
        handle = kwargs["stdout"]
        handle.write(json.dumps({"ok": True, "cleanup_ok": True}) + "\n")
        return FakeProcess()

    monkeypatch.setattr(battle_module, "run_cli", fake_run_cli)
    monkeypatch.setattr(battle_module.subprocess, "Popen", fake_popen)

    runner = BattleRunner(
        poll_interval=0.01,
        settle_seconds=0,
        startup_settle_seconds=0,
        log_path=tmp_path / "observe_only.json",
    )
    result = runner.run(remediate=False)

    assert run_calls == []
    assert result.detected is True
    assert result.diagnosis is None
    assert result.action_taken is None
    assert result.recovered is True


def test_optional_post_detection_observation_records_anomaly_span(monkeypatch, tmp_path):
    normal = {"score": 0.3, "threshold": 0.7, "anomaly": False}
    detections = iter(
        [
            normal,
            {"score": 0.9, "threshold": 0.7, "anomaly": True},
            {"score": 0.9, "threshold": 0.7, "anomaly": True},
            normal,
        ]
    )
    hook_calls: list[float] = []

    def fake_run_cli(module: str, *args: str, **kwargs: object) -> dict:
        if module == "attacker.cli" and args[0] == "status":
            return {"chaos_objects": []}
        if module == "defender.cli" and args[0] == "detect":
            return next(detections, normal)
        if module == "defender.cli" and args[0] == "run":
            return {
                "diagnosis": {"category": "latency_spike"},
                "action_taken": {"action": "restart", "service": "order-service"},
            }
        raise AssertionError(f"unexpected CLI call: {module} {args}")

    class FakeProcess:
        def __init__(self) -> None:
            self.polls = 0

        def poll(self) -> int | None:
            self.polls += 1
            return None if self.polls <= 4 else 0

        def wait(self, timeout: float | None = None) -> int:
            return 0

    def fake_popen(command: list[str], **kwargs: object) -> FakeProcess:
        handle = kwargs["stdout"]
        handle.write(json.dumps({"ok": True, "cleanup_ok": True}) + "\n")
        return FakeProcess()

    def fake_hook(elapsed: float) -> dict:
        hook_calls.append(elapsed)
        return {"stressed_pod": "order-service-abc123"}

    monkeypatch.setattr(battle_module, "run_cli", fake_run_cli)
    monkeypatch.setattr(battle_module.subprocess, "Popen", fake_popen)

    runner = BattleRunner(
        poll_interval=0.05,
        settle_seconds=0,
        startup_settle_seconds=0,
        log_path=tmp_path / "observed.json",
    )
    result = runner.run(
        observe_after_detection=True,
        on_detection=fake_hook,
    )

    assert len(hook_calls) == 1
    assert result.detection_evidence == {"stressed_pod": "order-service-abc123"}
    assert result.anomaly_observations is not None
    assert len(result.anomaly_observations) == 4
    assert result.anomaly_active_seconds is not None
    assert result.anomaly_active_seconds > 0
    assert result.first_normal_after_detection_seconds is not None


def test_paired_study_restores_changed_replica_counts_and_waits_for_remediation(monkeypatch):
    from scripts import experimental_validation as validation
    from scripts import normal_session_validation as normal_validation

    expected = {"order-service": 2, "product-service": 2, "loadgen": 1}
    commands = []
    monkeypatch.setattr(validation, "_lab_replica_counts", lambda: {**expected, "product-service": 3})
    monkeypatch.setattr(normal_validation, "verify_normal_lab", lambda: expected)
    monkeypatch.setattr(normal_validation, "kubectl", lambda *args: commands.append(args))

    validation._restore_lab_replicas(expected, {"service": "order-service"})

    assert commands == [
        ("scale", "deployment/product-service", "--current-replicas=3", "--replicas=2", "--timeout=45s"),
        ("rollout", "status", "deployment/order-service", "--timeout=70s"),
        ("rollout", "status", "deployment/product-service", "--timeout=70s"),
    ]


def test_history_can_open_an_earlier_run_after_a_newer_run_replaces_latest(tmp_path, monkeypatch):
    from controller import evidence as storage
    from controller.gate import evaluate_gate
    from controller.score import score_battle

    latest = tmp_path / "last.json"
    archive = tmp_path / "runs"
    monkeypatch.setattr(storage, "LAST_BATTLE", latest)
    monkeypatch.setattr(storage, "RUN_HISTORY", archive)
    monkeypatch.setattr(api, "LAST_BATTLE_FILE", latest)
    monkeypatch.setattr(api, "RUN_HISTORY", archive)

    for version, seconds in [("before", 45.1), ("after", 22.4)]:
        battle = _perfect()
        battle.version = version
        battle.recovery_seconds = seconds
        score = score_battle(battle)
        decision = evaluate_gate(battle, score)
        record_battle({"battle": battle.as_dict(), "score": score.as_dict(), "decision": decision.as_dict()}, latest)
        if version == "before":
            first_id = decision.run_id

    response = TestClient(api.app).get(f"/gate/history/{first_id}")
    assert response.status_code == 200
    assert response.json()["decision"]["version"] == "before"
    assert response.json()["battle"]["recovery_seconds"] == 45.1
    assert TestClient(api.app).get("/gate/history/not-a-run").status_code == 404


def test_standalone_export_uses_fixed_archives_and_names_the_candidate(monkeypatch, tmp_path):
    from scripts.export_dashboard_demo import export

    monkeypatch.setattr(api, "LAST_BATTLE_FILE", tmp_path / "missing-live-battle.json")
    monkeypatch.setattr(api, "AI_RUNTIME_DIR", tmp_path / "missing-runtime")
    bundle = export()
    assert export() == bundle
    current = bundle["responses"]["/evidence"]["last_battle"]
    assert current["battle"]["detection_seconds"] == 5.4
    assert current["battle"]["recovery_seconds"] == 71.1
    assert current["battle"]["duration_seconds"] == 60
    assert current["decision"]["version"] == "paired-candidate-2026-12-03-defender-enabled-02"
    assert current["decision"]["checks"]
    assert current["decision"]["version"] in bundle["responses"]["/report/latest"]["text"]
    ai_notes = bundle["responses"]["/ai/reasoning"]["recorded_run"]
    assert ai_notes["evaluated_at"].startswith("2026-11-24")
    assert ai_notes["recovered"] and ai_notes["final_score"] < ai_notes["threshold"]
    assert bundle["responses"]["/lab/status"]["ready"] is False
    decisions = bundle["responses"]["/gate/history"]["decisions"]
    assert sum(item.get("detector_profile") == "multi-session" for item in decisions) == 4
    assert all(bundle["details"][item["detail_id"]]["battle"] for item in decisions)
    assert bundle["pairedTrials"] == api.PAIRED_RECOVERY_TRIALS_FILE.read_text(encoding="utf-8")


def test_experimental_summary_reports_trials_and_holdout(tmp_path):
    from scripts import experimental_validation as validation

    trials_file = tmp_path / "trials.jsonl"
    trials_file.write_text(
        "\n".join(
            json.dumps(record)
            for record in [
                {
                    "trial": 1,
                    "configuration": "defender-enabled",
                    "status": "completed",
                    "detected": True,
                    "detection_seconds": 12.0,
                    "recovered": True,
                    "recovery_seconds": 60.0,
                    "defender_action_occurred": True,
                    "gate_verdict": "PROMOTE",
                    "final_score": 0.4,
                },
                {
                    "trial": 1,
                    "configuration": "observe-only",
                    "status": "completed",
                    "detected": True,
                    "detection_seconds": 14.0,
                    "recovered": True,
                    "recovery_seconds": 70.0,
                    "defender_action_occurred": False,
                    "gate_verdict": "PROMOTE",
                    "final_score": 0.5,
                },
                {
                    "trial": 2,
                    "configuration": "observe-only",
                    "status": "error",
                    "error": "baseline remained anomalous",
                },
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    holdout_file = tmp_path / "holdout.jsonl"
    holdout_file.write_text(
        "\n".join(
            json.dumps({"valid": True, "anomaly": anomaly, "score": score})
            for anomaly, score in [
                (False, 0.2),
                (False, 0.3),
                (False, 0.4),
                (True, 0.9),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    payload = validation.write_summary(
        trials_file, holdout_file, tmp_path / "summary.json", None, None
    )

    assert payload["configurations"]["defender-enabled"]["detection_rate"] == 1.0
    assert payload["configurations"]["observe-only"]["recovery_seconds"]["median"] == 70
    assert payload["configurations"]["observe-only"]["gate_verdicts"] == {"PROMOTE": 1}
    assert payload["paired_recovery_delta_seconds"]["median"] == 10
    assert payload["holdout_normal"]["false_positives"] == 1
    assert payload["holdout_normal"]["false_positive_rate"] == 0.25
    sign = payload["paired_recovery_delta_seconds"]
    assert sign["sign_test_all_pairs"]["two_sided_p"] == 1.0
    assert sign["sign_test_acted_subgroup_post_hoc"]["n"] == 1


def test_exact_sign_test_matches_binomial_tail():
    from scripts import experimental_validation as validation

    assert validation._sign_test(8, 2)["two_sided_p"] == 0.109375
    assert validation._sign_test(8, 1)["two_sided_p"] == 0.039062
    assert validation._sign_test(5, 5)["two_sided_p"] == 1.0


def test_experimental_validation_report_has_required_sections_without_placeholders():
    report = (ROOT / "docs" / "EXPERIMENTAL_VALIDATION.md").read_text(
        encoding="utf-8"
    )
    for heading in [
        "Experimental questions and hypotheses",
        "Environment and methodology",
        "Trial-level results and summary statistics",
        "Defender-enabled versus observe-only comparison",
        "Detector evaluation results",
        "Unexpected findings and limitations",
        "Reproduction instructions",
    ]:
        assert heading in report
    assert "[RESULTS PENDING" not in report
    assert "HOLDOUT RESULTS PENDING" not in report


def test_frozen_evidence_snapshot_can_be_restored(monkeypatch, tmp_path):
    from scripts import experimental_validation as validation

    action_log = tmp_path / "defender_actions.jsonl"
    action_log.write_text("original\n", encoding="utf-8")
    monkeypatch.setattr(validation, "BACKUP_DIR", tmp_path / "frozen_backup")
    monkeypatch.setattr(validation, "MUTABLE_FROZEN_FILES", [action_log])

    validation.snapshot_frozen()
    action_log.write_text("original\nnew-action\n", encoding="utf-8")
    validation.restore_frozen()

    assert action_log.read_text(encoding="utf-8") == "original\n"
    assert not validation.BACKUP_DIR.exists()
