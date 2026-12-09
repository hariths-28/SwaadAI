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
