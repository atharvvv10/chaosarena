# Defender validation on normal Kind traffic

This check follows the [December recovery pilot](../ml/experimental_validation/followup-2026-12-03/RESULTS.md),
where false alarms prevented a paired comparison. It measures how often
the detector alerts on healthy traffic after the load generator restarts.

## Protocol

- Keep the existing `kind-chaosarena` deployments and their replica counts
  in place. Confirm there are zero active fault objects before each sample.
- Collect four 30-second metric windows per training session, 35 seconds
  apart. Use the existing load-generator pod for the first session and a
  fresh pod for the second. Fit a separate candidate on those eight windows.
- Freeze the model files and record their SHA-256 hashes before holdout.
  Start a fresh load-generator pod for each holdout session, wait 45 seconds
  after its rollout, and collect three windows 35 seconds apart.
- Compare the published detector, the single-session pilot detector, and
  the multi-session candidate against the same holdout windows.
- Use zero alerts across all six holdout windows as the criterion for passing
  this small pilot. Passing establishes behavior on these sampled windows.
  Recovery and fault-detection sensitivity require separate experiments.

Run the same procedure from the repository root with Docker, Kind, and the
project's Python dependencies available.

```sh
python -m scripts.normal_session_validation --out ml/experimental_validation/normal-sessions-next --single-session-model ml/experimental_validation/followup-2026-12-03/calibration/model.joblib
```

## Results on December 3, 2026

The candidate passed the pilot with zero alerts across six held-out
fault-free windows from two load-generator pods. Both reference detectors
alerted on all six windows.

| Detector | Threshold | Holdout score range | Alerts |
| --- | ---: | ---: | ---: |
| Published | 0.7397 | 0.7906–0.8531 | 6 of 6 |
| Single-session follow-up | 0.8024 | 1.1802–1.1829 | 6 of 6 |
| Two-session candidate | 0.7110 | 0.4501–0.5966 | 0 of 6 |

The candidate used eight training windows from two pods. Product-service
traffic ranged from 13.88 to 15.48 requests per second during training and
13.12 to 15.32 during holdout. Both holdout sessions used the same deployment
configuration. The training sets also differ in age and the traffic they
covered, so this comparison does not isolate the effect of session count.
These windows cover one local cluster at its existing workload settings.
Fault sensitivity and recovery behavior remain separate measurements.

The candidate is saved separately from the project default. The
[summary](../ml/experimental_validation/normal-sessions-2026-12-03/summary.json)
records each score and the associated holdout session. Recompute it from the
raw samples and frozen model files with this offline command.

```sh
python -m scripts.normal_session_validation --check --out ml/experimental_validation/normal-sessions-2026-12-03 --single-session-model ml/experimental_validation/followup-2026-12-03/calibration/model.joblib
```
