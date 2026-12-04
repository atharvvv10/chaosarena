# Paired recovery check with the frozen detector

This pilot follows the [normal-traffic validation](NORMAL_SESSION_VALIDATION.md).
It compares the Defender's active response with observe-only polling in the
existing `kind-chaosarena` load session.

## Protocol

- Use the same frozen multi-session model and calibration data throughout.
  Compare them with the recorded validation hash before starting. Keep this
  candidate separate from the project default.
- Run two pairs of the same 60-second CPU stress scenario against
  `order-service` in `shop-test`. Run enabled first in pair 1 and observe-only
  first in pair 2. Poll every three seconds, require a normal starting
  measurement, and allow a 30-second observation window after cleanup.
- Record detection, anomaly observations, the Defender's action and its
  destination, the stressed pod's identity before and after the run, replica
  counts, confirmed recovery and fault removal. Restore replica counts and
  wait at least 35 seconds between runs.
- Compare recovery times only for pairs where both runs confirmed recovery,
  removed the fault cleanly and reported no injection error. A positive
  observe-only minus enabled difference favors the Defender.

Recovery time includes the fault's runtime and the observation delay. The
first normal poll during the fault is reported separately because the
Defender's synchronous action can change the timing of its polls.

## Results on December 3, 2026

The Defender-enabled run reached confirmed recovery sooner in both pairs.
All four runs detected the anomaly, recovered, received `PROMOTE`, and
finished with clean teardown and zero remaining fault objects.

| Pair | Run order | Defender enabled | Observe-only | Time saved |
| --- | --- | ---: | ---: | ---: |
| 1 | Enabled, observe-only | 67.2 s | 86.6 s | 19.4 s |
| 2 | Observe-only, enabled | 71.1 s | 86.8 s | 15.7 s |

Both enabled runs requested a restart of `order-service`. Kubernetes
replaced the exact stressed pod in both runs. In observe-only mode the
stressed pod kept its original UID in both runs. This is consistent with
restart helping this scenario. Replica counts matched the starting
configuration between runs, and all deployments were ready at the end.

These are two pairs from one cluster and one scenario. The measured
15.7–19.4 second improvement describes those runs. The study cannot
estimate the benefit across other faults, workload levels, or clusters.

## Evidence

- [All four trial records](../ml/experimental_validation/paired-candidate-2026-12-03/trials.jsonl)
- [Recomputed summary](../ml/experimental_validation/paired-candidate-2026-12-03/summary.json)
- [Frozen detector validation](NORMAL_SESSION_VALIDATION.md)

To try the frozen candidate in a live evaluation, select **Multi-session
candidate** under **Detector** in the dashboard, or pass
`--detector multi-session` to `python -m controller.cli evaluate`.
