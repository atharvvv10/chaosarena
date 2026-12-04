# ChaosArena - Technical Demonstration
One-command replay from committed evidence and a real live audit artifact.
Run: python scripts/technical_demo.py   (or --markdown for this transcript)
No mocked gate response and no live cluster mutation during the replay.

## 1. Bad release and rollback
- **bad payment release:** 65/D/BLOCK
- **payment rollback:** 100/A/PROMOTE
> The recorded experiment performed the rollback. The release gate recomputes both verdicts.

## 2. Architecture and why the release gate exists
```text
attacker (allowlisted Chaos Mesh)
    -> defender (Prometheus signals only)
        -> controller (score + hard safety gate)
            -> dashboard / CI decision history
```

- The attacker can only touch namespace shop-test and labelled test services.
- The defender never imports or reads the attacker; it only observes metrics.
- The controller recomputes the score from observed facts and requires cleanup safety, not just a passing number.
- Reason for the gate: a release can look healthy until a controlled fault exposes it.

## 3. Controlled fault targeting payment-service
- **attack:** network-latency
- **kind:** NetworkChaos
- **namespace:** shop-test
- **selector.app:** payment-service
- **action / direction:** delay / to
- **latency:** 300ms
- **duration:** 30s
- **cleanup label:** true

- **real manifest name:** chaosarena-network-latency-d9c2639d
- **started -> ended:** 2026-11-20T06:35:52+00:00 -> 2026-11-20T06:36:23+00:00
- **attacker cleanup_ok:** True

- **hard namespace allowlist:** shop-test
- No arbitrary target: every generated fault is checked before kubectl applies it.

## 4. Detection, recovery and cleanup evidence
- **fault:** network-latency on payment-service (release-candidate)
- **detected:** True after 13.3 s
- **detection basis:** seconds since attacker launch until first anomaly observation
- **diagnosis:** latency_spike / order-service / confidence 0.99
- **strongest signal:** order-service_p95_latency z=+403.7
- **remediation requested:** restart on order-service (requested)
- **recovered:** True after 76.2 s
- **final anomaly:** 0.5548 <= threshold 0.7397
- **cleanup:** ok=True, chaos objects left=0
> Recovery time is reported separately and can be enforced with a release limit.

## 5. How the release gate reaches PROMOTE or BLOCK
- Promotion requires a passing score, fault detection, confirmed recovery, clean fault removal and error-free fault injection.
- An optional recovery time limit requires a valid measurement within the configured budget.

- **committed headline:** 100/A/PROMOTE
- **deductions:** none
- **gate reasons:** score 100 meets threshold 70; fault was detected; recovery was confirmed; attack cleanup succeeded; no chaos objects left behind; fault injection reported no error
- **historical verdict:** PROMOTE

- **real live audit artifact:** 65/D/BLOCK
- **deductions:** service did not return to a normal score (-25), final anomaly score is still above threshold (-10)
- **gate reasons:** score 65 is below threshold 70; fault was detected; recovery was not confirmed; attack cleanup succeeded; no chaos objects left behind; fault injection reported no error
- **historical verdict:** BLOCK

- **missed fault audit artifact:** 70/C/BLOCK
- **deductions:** fault was never detected (-30)
- **gate reasons:** score 70 meets threshold 70; fault was not detected; recovery was confirmed; attack cleanup succeeded; no chaos objects left behind; fault injection reported no error
- **historical verdict:** PROMOTE

## 6. Recompute a verdict from recorded facts
Artifact: docs/audit/live_battle_2026-11-20.json

```sh
python -m ci.gate check --evidence docs/audit/live_battle_2026-11-20.json --expect BLOCK
```
- **CLI result:** GATE PASSED: BLOCK (score 65, threshold 70)

- **stored decision:** BLOCK / 65 / D

> Only a temporary copy was edited; the committed artifact is untouched.

- **edited stored decision:** PROMOTE / 100 / A
- **CLI result:** GATE PASSED: BLOCK (score 65, threshold 70)

## 7. Result
- Architecture and gate rationale shown from code configuration and real bad-release evidence.
- Controlled payment-service fault shown from the generated Chaos Mesh manifest and attacker log.
- Detection, recovery and cleanup read from the committed battle evidence.
- Scoring recomputed live by the real controller code for PROMOTE and BLOCK cases.
- Stored verdict was not trusted; the gate recomputed BLOCK from the recorded battle facts.

TECHNICAL DEMO PASSED
