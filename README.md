# ChaosArena

[![Resilience gate checks](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/atharvvv10/chaosarena/actions/workflows/ci.yml)
[![Latest GitHub release](https://img.shields.io/github/v/release/atharvvv10/chaosarena)](https://github.com/atharvvv10/chaosarena/releases/latest)

**A local Kubernetes lab that turns controlled failures into release decisions.**

ChaosArena runs fault experiments against a sample shop, watches how the services recover, and produces a reproducible **PROMOTE** or **BLOCK** verdict. The dashboard shows the evidence behind each decision, from the first anomaly to verified cleanup.

**[Download the offline dashboard](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena.html)** · **[Watch the dashboard walkthrough](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)** · [Browse the release](https://github.com/atharvvv10/chaosarena/releases/latest)

[![ChaosArena dashboard showing the release score, detection and recovery times, and cleanup status](docs/screenshots/portfolio-dashboard.webp)](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)

<details>
<summary>Play the animated dashboard preview</summary>

![The walkthrough moves from the dashboard overview to the paired recovery results, then opens a saved decision in History](docs/screenshots/portfolio-walkthrough.webp)

The full video shows the same views at normal speed. [Download the MP4](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena-walkthrough.mp4)

</details>

## Latest validation

On December 3, 2026, the multi-session detector was evaluated in two matched CPU-stress pairs in the local Kind lab. The Defender-enabled run reached confirmed recovery sooner in both pairs. All four runs detected the fault, recovered, and verified cleanup.

| Matched trial | Defender enabled | Observe-only | Time saved |
| --- | ---: | ---: | ---: |
| Pair 1 | 67.2 s | 86.6 s | **19.4 s** |
| Pair 2 | 71.1 s | 86.8 s | **15.7 s** |

In a separate healthy-traffic check, the candidate raised **0 alerts across 6 held-out windows** from two load-generator sessions. These results cover one cluster and one workload setting. [Recovery study and raw trials](docs/PAIRED_RECOVERY_VALIDATION.md) · [Healthy-traffic validation](docs/NORMAL_SESSION_VALIDATION.md)

## Try it

### Open the dashboard offline

1. Download **[chaosarena.html](https://github.com/atharvvv10/chaosarena/releases/latest/download/chaosarena.html)** and open it in your browser. The overview shows the second Defender-enabled trial from December 3, with **5.4 s** detection and **71.1 s** recovery.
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

## Optional AI reasoning

The current dashboard shows advisory notes and report metadata alongside the release decision. Gemini explains the Defender's findings, and Groq can draft incident reports. The local detector and release gate own the decision.

![Current ChaosArena AI Reasoning dashboard with recorded advisory notes, Defender findings, and report metadata](docs/screenshots/portfolio-ai-reasoning.webp)

The AI panel dates the saved provider response and shows the gate's measured outcome beside it. In the November 24 run, Gemini misread the anomaly threshold. The final anomaly score of **0.766** was within the **0.8328** recovery threshold. [Watch the AI Reasoning walkthrough](docs/screenshots/portfolio-ai-reasoning.mp4) · [Saved run and provider notes](docs/V12_LIVE_VALIDATION.md)

## Develop or reproduce

| I want to… | Start here |
| --- | --- |
| Build the React dashboard or compile the offline HTML | [Dashboard development guide](dashboard/README.md) |
| Run an experiment on a local Kind cluster | [Local lab runbook](docs/DEMO_RUNBOOK.md) · [Windows setup](docs/local-setup.md) |
| Verify tests, builds, and recorded evidence | [Testing guide](docs/TESTING.md) |
| Inspect the experimental record and design decisions | [Earlier experiments and benchmarks](docs/RESULTS.md) · [Demo audit](docs/DEMO_AUDIT.md) · [Build notes](docs/BUILD_NOTES.md) |

**Stack** · Python, React, Vite, Kubernetes/Kind, Chaos Mesh, Prometheus, Grafana, scikit-learn, GitHub Actions.
