# Defender recovery follow-up

This pilot compares the Defender's active response with observe-only polling
in the local `kind-chaosarena` lab. Both conditions use the same detector,
the same load generator configuration and the same polling rules.

- Collect 20 normal calibration samples at 10-second intervals after the
  Docker and Kind restart. Save the fitted model separately from the published
  detector and freeze it for both sessions.
- Run two pairs per session with a 60-second CPU stress scenario on
  `order-service`. Poll every 3 seconds, allow up to 45 seconds for normal
  starting conditions and use a 30-second post-fault observation window.
  Alternate condition order within each session and start session B with the
  opposite condition from session A.
- Restart the synthetic load generator between sessions, record its pod UID
  and wait at least 45 seconds after the rollout before collecting measurements.
  Collect three fault-free observations per session, 35 seconds apart.
- Record detection, the first normal poll after detection, confirmed recovery,
  remediation and cleanup. Preserve failures and missed detections. Count a
  pair for the recovery comparison only when both runs have a confirmed recovery,
  successful cleanup and no fault-injection error. Report the paired differences
  and both sessions separately.

This is a small follow-up in one cluster with a recalibrated detector and a
shorter scenario than the original study. Treat the measurements as evidence
about these sessions. AI notes are outside the paired comparison.
