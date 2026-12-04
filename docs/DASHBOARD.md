# Dashboard UI and evidence panels

The React dashboard is intentionally dependency-free: React, React DOM and Vite are the
only frontend packages. Everything shown here is rendered locally; there are no hosted
charts, no API keys and no external UI kits.

## Interface upgrade

- **Top navigation** follows the section in view. The header shows **Lab ready**,
  **Replay mode** when the API can serve saved evidence, or **API offline**.
- **Key-results strip** below the overview shows verdict, score, detection,
  recovery and cleanup.
- **Release gate card** — score, verdict and a pass/fail breakdown for each gate
  requirement. Saved decisions from the older policy are labelled historical.
- **Battle form** — allowlisted `shop-test` targets, an optional recovery time
  limit, and a detector selector. **Multi-session candidate** uses the frozen
  model from the [paired recovery check](PAIRED_RECOVERY_VALIDATION.md) and
  requires a normal reading before the fault. The gate records which detector
  evaluated the run. The **AI battle**
  checkbox is opt-in; when ticked, the server adds fresh advisory notes after the
  real battle.
- **Battle timeline** — turns the committed `ml/last_battle.json` record into an ordered
  inject → symptom → repair request → recover → cleanup story with the measured timings.
  The headline starts from a normal baseline, so its detection time is a real
  `13.3 s`; a `0.0 s` value is labelled as "anomaly present on first poll" and is only
  used when the fault was already live (the bad-release run).
- **Paired recovery results** leads the Evidence section with both comparisons
  from the [multi-session candidate study](PAIRED_RECOVERY_VALIDATION.md).
  The raw trial records are downloadable with the gate API running, including
  when Docker is off. **Recovery control** below it retains the earlier study
  and its inconclusive primary test.
- **Missed fault replay** shows the historical verdict and the current gate's checks
  against the same recorded evidence.
- **Bad release vs rollback** — shows the live gate blocking a deliberately bad payment
  config at 65/D, then promoting the rollback at 100/A. The panel says the rollback
  was script-driven and the gate, not the Defender, caught the release.
- **Recovery limit** records the configured maximum on the gate card when set.
- **History tools** — search by version, attack, target or verdict, plus one-click
  PROMOTE/BLOCK filters. Each row shows its recorded timestamp and detector when
  available. Open the release name for its gate reasoning and saved evidence.
- **Report actions** — copy or download the Markdown report generated from the
  same evidence as the gate card and timeline. The browser can still show and
  download it if the server cannot write the separate Markdown file.
- **AI Reasoning** — shows the Groq attack idea, Gemini defence reading, local DQN ranking
  and report backend. It reads `GET /ai/reasoning` and never displays key values. With
  **AI battle** ticked, the gate API writes fresh notes to `ml/deep/live/runtime/` and
  the panel switches to them immediately after the battle. With it unticked, the
  committed v1.2 validation evidence stays on screen. The panel also refreshes every
  15 s while the page is open, so starting the gate API later updates it without reload.
- **Result toast** — confirms each battle's verdict and score without needing to scroll.
- **Archived v1.2 media** — `v12_ai_battle_checkbox.png`, `v12_ai_battle_form.png`,
  `v12_ai_battle_reasoning.png`,
  `v12_ai_battle_dashboard.png`, `v12_ai_battle_demo.gif` and
  `v12_ai_battle_demo.mp4` show the checkbox → fresh-notes flow. They were
  captured with a mocked gate API, so no lab, live battle or keys were involved.

## New evidence API

`GET /evidence` returns recorded results and a recomputed audit case.

| Field | Source | Label in the UI |
| --- | --- | --- |
| `last_battle` | `ml/last_battle.json` | Real battle timeline |
| `rl_benchmark` | `ml/rl_benchmark.json` | Learned vs random (offline seeded simulator) |
| `defender_benchmark` | `ml/defender_benchmark.json` | Detector comparison (offline seeded samples) |
| `no_defender_baseline` | `ml/no_defender_baseline.json` | Single observe-only run retained in the API |
| `bad_release_experiment` | `ml/bad_release_experiment.json` | Bad release vs rollback (real live-gate runs) |
| `validation_summary` | `ml/experimental_validation/summary.json` | Recovery control (paired study) |
| `paired_recovery` | `ml/experimental_validation/paired-candidate-2026-12-03/trials.jsonl` | Paired recovery results with a raw-record download |
| `missed_fault_replay` | `docs/audit/live_battle_recalibrated_2026-11-20.json` | Missed fault replay (historical verdict plus current evaluation) |

