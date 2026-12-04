# ChaosArena Dashboard

A React and Vite dashboard for running local experiments and reviewing release
decisions, recovery evidence, incident reports, and advisory AI notes.

## Run locally

Terminal 1 — start the gate API:

```powershell
# From the repository root
.\.venv\Scripts\python.exe -m uvicorn controller.api:app --host 127.0.0.1 --port 8080
```

Terminal 2 — start the UI:

```powershell
# From the repository root
cd dashboard
npm ci
npm run dev
```

Open http://127.0.0.1:5173

## One-file portfolio demo

Run `npm run build:demo` from the dashboard folder after installing the
dashboard and repository Python dependencies. Open
`dist-demo/chaosarena.html` directly in a browser or share that file.
It bundles the design and selected recorded evidence into one read-only
page. The overview and report open on the latest December 3 paired trial.
The AI Reasoning panel dates its saved provider notes and shows the measured
outcome alongside the original advisory. Viewing it requires no server,
Python, Docker, or internet access.

## What it shows

- API health
- Latest gate verdict, score, grade, reasons and metadata
- Decision history from `ml/gate_decisions.jsonl`
- Incident report from `ml/incident_report.md`
- A form to run a real battle through `POST /gate/evaluate`, with an opt-in
  **AI battle** checkbox for fresh advisory notes
- The learned RL attacker policy from `GET /rl/policy` (read-only Q table)
- Paired recovery comparisons with proportional bars and raw-trial downloads
- Responsive top navigation, an overview results strip, and run feedback
- A real battle timeline from `GET /evidence` with measured detection/recovery times
- Learned-vs-random and detector comparison panels, labelled offline — not live battles
- Search and PROMOTE/BLOCK filters in decision history, with each available
  timestamp and detector. Open a release to see its verdict and saved
  measurements.
- Copy/download actions for the incident report
- An **AI Reasoning** section from `GET /ai/reasoning`: Groq's attack idea, Gemini's
  defence reading, the local DQN ranking and the report backend. It prefers fresh
  notes from `ml/deep/live/runtime/` after an **AI battle**, and otherwise shows the
  isolated committed v1.2 live-run evidence. No API keys are shown.

Full UI/evidence notes: `docs/DASHBOARD.md` and `docs/V12_LIVE_VALIDATION.md` in
the repository root.

Set `VITE_API_URL` if the API runs somewhere other than `http://127.0.0.1:8080`.

## Design assets

Space Grotesk and DM Sans are served locally with their licenses in
[`src/assets/fonts`](src/assets/fonts). The hero artwork was created with the
built-in ImageGen tool and saved as [`src/assets/arena-hero.webp`](src/assets/arena-hero.webp).

**ImageGen prompt**

> Create a cinematic 3D environment render for the right side of an editorial software dashboard hero, panoramic 2.4:1 composition. An architectural cluster of four tall graphite compute towers and glass server blocks is staged on an obsidian measurement floor with subtle orthogonal etched grid and a few thin interrupted copper traces. One bold illuminated molten-orange rectangular portal frames the tallest central-right tower, with sparse amber scanner lines and warm reflected light. Detailed dark brushed metal, subtly smoky black air, restrained volumetric lighting, highly polished premium film title-sequence still, strong silhouette and simple structure. Place every important object between 55 and 87 percent of the width, and in the central 65 percent of the height. Left 50 percent is nearly solid graphite black (#101014) negative space for a headline to be rendered separately. Fade at the left and bottom into graphite. Very dark neutrals with rich burnt-orange accents, no neon blues or magentas, no sparks confetti. No text, no logos, no interface chrome, no watermark. Visually crisp on a wide desktop crop and a narrow crop of the right side.

## Build

```powershell
npm run build
npm run preview
```
