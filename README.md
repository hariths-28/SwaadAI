# Swaad.ai

An AI agent for Indian households with a cook. Every morning it calls the cook in Hindi/Hinglish, learns what's running low, offers 3 menus that respect every family member's health rules, and reorders groceries within family-set limits — or asks the family on WhatsApp when it isn't sure.

IEEE-CS VIT Internal Hack · Track 1 (Agentic AI & AI Tooling). **[docs/PRD.md](docs/PRD.md) is the single source of truth** — if you change a contract, update the PRD in the same pull request.

## Layout

```
data/                  seed data (items, dishes, catalog, default household + pantry, test utterances)
backend/app/
  main.py models.py db.py contracts.py trace.py scheduler.py config.py llm.py
  brain/               Person 2 — pure Python, no FastAPI / DB / network
  voice/               Person 1 — STT, TTS, Hindi phrases, call state machine
  integrations/        Person 3 — Pine Labs, WhatsApp, mock shop, mock Delhivery
  sim/                 Person 4 — 30-day household simulator
backend/tests/
frontend/              Next.js dashboard + cook call page (/call is Person 1)
```

## Run it

Use **Python 3.11+** (the whole team should be on the same version) and Node 20+.

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy ..\.env.example ..\.env    # macOS/Linux: cp ../.env.example ../.env  — then fill in keys
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs · health check: http://localhost:8000/api/health

### Frontend

```bash
cd frontend
npm install
npm run dev                     # http://localhost:3000
```

The frontend talks to `http://localhost:8000` by default; override with `NEXT_PUBLIC_API_URL` in `frontend/.env.local`.

### Tests

```bash
cd backend
pytest -q
```

### Public URL for webhooks (WhatsApp, Pine Labs) and for opening /call on a phone

```bash
cloudflared tunnel --url http://localhost:8000
# or: ngrok http 8000
```

The browser only allows microphone access on `localhost` or HTTPS, so open the cook page on a phone through the tunnel.

## Working together

- `main` must always run. Never commit to `main` directly; never force-push it.
- One branch per task: `<area>/<task>` — `voice/stt`, `brain/rules`, `api/orders`, `ui/pantry`, `sim/v1`.
- Stay in your folders. Shared files (`main.py`, `models.py`, `contracts.py`, `requirements.txt`, `package.json`) change only through Person 3.
- Code against `app/contracts.py`. If a function isn't built yet, call its stub. Never change a contract silently.
- `pytest -q` must pass before every merge. Never commit `.env` or `swaad.db`.

```bash
git checkout main && git pull
git checkout -b brain/rules
# ...work...
git add -A && git commit -m "brain: rules filter + tests"
git pull origin main
cd backend && pytest -q
git push -u origin brain/rules      # then open a PR, one teammate reviews, merge
```