Missing or malformed files produce `null` for that field instead of breaking the page.
The UI labels the learned-vs-random and detector panels as **offline** and **not a live
battle**; the timeline, recovery control and bad-release panels are real local runs.

The controller CLI and dashboard share one evaluation slot per checkout. A
concurrent API request receives HTTP 409 with a message. When a run completes,
its evidence is published as one JSON snapshot. The dashboard uses its run ID
to identify the matching history row and fresh AI notes.

`GET /gate/history/{detail_id}` retrieves the matching run evidence. The
controller keeps complete records for new local runs under
`ml/run_history/`. Older decision-only rows still show their saved verdict
and reasons.

## AI reasoning API

`GET /ai/reasoning` prefers notes from the newest **AI battle** in the gitignored
`ml/deep/live/runtime/` folder; when none exist, it falls back to the isolated
committed v1.2 evidence in `ml/deep/live/`. It returns allowlisted fields only:

| Field | Source | Label in the UI |
| --- | --- | --- |
| `attacker` | `advisories.json` | Groq's suggested fault + rationale |
| `defender_preflight` | `advisories.json` | Gemini's pre-battle note |
| `dqn` | `advisories.json` | Local DQN ranking |
| `defender_post` | `defender_analysis.json` | Gemini's reading of the real battle |
| `report` / `battle` | `summary.json` | Report backend and recorded verdict |

It returns `available: false` when those files are missing. No keys, endpoints,
headers or client configuration are exposed. The latest
`v12_ai_battle_demo.gif`, `v12_ai_battle_demo.mp4`, `v12_ai_battle_checkbox.png`,
`v12_ai_battle_form.png`, `v12_ai_battle_reasoning.png` and
`v12_ai_battle_dashboard.png` captures show the
opt-in checkbox and fresh notes. See [V12_LIVE_VALIDATION.md](V12_LIVE_VALIDATION.md).

## Status semantics

`GET /health` only says the gate API process is reachable. `GET /lab/status` separately
probes the attacker's `ready` CLI (Kubernetes namespace access) and the defender's
`ready` CLI (Prometheus `/-ready`). The header shows both: an online API can still have
a `LAB NOT READY` state. Committed evidence and the technical demo work without a lab;
a real battle does not.

## Report refresh

`POST /gate/evaluate` regenerates `ml/incident_report.md` from the battle it just
recorded and returns the new report in the same response. The dashboard uses that
response directly, so a new evaluation cannot leave an older report on screen.
`controller.cli evaluate` uses the same reporter helper, so CLI and dashboard runs
cannot disagree about which battle the report describes. `GET /report/latest` reads
the same `REPORT_FILE` constant used for generation. The report is offline and
deterministic by default. No LLM call is made unless **AI battle** is ticked; then
advisory notes are generated after the real battle and never change the gate.

## Why this is honest

The dashboard does not claim that the benchmarks were produced by live chaos runs. The
learned-vs-random numbers come from 200 seeded simulator episodes. The detector numbers
come from 40 recorded normal samples plus 160 seeded fault injections. The headline
`network-latency` battle is the real detected run recorded in `ml/last_battle.json`;
its repair was requested but not proven necessary, because a separate no-Defender run
of the same fault recovered without any action. The bad-release panel uses real gate
runs: `PAYMENT_FAILURE_RATE=1.0` was BLOCKed at 65/D, and the `0.01` rollback was
PROMOTEd at 100/A. This is one pair of local runs, not a statistical guarantee.

## Verify locally

```bash
.venv\Scripts\python.exe scripts\verify_all.py
npm run dev --prefix dashboard
```

Then open `http://127.0.0.1:5173` with the gate API on `http://127.0.0.1:8080`.
