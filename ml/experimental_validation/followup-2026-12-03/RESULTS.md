# Defender follow-up results, December 3, 2026

**The pilot produced no comparable recovery pairs.** Seven of the eight
planned runs stopped before fault injection because the detector could not
confirm a normal starting state. One fault ran and was cleaned up. Its final
score remained anomalous, so it yielded no verified recovery time.

| Load session | Planned runs | Stopped before injection | Faults applied | Valid fault-free windows flagged |
| --- | ---: | ---: | ---: | ---: |
| A, existing load-generator pod | 4 | 3 | 1 | 2 of 3 |
| B, new load-generator pod | 4 | 4 | 0 | 3 of 3 |

Both sessions used the same isolated model and its 0.8024 threshold. The
model was fit on [20 normal calibration samples](calibration/baseline.csv)
collected after the Kind restart. The earlier detector and study artifacts
were preserved. See the [pilot protocol](PROTOCOL.md) for the run order and
criteria for a comparable pair.

## What the completed run showed

In session A, the stressor selected an `order-service` pod. The Defender
reported an anomaly at its first poll, attributed it to a drop in
`product-service` traffic, and scaled that service from two replicas to
three. The stressed pod kept its original UID. Cleanup succeeded with zero
fault objects remaining. The final anomaly score was 0.9088 and the gate
issued `BLOCK`. The fault-free observations also triggered this traffic
signal, so the first-poll alert does not establish that the injected fault
was detected.

## Why the comparison could not run

All five false alarms hit the maximum standardized-deviation penalty. In
the calibration data, `product-service` averaged 2.040 requests per second
with a standard deviation of about 0.00005. Rates of 1.96 and 2.00 requests
per second reached the penalty cap in session A. Session B's fault-free
samples ranged from about 15.0 to 15.8 requests per second and reached the
same cap. These six windows describe these sessions and are too few to
estimate the general false-alarm rate.

Session B began after a load-generator restart. It also inherited the third
`product-service` replica from the completed session A run, so the change
in traffic cannot be attributed to the restart alone. A repeat should restore
the starting replica counts between conditions. Fit the detector on normal
traffic from several sessions and validate it on separate sessions before
using it to time recovery.

## Evidence

- Session A [trial records](session-a/trials.jsonl), [holdout windows](session-a/holdout.jsonl), [summary](session-a/summary.json), and [fault log](session-a/attacker_logs/session-a-defender-enabled-01.json)
- Session B [trial records](session-b/trials.jsonl), [holdout windows](session-b/holdout.jsonl), and [summary](session-b/summary.json)
