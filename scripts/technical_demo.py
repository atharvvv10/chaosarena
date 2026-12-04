"""Short technical demonstration built only from real ChaosArena artifacts.

The replay does not run a cluster battle and does not fake one. It reads the
committed headline evidence and the real live audit artifact, calls the real
scoring/gate code, and shows that release decisions are recomputed from recorded
battle facts rather than trusted from the verdict stored in the evidence.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ci.gate import check_bundle, load_bundle
from controller.evidence import battle_from_evidence
from controller.gate import DEFAULT_THRESHOLD, evaluate_gate
from controller.score import score_battle

HEADLINE = ROOT / "ml" / "last_battle.json"
ATTACK_LOG = ROOT / "ml" / "last_attack.json"
BAD_RELEASE = ROOT / "ml" / "bad_release_experiment.json"
AUDIT_BLOCK = ROOT / "docs" / "audit" / "live_battle_2026-11-20.json"
AUDIT_MISSED = ROOT / "docs" / "audit" / "live_battle_recalibrated_2026-11-20.json"

REQUIRED = [HEADLINE, ATTACK_LOG, BAD_RELEASE, AUDIT_BLOCK, AUDIT_MISSED]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run(module_args: list[str]) -> str:
    result = subprocess.run(
        [sys.executable, "-m", *module_args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"{' '.join(module_args)} failed: {result.stderr.strip() or result.stdout.strip()}"
        )
    return result.stdout.strip()


class Out:
    def __init__(self, markdown: bool) -> None:
        self.md = markdown

    def title(self, text: str) -> None:
        print(f"# {text}" if self.md else f"\n{'=' * 72}\n{text}\n{'=' * 72}")

    def section(self, number: int, text: str) -> None:
        label = f"{number}. {text}"
        print(f"\n## {label}" if self.md else f"\n--- {label} " + "-" * max(0, 65 - len(label)))

    def line(self, text: str = "") -> None:
        print(text)

    def bullet(self, text: str) -> None:
        print(f"- {text}" if self.md else f"  - {text}")

    def kv(self, key: str, value: object) -> None:
        print(f"- **{key}:** {value}" if self.md else f"  {key:<28} {value}")

    def code(self, text: str, lang: str = "text") -> None:
        print(f"```{lang}\n{text}\n```" if self.md else text)

    def note(self, text: str) -> None:
        print(f"> {text}" if self.md else f"  NOTE: {text}")


def release_comparison(out: Out) -> None:
    out.section(1, "Bad release and rollback")
    evidence = load(BAD_RELEASE)
    for label, key, expected in [
        ("bad payment release", "bad_release", "BLOCK"),
        ("payment rollback", "rollback", "PROMOTE"),
    ]:
        battle = battle_from_evidence(evidence[key]["evidence"])
        scored = score_battle(battle)
        decision = evaluate_gate(battle, scored)
        out.kv(label, f"{decision.score}/{decision.grade}/{decision.verdict}")
        assert decision.verdict == expected
    out.note("The recorded experiment performed the rollback. The release gate recomputes both verdicts.")


def architecture(out: Out) -> None:
    out.section(2, "Architecture and why the release gate exists")
    out.code(
        "attacker (allowlisted Chaos Mesh)\n"
        "    -> defender (Prometheus signals only)\n"
        "        -> controller (score + hard safety gate)\n"
        "            -> dashboard / CI decision history",
    )
    out.line()
    out.bullet("The attacker can only touch namespace shop-test and labelled test services.")
    out.bullet("The defender never imports or reads the attacker; it only observes metrics.")
    out.bullet(
        "The controller recomputes the score from observed facts and requires cleanup "
        "safety, not just a passing number."
    )
    out.bullet(
        "Reason for the gate: a release can look healthy until a controlled fault "
        "exposes it."
    )


def controlled_fault(out: Out) -> None:
    out.section(3, "Controlled fault targeting payment-service")
    manifest = json.loads(run(["attacker.cli", "show", "network-latency", "--target", "payment-service", "--duration", "30"]))
    spec = manifest["spec"]
    attack_log = load(ATTACK_LOG)
    out.kv("attack", manifest["metadata"]["labels"]["chaosarena.io/attack-name"])
    out.kv("kind", manifest["kind"])
    out.kv("namespace", manifest["metadata"]["namespace"])
    out.kv("selector.app", spec["selector"]["labelSelectors"]["app"])
    out.kv("action / direction", f"{spec['action']} / {spec['direction']}")
    out.kv("latency", spec["delay"]["latency"])
    out.kv("duration", spec["duration"])
    out.kv("cleanup label", manifest["metadata"]["labels"]["chaosarena.io/attack"])
    out.line()
    out.kv("real manifest name", attack_log["manifest"])
    out.kv("started -> ended", f"{attack_log['started_at']} -> {attack_log['ended_at']}")
    out.kv("attacker cleanup_ok", attack_log["cleanup_ok"])

    guard = json.loads(run(["attacker.cli", "guard"]))
    out.line()
    out.kv("hard namespace allowlist", ", ".join(guard["allowed_namespaces"]))
    out.bullet("No arbitrary target: every generated fault is checked before kubectl applies it.")


def evidence(out: Out) -> None:
    out.section(4, "Detection, recovery and cleanup evidence")
    payload = load(HEADLINE)
    battle = payload["battle"]
    diagnosis = battle["diagnosis"]
    action = battle["action_taken"]
    out.kv("fault", f"{battle['attack']} on {battle['target']} ({battle['version']})")
    out.kv("detected", f"{battle['detected']} after {battle['detection_seconds']} s")
    out.kv("detection basis", battle["detection_basis"])
    out.kv("diagnosis", f"{diagnosis['category']} / {diagnosis['service']} / confidence {diagnosis['confidence']}")
    out.kv("strongest signal", diagnosis["evidence"][0])
    out.kv("remediation requested", f"{action['action']} on {action['service']} ({action['status']})")
    out.kv("recovered", f"{battle['recovered']} after {battle['recovery_seconds']} s")
    out.kv("final anomaly", f"{battle['final_score']} <= threshold {battle['defender_threshold']}")
    out.kv("cleanup", f"ok={battle['cleanup_ok']}, chaos objects left={battle['chaos_objects_remaining']}")
    out.note("Recovery time is reported separately and can be enforced with a release limit.")


def recompute(path: Path, threshold: int = DEFAULT_THRESHOLD) -> dict:
    result = load_bundle(path)
    scored = score_battle(result)
    decision = evaluate_gate(result, scored, threshold=threshold)
    return {
        "score": scored.score,
        "grade": scored.grade,
        "deductions": scored.deductions,
        "verdict": decision.verdict,
        "reasons": decision.reasons,
        "stored_verdict": load(path).get("decision", {}).get("verdict"),
    }


def scoring(out: Out) -> dict:
    out.section(5, "How the release gate reaches PROMOTE or BLOCK")
    out.bullet("Promotion requires a passing score, fault detection, confirmed recovery, clean fault removal and error-free fault injection.")
    out.bullet("An optional recovery time limit requires a valid measurement within the configured budget.")

    cases = [
        ("committed headline", HEADLINE),
        ("real live audit artifact", AUDIT_BLOCK),
        ("missed fault audit artifact", AUDIT_MISSED),
    ]
    results: dict[str, dict] = {}
    for label, path in cases:
        value = recompute(path)
        results[label] = value
        detail = ", ".join(value["deductions"]) if value["deductions"] else "none"
        out.line()
        out.kv(label, f"{value['score']}/{value['grade']}/{value['verdict']}")
        out.kv("deductions", detail)
        out.kv("gate reasons", "; ".join(value["reasons"]))
        out.kv("historical verdict", str(value["stored_verdict"]))
    return results


def audit(out: Out) -> str:
    out.section(6, "Recompute a verdict from recorded facts")
    out.line(f"Artifact: {AUDIT_BLOCK.relative_to(ROOT).as_posix()}")
    out.line()
    relative_audit = AUDIT_BLOCK.relative_to(ROOT).as_posix()
    out.code(f"python -m ci.gate check --evidence {relative_audit} --expect BLOCK", "sh")
    first_output = run(
        ["ci.gate", "check", "--evidence", relative_audit, "--expect", "BLOCK"]
    )
    out.kv("CLI result", first_output.splitlines()[-1])

    payload = load(AUDIT_BLOCK)
    out.line()
    out.kv("stored decision", f"{payload['decision']['verdict']} / {payload['decision']['score']} / {payload['decision']['grade']}")
    out.line()

    with tempfile.TemporaryDirectory(prefix="chaosarena-demo-") as tmp:
        tampered_path = Path(tmp) / "tampered_battle.json"
        tampered = json.loads(json.dumps(payload))
        tampered["score"] = {"score": 100, "grade": "A", "deductions": []}
        tampered["decision"].update(
            {
                "verdict": "PROMOTE",
                "promote": True,
                "score": 100,
                "grade": "A",
                "reasons": ["score 100 meets threshold 70"],
            }
        )
        tampered_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")
        out.note("Only a temporary copy was edited; the committed artifact is untouched.")
        out.line()
        output = run(
            [
                "ci.gate",
                "check",
                "--evidence",
                str(tampered_path),
                "--threshold",
                "70",
                "--expect",
                "BLOCK",
            ]
        )
        out.kv("edited stored decision", "PROMOTE / 100 / A")
        out.kv("CLI result", output.splitlines()[-1])
        tampered_result = check_bundle(tampered_path, 70, "BLOCK")

    return tampered_result["verdict"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", action="store_true", help="emit a Markdown transcript")
    args = parser.parse_args(argv)

    missing = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.exists()]
    if missing:
        print("Missing required real artifacts: " + ", ".join(missing), file=sys.stderr)
        return 2

    out = Out(markdown=args.markdown)
    out.title("ChaosArena - Technical Demonstration")
    out.line("One-command replay from committed evidence and a real live audit artifact.")
    out.line("Run: python scripts/technical_demo.py   (or --markdown for this transcript)")
    out.line("No mocked gate response and no live cluster mutation during the replay.")

    release_comparison(out)
    architecture(out)
    controlled_fault(out)
    evidence(out)
    results = scoring(out)
    tampered_verdict = audit(out)

    assert results["committed headline"]["verdict"] == "PROMOTE"
    assert results["real live audit artifact"]["verdict"] == "BLOCK"
    assert results["missed fault audit artifact"]["verdict"] == "BLOCK"
    assert tampered_verdict == "BLOCK"

    out.section(7, "Result")
    out.bullet("Architecture and gate rationale shown from code configuration and real bad-release evidence.")
    out.bullet("Controlled payment-service fault shown from the generated Chaos Mesh manifest and attacker log.")
    out.bullet("Detection, recovery and cleanup read from the committed battle evidence.")
    out.bullet("Scoring recomputed live by the real controller code for PROMOTE and BLOCK cases.")
    out.bullet("Stored verdict was not trusted; the gate recomputed BLOCK from the recorded battle facts.")
    out.line()
    out.line("TECHNICAL DEMO PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
