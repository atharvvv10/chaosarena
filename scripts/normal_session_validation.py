"""Calibrate and evaluate the Defender on separate, fault-free Kind sessions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from attacker.kubectl import kubectl_path
from controller.run_lock import evaluation_slot
from controller.storage import replace_text
from defender.collect import prometheus_ready, sample_once
from defender.features import FEATURE_NAMES, vector_from
from defender.model import DEFAULT_MODEL, Detector


CONTEXT = "kind-chaosarena"
NAMESPACE = "shop-test"
LOCAL_PORT = 19091
WARMUP_SECONDS = 45
SAMPLE_INTERVAL_SECONDS = 35
SESSIONS = (
    ("train-a", 4, False),
    ("train-b", 4, True),
    ("holdout-a", 3, True),
    ("holdout-b", 3, True),
)


def kubectl(*args: str) -> str:
    result = subprocess.run(
        [kubectl_path(), "--context", CONTEXT, "-n", NAMESPACE, *args],
        check=True, capture_output=True, text=True, timeout=90,
    )
    return result.stdout


def verify_normal_lab() -> dict[str, int]:
    faults = json.loads(kubectl("get", "podchaos,networkchaos,stresschaos", "-o", "json"))
    if faults["items"]:
        raise RuntimeError("Fault objects are present in the normal-traffic namespace.")
    counts = {}
    for item in lab_deployments():
        name = item["metadata"]["name"]
        desired = item["spec"]["replicas"]
        if item["status"].get("readyReplicas", 0) != desired:
            raise RuntimeError(f"{name} does not have its expected replicas ready.")
        counts[name] = desired
    if counts.get("loadgen") != 1 or counts.get("product-service") != 2:
        raise RuntimeError("Expected one load generator and two product-service replicas.")
    return counts


def lab_deployments() -> list[dict]:
    return json.loads(kubectl("get", "deployments", "-o", "json"))["items"]


def ready_loadgen() -> dict:
    pods = json.loads(kubectl("get", "pods", "-l", "app=loadgen", "-o", "json"))["items"]
    ready = [
        pod["metadata"] for pod in pods
        if not pod["metadata"].get("deletionTimestamp")
        and any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))
    ]
    if len(ready) != 1:
        raise RuntimeError("Expected a single ready synthetic load-generator pod.")
    return ready[0]


def record_session(root: Path, name: str, count: int, restart: bool, replicas: dict[str, int]) -> list[dict]:
    if restart:
        kubectl("rollout", "restart", "deployment/loadgen")
        kubectl("rollout", "status", "deployment/loadgen", "--timeout=80s")
        time.sleep(WARMUP_SECONDS)
    pod = ready_loadgen()
    print(f"{name}: {pod['name']}", flush=True)
    records = []
    for index in range(count):
        if verify_normal_lab() != replicas or ready_loadgen()["uid"] != pod["uid"]:
            raise RuntimeError("The lab changed during sample collection.")
        vector = vector_from(sample_once("30s"))
        features = dict(zip(FEATURE_NAMES, vector))
        if any(features[f"{service}_request_rate"] <= 0 for service in ("loadgen", "order-service", "product-service")):
            raise RuntimeError("Required services lack active traffic in the sample.")
        records.append({
            "session": name,
            "sample": index + 1,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "loadgen_pod": pod["name"],
            "loadgen_uid": pod["uid"],
            "features": features,
        })
        replace_text(root / f"{name}.json", json.dumps(records, indent=2) + "\n")
        print(f"  sample {index + 1}/{count} saved", flush=True)
        if index + 1 < count:
            time.sleep(SAMPLE_INTERVAL_SECONDS)
    return records


def model_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train_candidate(root: Path, samples: list[dict]) -> Path:
    path = root / "candidate.joblib"
    vectors = [[sample["features"][feature] for feature in FEATURE_NAMES] for sample in samples]
    with (root / "calibration.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(FEATURE_NAMES)
        writer.writerows(vectors)
    Detector.train(vectors).save(path)
    return path


def scores(samples: list[dict], detector: Detector) -> list[dict]:
    checked = []
    for sample in samples:
        vector = [sample["features"][feature] for feature in FEATURE_NAMES]
        score = detector.score(vector)
        checked.append({
            "session": sample["session"],
            "sample": sample["sample"],
            "score": round(score, 6),
            "alert": score > detector.threshold,
        })
    return checked


def summarize(root: Path, reference: Path, replicas: dict[str, int]) -> dict:
    sessions = [
        json.loads((root / f"{name}.json").read_text(encoding="utf-8"))
        for name, _, _ in SESSIONS
    ]
    for records, (name, count, _) in zip(sessions, SESSIONS, strict=True):
        if len(records) != count or any(sample["session"] != name for sample in records):
            raise RuntimeError(f"Incomplete or mismatched records for {name}.")
    seen = [set(sample["loadgen_uid"] for sample in records) for records in sessions]
    if any(len(uids) != 1 for uids in seen) or len(set.union(*seen)) != len(SESSIONS):
        raise RuntimeError("The experiment requires four distinct load-generator pods.")

    training = [sample for records in sessions[:2] for sample in records]
    holdout = [sample for records in sessions[2:] for sample in records]
    candidates = {"published": DEFAULT_MODEL, "single-session": reference, "multi-session": root / "candidate.joblib"}
    frozen = json.loads((root / "frozen-models.json").read_text(encoding="utf-8"))
    results = {}
    for name, path in candidates.items():
        if model_hash(path) != frozen[name]:
            raise RuntimeError(f"The {name} model differs from the one frozen before holdout.")
        detector = Detector.load(path)
        decisions = scores(holdout, detector)
        results[name] = {
            "threshold": detector.threshold,
            "alerts": sum(item["alert"] for item in decisions),
            "windows": len(holdout),
            "scores": decisions,
        }
    return {
        "context": CONTEXT, "namespace": NAMESPACE, "replicas": replicas,
        "training_windows": len(training), "holdout_windows": len(holdout),
        "candidate_passed_pilot": results["multi-session"]["alerts"] == 0,
        "models": results,
    }


def validate(root: Path, reference: Path) -> None:
    replicas = verify_normal_lab()
    root.mkdir(parents=True, exist_ok=False)
    os.environ["PROMETHEUS_URL"] = f"http://127.0.0.1:{LOCAL_PORT}"
    with (root / "port-forward.log").open("w", encoding="utf-8") as log:
        forward = subprocess.Popen([
            kubectl_path(), "--context", CONTEXT, "-n", "monitoring", "port-forward",
            "--address", "127.0.0.1", "service/prometheus", f"{LOCAL_PORT}:9090",
        ], stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(20):
                if forward.poll() is not None:
                    raise RuntimeError("The local Prometheus port-forward exited.")
                if prometheus_ready(timeout=1):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Prometheus did not become ready.")

            training = [
                sample for name, count, restart in SESSIONS[:2]
                for sample in record_session(root, name, count, restart, replicas)
            ]
            candidate = train_candidate(root, training)
            candidates = {"published": DEFAULT_MODEL, "single-session": reference, "multi-session": candidate}
            frozen = {name: model_hash(path) for name, path in candidates.items()}
            replace_text(root / "frozen-models.json", json.dumps(frozen, indent=2) + "\n")
            print("Models frozen before holdout collection.", flush=True)

            for name, count, restart in SESSIONS[2:]:
                record_session(root, name, count, restart, replicas)
            result = summarize(root, reference, replicas)
            replace_text(root / "summary.json", json.dumps(result, indent=2) + "\n")
            for name, counts in result["models"].items():
                print(f"{name}: {counts['alerts']}/{counts['windows']} holdout alerts", flush=True)
        finally:
            forward.terminate()
            forward.wait(timeout=10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--single-session-model", required=True, type=Path)
    parser.add_argument("--check", action="store_true", help="verify saved results offline without starting the lab")
    args = parser.parse_args()
    if args.check:
        recorded = json.loads((args.out / "summary.json").read_text(encoding="utf-8"))
        if summarize(args.out, args.single_session_model, recorded["replicas"]) != recorded:
            raise SystemExit("Saved scores do not match the recorded samples and frozen models.")
        print("Saved scores match the recorded samples and frozen models.")
        return
    with evaluation_slot():
        validate(args.out, args.single_session_model)


if __name__ == "__main__":
    main()
