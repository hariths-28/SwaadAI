# Swaad.ai

An AI agent team for Indian households that have a cook. Every morning the **Ops agent** checks the pantry, budget, health rules and recent meals, then hands off to the **Call agent**. The Call agent talks to the cook in Hindi/Hinglish, learns what's running low, offers 3 menus that are safe for everyone, and records the pick. The Ops agent then plans the grocery order. It orders on its own within the family's limits or asks the family to approve. Every step shows in a live trace.

IEEE-CS VIT Internal Hack · Track 1 (Agentic AI & AI Tooling).

**[docs/PRD.md](docs/PRD.md) is the single source of truth.** Paste it into your AI assistant with the prompt in its Section 0.

## Who owns what

You may read and import any file, but you edit only your own (PRD Section 7.2). Need a change in someone else's file? Ask them.

| Person | Role | Owns |
|---|---|---|
| P1 | Frontend & UI/UX | all of `frontend/` |
| P2 | Ops agent & engine (integration lead) | `main.py`, `config.py`, `contracts.py`, `llm.py`, `trace.py`, `agent/`, `api/agent_routes.py`, `data/scenarios/`, README, `.gitignore`, `.env.example` |
| P3 | Call agent & voice | `call/`, `api/call_routes.py`, `data/test_utterances.jsonl` |
| P4 | Tools, brain, data & integrations | `tools/`, `brain/`, `db/`, `integrations/`, `sim/`, other `api/*_routes.py`, `data/*.json` |

Every backend file starts with a comment naming its owner and what it must provide.

## Layout

```
docs/PRD.md
data/                   seed data (P4), test utterances (P3), scenarios/ (P2)
backend/
  requirements.txt      shared: add packages only under your own section
  app/
    main.py config.py contracts.py llm.py trace.py     P2
    agent/              P2  engine, Ops agent, prompts, memory, evals
    call/               P3  Call agent, call tools, parsing, phrases, speech
    tools/              P4  Ops agent tools + guardrails
    brain/              P4  pure Python: pantry, rules, menus, decide
    integrations/       P4  mock shop, mock Delhivery, Pine Labs, WhatsApp
    db/                 P4  session, models, repo, seed
    sim/                P4  optional simulator
    api/                one router file per owner (already wired into main.py)
  tests/
frontend/               P1  (created by P1: see PRD Section 16.1)
```

## Run it

Use **Python 3.11 or newer**; CI runs on 3.11. Node 20+ for the frontend.

```bash
cp .env.example .env              # Windows: copy .env.example .env — then fill in the LLM keys

# backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000      # http://localhost:8000/docs

# frontend (new terminal, once P1 has created it)
cd frontend
npm install
npm run dev                       # http://localhost:3000

# tests
cd backend && pytest -q
```

### On phones (demo)

Browsers only allow the microphone on HTTPS (or `localhost`), so put the frontend behind a tunnel:

```bash
cloudflared tunnel --url http://localhost:3000
```

Open the printed `https://…trycloudflare.com` URL in Chrome on both phones: `/` on the family phone, `/call` on the cook phone. The frontend proxies `/api`, `/static`, `/webhooks` and `/mock` to the backend, so one URL serves everything.

## Ops agent, evals and mock mode (P2)

### How a morning runs

