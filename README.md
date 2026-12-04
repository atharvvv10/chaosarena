# ChaosArena

[![Resilience gate checks](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml)
[![Latest GitHub release](https://img.shields.io/github/v/release/atharvvv10/chaosarena)](https://github.com/atharvvv10/chaosarena/releases/latest)

**A local Kubernetes lab that turns controlled failures into release decisions.**

ChaosArena runs fault experiments against a sample shop, watches how the services recover, and produces a reproducible **PROMOTE** or **BLOCK** verdict. The dashboard shows the evidence behind each decision, from the first anomaly to verified cleanup.

**[Download the offline dashboard](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena.html)** · **[Watch the 32-second walkthrough](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)** · [Browse the release](https://github.com/atharvvv10/chaosarena/releases/latest)

[![ChaosArena dashboard showing the release score, detection and recovery times, and cleanup status](docs/screenshots/portfolio-dashboard.webp)](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)

<details>
<summary>Play the animated dashboard preview</summary>

![The walkthrough moves from the dashboard overview to the paired recovery results, then opens a saved decision in History](docs/screenshots/portfolio-walkthrough.webp)

The full video shows the same views at normal speed. [Download the MP4](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)

</details>

## Try it

### Open the dashboard offline

1. Download **[chaosarena.html](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena.html)** and open it in your browser. All you need is the downloaded file.
2. Open **Evidence** to compare the bad release with its rollback or inspect the paired recovery trials.
3. Open **History**, choose a release, and read its gate reasoning and saved evidence.

The standalone dashboard is a read-only replay that runs entirely in your browser.

### Recompute the verdicts

From the repository root, run this with Python 3.11. It reads the committed evidence and reruns the current gate.

```sh
python scripts/technical_demo.py
```

| Recorded case | Score | Verdict |
| --- | ---: | --- |
| Bad payment release | 65/100 | **BLOCK** |
| Payment release after rollback | 100/100 | **PROMOTE** |
| Fault missed by the detector | 70/100 | **BLOCK** |

The rollback was performed by the recorded experiment. The gate independently recomputes each verdict from the saved evidence. [Replay transcript](docs/DEMO_TRANSCRIPT.md)

## How it works

```mermaid
flowchart LR
    Lab["Kind test namespace"] -->|"Prometheus metrics"| Defender["Defender"]
    Defender -->|"Detection and recovery evidence"| Gate["Release gate"]
    Lab -->|"Fault and cleanup evidence"| Gate
    Saved["Committed evidence"] --> Gate
    Gate --> Dashboard["Dashboard and decision history"]
    Gate --> CI["GitHub Actions checks"]
```

- **Fault experiments** use Chaos Mesh and are scoped to allowlisted services in the local `shop-test` namespace. The controller coordinates the run and records the outcome.
- **Defender** observes Prometheus metrics. The default detector combines Isolation Forest with bounded deviation from baseline. In an active run it diagnoses service symptoms and can request a repair through the controller.
- **Release gate** requires a passing score, fault detection, confirmed recovery, clean removal of the fault, and error-free fault injection. An optional time limit adds a recovery deadline.
- **Dashboard and CI** use the same decision rules. The dashboard lets you inspect the timeline and download evidence. GitHub Actions runs the tests, UI build, and evidence checks without a cluster. [Dashboard guide](docs/DASHBOARD.md) · [CI workflow](.github/workflows/ci.yml)

## What the experiments found

| Experiment | Result | Evidence |
| --- | --- | --- |
| Controlled latency fault | Detected in **13.3 s**, recovered in **76.2 s**, and cleared with **0** fault objects remaining. In the separate observe-only control, recovery was **50.8 s**. | [Battle and control](docs/RESULTS.md#no-defender-control-run) |
| Paired CPU-stress pilot | Confirmed recovery came **19.4 s** and **15.7 s** sooner with the Defender enabled across two matched pairs in one local cluster. | [Paired trials and raw records](docs/PAIRED_RECOVERY_VALIDATION.md) |
| Healthy-traffic holdout | The multi-session candidate raised **0 alerts in 6** fault-free windows across two load-generator sessions. | [Detector validation](docs/NORMAL_SESSION_VALIDATION.md) |
| Earlier live recovery study | **10** paired local trials and **0 alerts in 30** held-out normal windows. The primary paired test was inconclusive, with **p = 0.109**. | [Study and limitations](docs/EXPERIMENTAL_VALIDATION.md) |
| Seeded detector benchmark | The default combined detector detected **76.2%** of 160 synthetic fault signatures and raised **0 false alarms** across 40 normal samples. | [Benchmark artifact](ml/defender_benchmark.json) |
| Seeded fault-policy simulator | Tabular Q-learning reduced the mean resilience score to **70.0** versus **83.1** for a random policy across 200 episodes. | [Simulator benchmark](ml/rl_benchmark.json) |

The paired pilot covers one fault scenario at one workload setting. The holdout windows within each session can be correlated. Earlier live evaluations also recorded a false negative on a latency fault and detector drift after a Kind restart. [Live validation and limits](docs/V12_LIVE_VALIDATION.md)

## Optional AI reasoning

Groq can suggest an experiment for review and generate incident-report prose. Gemini can explain the Defender's findings. The dashboard shows the source, rationale, and latency of the saved notes. The local detector and release gate independently handle detection and promotion decisions. [AI architecture](docs/ARCHITECTURE_AIML.md) · [Live validation record](docs/V12_LIVE_VALIDATION.md)

<details>
<summary>Watch the archived AI Reasoning walkthrough</summary>

This earlier dashboard recording uses a mock API to show the opt-in notes flow.

![ChaosArena v1.2 AI battle walkthrough showing the AI Reasoning panel](docs/screenshots/v12_ai_battle_demo.gif)

[Download the archived MP4](docs/screenshots/v12_ai_battle_demo.mp4)

| Archive | Media |
| --- | --- |
| v1.2 AI battle | [Checkbox](docs/screenshots/v12_ai_battle_checkbox.png) · [Form](docs/screenshots/v12_ai_battle_form.png) · [Reasoning](docs/screenshots/v12_ai_battle_reasoning.png) · [Dashboard](docs/screenshots/v12_ai_battle_dashboard.png) |
| Earlier v1.2 dashboard | [GIF](docs/screenshots/v12_demo.gif) · [MP4](docs/screenshots/v12_demo.mp4) · [Dashboard](docs/screenshots/v12_dashboard.png) · [AI panel](docs/screenshots/v12_ai_reasoning.png) |
| Original dashboard | [GIF](docs/screenshots/demo.gif) · [MP4](docs/screenshots/demo.mp4) |

</details>

## Develop or reproduce

| I want to… | Start here |
| --- | --- |
| Build the React dashboard or compile the offline HTML | [Dashboard development guide](dashboard/README.md) |
| Run an experiment on a local Kind cluster | [Local lab runbook](docs/DEMO_RUNBOOK.md) · [Windows setup](docs/local-setup.md) |
| Verify tests, builds, and recorded evidence | [Testing guide](docs/TESTING.md) |
| Inspect the full results, audit trail, and design decisions | [Results](docs/RESULTS.md) · [Demo audit](docs/DEMO_AUDIT.md) · [Build notes](docs/BUILD_NOTES.md) |

**Stack** · Python, React, Vite, Kubernetes/Kind, Chaos Mesh, Prometheus, Grafana, scikit-learn, GitHub Actions.
