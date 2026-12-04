# ChaosArena

[![ChaosArena Resilience Gate](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml/badge.svg)](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml)

**A resilience-gated CI/CD lab that treats a release like a fight.** A local attacker injects one of seven allowlisted Chaos Mesh faults into a `shop-test` namespace; an Isolation Forest defender detects, diagnoses and requests a repair; and a controller scores the whole exchange into a `PROMOTE`/`BLOCK` decision. It all runs on one laptop with Kind, Prometheus, Grafana and a React dashboard — no cloud account, paid CI minute or hosted database. The default path needs **no API key**; v1.2 can optionally use free Groq/Gemini keys for advisory reasoning and report prose. The repo ships the tests, saved battle evidence, free GitHub Actions workflow and a recorded demo, so you can see and verify the full loop rather than trust a diagram.

[Download the standalone dashboard and walkthrough](https://github.com/atharvvv10/chaosarena/releases/tag/v1.3)

![ChaosArena portfolio dashboard showing the overview and release metrics](docs/screenshots/portfolio-dashboard.webp)

## Quick start

```sh
python scripts/technical_demo.py
```

Run this from the repository root with Python 3.11. The replay needs only Python and the committed evidence. It recomputes three verdicts with the current gate.

| Recorded case | Score | Current verdict |
| --- | --- | --- |
| Bad payment release | 65 | **BLOCK** |
| Payment release after rollback | 100 | **PROMOTE** |
| Fault missed by the detector | 70 | **BLOCK** |

Each new decision requires a passing score, fault detection, confirmed recovery, verified cleanup, and error-free fault injection. You can add a recovery time limit in the dashboard, controller CLI, or CI replay. [Full replay transcript](docs/DEMO_TRANSCRIPT.md)

### Explore the project

- [Build a one-file portfolio demo](dashboard/README.md#one-file-portfolio-demo)
- [Open the dashboard with recorded evidence](docs/DEMO_RUNBOOK.md#1-deterministic-demo-from-committed-evidence)
- [Reproduce a live experiment in the isolated Kind lab](docs/DEMO_RUNBOOK.md)
- [View the archived v1.2 AI walkthrough](docs/screenshots/v12_ai_battle_demo.mp4) or [browse the recorded results](docs/RESULTS.md)

The v1.2 walkthrough used a mock API. The separate [live validation record](docs/V12_LIVE_VALIDATION.md) describes the Kind run and its limitations.

## What v1.2 adds

v1.2 is an **additive AIML upgrade** on top of the frozen v1.1 evidence:

- **DQN attacker** with replay buffer and target network, alongside the original tabular Q-learning baseline.
- **LSTM-autoencoder defender** alongside the shipped Isolation Forest.
- **Role-scoped LLM reasoning**: Groq proposes an allowlisted attack idea and writes the incident report; Gemini explains defender findings. Local RL/detector code and the classical release gate still own the real control loop.
- **Dashboard AI Reasoning panel** showing recorded source, latency, rationale and recommendation — never API keys.
- **Latest v1.2 media**: `v12_ai_battle_*` GIF/MP4 and screenshots show the opt-in checkbox and fresh notes; the v1.1 assets remain untouched.
- **Offline by default**: no key is needed for tests, CI or a normal battle. Free-tier keys from a gitignored `.env` are used only by `python -m scripts.llm_live_check`, the optional live-lab runner, and an opt-in dashboard **AI battle** (server-side only; keys never reach the browser).

<details>
<summary>Archived v1.2 dashboard and walkthroughs</summary>

![ChaosArena v1.2 AI battle walkthrough](docs/screenshots/v12_ai_battle_demo.gif)

[AI checkbox](docs/screenshots/v12_ai_battle_checkbox.png) · [AI form](docs/screenshots/v12_ai_battle_form.png) · [AI reasoning](docs/screenshots/v12_ai_battle_reasoning.png) · [Full dashboard](docs/screenshots/v12_ai_battle_dashboard.png) · [Earlier dashboard](docs/screenshots/v12_dashboard.png) · [Earlier AI panel](docs/screenshots/v12_ai_reasoning.png) · [Earlier v1.2 GIF](docs/screenshots/v12_demo.gif) · [Earlier v1.2 video](docs/screenshots/v12_demo.mp4) · [Original GIF](docs/screenshots/demo.gif) · [Original video](docs/screenshots/demo.mp4)

</details>

Full details: [ARCHITECTURE_AIML.md](docs/ARCHITECTURE_AIML.md) and [V12_LIVE_VALIDATION.md](docs/V12_LIVE_VALIDATION.md).

## Results at a glance

| What | Measured result |
| --- | --- |
| Automated checks | Phase tests, gate regressions, evidence replay, React build, and optional PyTorch tests. Run `python scripts/verify_all.py`. |
| Chaos attacks | **7** allowlisted faults, `shop-test` only, cleanup verified in recorded runs; 0 residual chaos objects |
| Headline gated battle | **100/100, grade A, PROMOTE** at threshold 70; `network-latency` detected in **13.3 s**, recovered in **76.2 s**, cleanup ok, 0 objects left |
| Defender | Detected in **13.3 s**, recovered in **76.2 s**; diagnosed `latency_spike` on `order-service` (symptomatic, not necessarily the origin); 40-sample baseline (threshold 0.7397) |
| Gate vs bad release | A deliberately bad payment config (`PAYMENT_FAILURE_RATE=1.0`) scored **65/D, BLOCK**; rollback to `0.01` scored **100/A, PROMOTE** on the same battle |
| RL attacker | Learned policy does **more damage than random**: **1.77×** (resilience **70.0** vs **83.1**) in the seeded simulator |
| Detector comparison | Plain Isolation Forest **0% recall**; full Defender **76% recall at 0% false positives** — [details](#detector-comparison) |
| v1.1 validation | **10 paired live trials, 0/30 false alarms on held-out data**; primary sign test p = 0.109 (not conclusive) — [report](docs/EXPERIMENTAL_VALIDATION.md) |
| Paired CPU-stress follow-up | With the frozen candidate, observed recovery was **19.4 s** and **15.7 s** faster with the Defender across two pairs in one local lab. [Results](docs/PAIRED_RECOVERY_VALIDATION.md) |
| v1.2 AIML validation | DQN beat tabular in **30/30 seeded simulator episodes** (no p-value; simulator reward favours it); LSTM detected **30/30** seeded spikes but had **3/30** false alarms versus **0/30** for the shipped Defender — [architecture](docs/ARCHITECTURE_AIML.md) |
| v1.2 live lab battle | First `network-latency` attempt was a **false negative**; final `pod-kill@order-service` detected in **15.8 s**, score **100/A/PROMOTE**, cleanup ok — [evidence](docs/V12_LIVE_VALIDATION.md) |
| AI reasoning | Groq attack idea + incident report, Gemini defence analysis, visible in the dashboard **AI Reasoning** panel; no key values stored |
| CI | Free `ubuntu-latest` Actions, latest push green, no cluster, no secrets required |
| Cost | **$0** — local Kind, free React/Vite, free Actions tier, offline reporter by default |

## Learned vs random attacker

A Q-table is only useful if it finds worse attacks than chance. In the seeded
offline simulator (200 episodes, seed 7, per-fault effectiveness taken from
recorded Phase 3/4 battles):

| Policy | Avg damage (0–100) | Avg resilience score |
| --- | --- | --- |
| Uniform random | 16.9 | 83.1 |
| **Learned Q-learning** | **30.0** | **70.0** |

The learned attacker converges on `network-partition@payment-service` and does
**more damage than random** — 1.77× as much, measured as points taken off the
resilience score. This is a reproducible offline benchmark, **not** a live
cluster battle. Evidence: `ml/rl_benchmark.json`; regenerate with
`python -m rl.cli benchmark`.

## Detector comparison

Same labelled data for all three: the committed 40-sample normal baseline plus
160 seeded fault signatures (latency spike, error spike, traffic drop, and a
subtle multi-service latency rise). Offline and reproducible — evidence in
`ml/defender_benchmark.json`; regenerate with `python -m defender.cli benchmark`.

| Detector | Precision | Recall | False positives |
| --- | --- | --- | --- |
| Rule-based (3-sigma) | 99.4% | **100%** | 1 / 40 normal |
| Isolation Forest only | n/a | 0% | 0 / 40 normal |
| **Defender (forest + capped deviation)** | **100%** | 76.2% | **0 / 40 normal** |

Read this honestly: a simple 3-sigma rule catches every seeded spike but raises
a false alarm on normal traffic. A plain Isolation Forest catches **none** —
across 18 features it dilutes a single-service spike until it looks normal. The
shipped Defender adds a bounded standardized-deviation term that lifts recall
from 0% to 76% while keeping **zero false positives**; the remaining misses are
small error-rate spikes. Zero false positives is the right trade for a release
gate, where a false alarm blocks a good build.

## What is in the loop

1. **Attacker** — seven Chaos Mesh experiments behind a hard `shop-test` allowlist; `finally` cleanup always runs.
2. **Defender** — reads only Prometheus signals, uses Isolation Forest plus a capped deviation term, then detect → diagnose → request a repair → verify. It requests the action; it does not repair by itself. It never imports or reads the attacker.
3. **Controller** — drives both sides through their public CLIs, recomputes the resilience score from observed facts, and records the gate decision and audit trail.
4. **Dashboard + CI** — a local React UI with a section nav, always-visible key results, a real battle timeline, labelled offline benchmark panels, an **AI Reasoning** panel, searchable history and report actions, plus a free GitHub workflow that re-scores saved fixtures on every push. See [DASHBOARD.md](docs/DASHBOARD.md).

## Honest scope — read this before an interview

### Proven by committed evidence

- The headline battle scored **100/A/PROMOTE**; the bad-release pair scored **65/D/BLOCK**, then **100/A/PROMOTE** after the experiment script rolled the config back. [Full results](docs/RESULTS.md).
- CI re-scores **saved** fixtures on a free, cluster-free runner and is green. It does **not** run a live battle; the real battles were local and their evidence is committed.
- Offline seeded benchmarks show the attacker beats random and the Defender beats a plain Isolation Forest. They are benchmarks, not live battles.
- v1.1 adds **10 paired live trials** and **0/30 held-out false alarms**. The primary sign test is not conclusive. [Full study](docs/EXPERIMENTAL_VALIDATION.md).
- v1.2 AI APIs are **advisory and reporting only**. They never call `kubectl`, create Chaos Mesh objects or decide the gate; the allowlisted CLIs and classical defender own the real loop.
- The early Phase 4 **65/BLOCK** was a *measurement timing* issue, not a caught bad release. [Details](docs/RESULTS.md).

### Not proven / do not overclaim

- The shipped baseline attacker is **tabular Q-learning, not PPO**. v1.2 adds an experimental **DQN** ranker that is advisory/off-loop, not the live controller. The baseline is 40 samples and the detector benchmark is in-sample and synthetic. [Build notes](docs/BUILD_NOTES.md).
- Diagnosis is symptomatic: the headline fault hit `payment-service`, but `order-service` was restarted.
- The Defender did **not** improve recovery in the headline network-latency control: **76.2 s** with a requested restart versus **50.8 s** without one. [Control run](docs/RESULTS.md#no-defender-control-run).
- The v1.2 `pod-kill` fault self-heals, so the recorded **53.1 s** recovery does not prove the Defender caused it. The first v1.2 `network-latency` attempt was also a false negative. [Live record](docs/V12_LIVE_VALIDATION.md).
- After Docker/Kind restarted, the frozen v1.1 detector scored calm traffic as anomalous (`1.1144 > 0.7397`). v1.2 used an isolated baseline; detector drift after an environment restart is **not proven solved**. [Live record](docs/V12_LIVE_VALIDATION.md).
- The experimental LSTM detected all seeded spikes but raised **3/30** false alarms versus **0/30** for the shipped Defender. It is advisory only, not a validated replacement for the gate detector. [Architecture](docs/ARCHITECTURE_AIML.md).
- In v1.1 all observe-only trials also recovered. The tight ~124 s cluster in the enabled group may reflect a **measurement floor**, and that run did not record which pod was stressed or whether the restart replaced it.
- The historical gate promoted a missed fault at the default score cutoff. The current gate blocks missed detections and shows the original and recomputed verdicts in **Evidence → Missed fault replay**.
- Recovery time includes observation lag. Use the optional recovery limit when the release requires a specific maximum.
- The 30 holdout windows came from one steady load session, so the **9.5%** false-positive upper bound is optimistic.

## Try it in the dashboard

```text
http://127.0.0.1:5173     dashboard
http://127.0.0.1:8080     gate API
```

1. Click **Refresh dashboard**. **Replay mode** lets you explore saved results. **Lab ready** also enables live experiments.
2. In **Run a battle**, use: attack `network-latency`, target `payment-service`, duration `30`, settle `45`, threshold `70`, version `release-candidate`. Tick **AI battle** if you want fresh Groq/Gemini advisory notes after this battle; leave it off for a normal battle.
3. Click **Run battle**. The API and controller CLI share one evaluation slot per checkout, so a second request gets a busy message while a run is in progress.
4. Read the **Release gate** card for score/grade/verdict and **Why**. A new row appears in **Decision history**.
5. Check **RL attacker** for the learned policy. In **Incident report**, use **Copy** or **Download**.
6. Open **Evidence** in the top navigation to see the paired recovery results, recorded gate decisions, and offline benchmarks. In **History**, search or filter PROMOTE/BLOCK rows.
7. Open **AI Reasoning** to see Groq's attack idea, Gemini's defence reading, the local DQN top idea and the report backend. With **AI battle** ticked, fresh notes appear right after the battle; otherwise the committed v1.2 evidence from `ml/deep/live/` is shown. No API keys are displayed.

If the API is offline, start it with `python -m uvicorn controller.api:app --host 127.0.0.1 --port 8080` from the project venv. If the API is online but the lab is not ready, start Kind, deploy the lab and open the Prometheus port-forward described below; the dashboard can still read committed evidence. If the dashboard is closed, run `cd dashboard && npm run dev`.

For a technical evaluator, [DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md) gives the exact
committed-state and live-battle commands, and [DEMO_AUDIT.md](docs/DEMO_AUDIT.md)
records what was actually verified in the isolated Kind environment, including
environmental limitations. A live battle requires the Prometheus port-forward
(`kubectl -n monitoring port-forward svc/prometheus 9090:9090`); the dashboard
alone only reads committed evidence unless a live battle is run.

## Set up the live lab

Follow the [Kind runbook](docs/DEMO_RUNBOOK.md#2-optional-live-battle-on-kind--chaos-mesh)
or [Windows local setup](docs/local-setup.md). Keep the Prometheus port-forward
running during a live battle. Plain-Python and Docker Compose alternatives for
the example services are in [BUILD_NOTES.md](docs/BUILD_NOTES.md).

## Architecture

```mermaid
flowchart LR
    subgraph Laptop["One laptop - Kind cluster"]
        subgraph Test["namespace: shop-test (attacked)"]
            U[user-service] --> P[product-service]
            O[order-service] --> C[cart-service]
            O --> PAY[payment-service]
            C <--> R[(Redis)]
            O --> PG[(PostgreSQL)]
            LG[loadgen] --> U
            LG --> O
        end
        subgraph Prod["namespace: shop-prod"]
            U2[user-service] --> O2[order-service]
        end
        subgraph Mon["namespace: monitoring"]
            PR[Prometheus] --> G[Grafana]
            PT[Promtail] --> L[Loki]
            L --> G
            PR -.scrapes.-> Test
            PT -.tails logs.-> Test
        end
    end
    Attacker[Q-learning attacker] -.Chaos Mesh.-> Test
    Defender[Isolation Forest defender] -.k8s API.-> Test
    Controller[Arena Controller] --> Attacker
    Controller --> Defender
    CI[GitHub Actions / make pipeline] --> Controller
```

## Documentation

- [Final results](docs/RESULTS.md) · [Testing guide](docs/TESTING.md) · [Build notes](docs/BUILD_NOTES.md) · [Portfolio polish](docs/PORTFOLIO_POLISH.md)
- [Phase 1 ShopApp](docs/phase1.md) · [Phase 2 attacks](docs/phase2.md) · [Phase 3 defender](docs/phase3.md) · [Phase 4 controller](docs/phase4.md) · [Phase 5 reporter](docs/phase5.md)
- [Phase 6 CI](docs/phase6.md) · [Phase 7 dashboard](docs/phase7.md) · [Phase 8 RL attacker](docs/phase8.md) · [Phase 9 polish](docs/phase9.md)
- [Dashboard README](dashboard/README.md) · [Dashboard UI and evidence panels](docs/DASHBOARD.md)

Everything here is free and local. No paid service, no cloud account, no secret and no marketplace action is required.