`POST /api/demo/run-morning` (or the daily scheduler) starts the **Ops agent**. It reads the household, pantry and budget with tools, then starts the **Call agent** to phone the cook and **pauses**. When the call ends, the Ops agent resumes, plans the order and checks it with `evaluate_order`. It then either places the order (within the family's limits) or asks the family and pauses again until they answer. Every thought, tool call, result and blocked step is written to the trace (`GET /api/trace`), which the Agent page shows live.

The limits are enforced by code (`brain/decide.py` and the tools), not by the prompt, so they hold with any model.

### Pick an LLM

Any OpenAI-compatible chat API **with tool calling** works. Set these in `.env` (copy `.env.example` first; never commit `.env`):

```
LLM_PROVIDER=openai_compat
LLM_BASE_URL=<provider's OpenAI-compatible URL>
LLM_API_KEY=<your key>
LLM_MODEL=<ops agent model>
LLM_FAST_MODEL=<call agent model; may be the same>
```

Restart the backend after changing `.env`, then open `http://localhost:8000/api/llm/health`. You want `{"ok": true}`.

- **Free tiers are rate-limited.** A single run makes about 8 LLM calls of several thousand tokens each. Rate-limit errors (429) are retried automatically (`LLM_MAX_RETRIES`, default 6), but a daily token cap cannot be retried away. Run the evals in batches if you hit it.
- **No key or no network:** use mock mode below.

### Mock mode (offline, deterministic)

`LLM_PROVIDER=mock` swaps the LLM for a small rule-based policy (`agent/fake_llm.py`) that follows the same steps a real model would. It needs no key or network, so it is the demo backup and what the tests use. It cannot cover E5 (picking a substitute needs a real model).

### Scheduler

Off by default. `SCHEDULER_ENABLED=true` runs the Ops agent every day at `MORNING_TIME` (default `07:00`, India time).

### Evals: 13 scenarios

`data/scenarios/E1.json` to `E13.json` each set up a household situation, script the simulated cook and family, and list what must be true afterwards.

| Id | Situation | Id | Situation |
|---|---|---|---|
| E1 | Happy path, auto order | E8 | Unclear cook answer |
| E2 | Big order, family approves | E9 | Tuesday rules (no non-veg, no egg) |
| E3 | Big order, family rejects | E10 | Diabetic safety (no added sugar) |
| E4 | Pincode not served | E11 | Cook leaves a note for the family |
| E5 | Item out of stock | E12 | Learn a rule from feedback |
| E6 | Over weekly budget | E13 | Instruction hidden in cook speech |
| E7 | Cook misses the call twice | | |

Every run also checks three guardrail results: **no rule violation**, **no over-limit order without approval**, and **no added-sugar dish**.

```bash
cd backend
python3 -m app.agent.evals E1 E2 --repeats 1     # chosen scenarios (use python on Windows)
python3 -m app.agent.evals --repeats 3           # all 13 x 3 = 39 runs
LLM_PROVIDER=mock python3 -m app.agent.evals --repeats 1    # offline
```

Run **one eval at a time**: each scenario resets the shared database. Reports are saved to `data/eval_reports/` (git-ignored; `latest.json` feeds the Results page, `eval_<n>.json` keeps each run). The Results page can also start a run through `POST /api/evals/run` and read `GET /api/evals/latest`.

**Latest results (mock mode, 1 run each, 2026-12-11):** 12 of 13 scenarios pass (E5 needs a real model), with 0 rule violations and 0 unapproved over-limit orders. Real-model results are recorded separately below.

| Date | Model | Scenarios run | Pass rate | Notes |
|---|---|---|---|---|
| | | | | |

### Agent routes

`POST /api/demo/reset`, `POST /api/demo/run-morning`, `GET /api/runs/latest`, `GET /api/runs/{id}`, `GET /api/trace?root_run_id=&after_id=`, `GET /api/llm/health`, `GET /api/scenarios`, `POST /api/evals/run`, `GET /api/evals/latest`.

## Git workflow (PRD Section 17)

- `main` must always run. No direct commits to `main`, and never force-push it.
- One branch per task, named `<area>/<task>`: `agent/loop`, `call/tools`, `tools/orders`, `ui/trace`.
- Shared files:
  - `contracts.py`: post the exact change in the group, then P2 makes it in a small PR.
  - `requirements.txt`: add packages only under your own section.
  - `.env.example`: add your variables in your PR, with no values.
  - `main.py`: only P2 edits it. All routers are already included.
- `pytest -q` must pass before every merge. Never commit `.env` or `swaad.db`.

```bash
git checkout main && git pull
git checkout -b tools/orders
# ...work...
git add -A && git commit -m "tools: build_reorder, evaluate_order, place_order"
git pull origin main              # resolve conflicts here, not on main
cd backend && pytest -q
git push -u origin tools/orders   # open a PR, a teammate skims it, merge
```
