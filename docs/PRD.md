# Swaad.ai — Product Requirements Document (PRD)

**Version:** 1.0 · **Date:** Wed 9 Dec 2026 · **Event:** IEEE-CS VIT Internal Hack, Track 1 (Agentic AI & AI Tooling)

> **This file is the single source of truth.** It is written so that a teammate who knows nothing about the project, or an LLM coding assistant, can build their part from this file alone. If something here conflicts with a chat message, this file wins until the team updates it. If you change a contract (Section 9), update this file in the same pull request.

---

## 0. How to use this document with your LLM

1. Paste this **entire file** into your coding assistant (Claude, ChatGPT, Cursor, Copilot Chat, etc.).
2. Then send this prompt, filling in your person number:

```
You are helping me build Swaad.ai for a 2.5-day hackathon. The full PRD is above.
I am Person <N> (<role name>). Build ONLY the files and folders that Section 13 assigns to Person <N>.
Follow the data contracts in Section 9 and the database schema in Section 10 exactly — other teammates
are coding against the same contracts in parallel. Where another person's part is not ready, call the
stub described in Section 9.4 instead of writing your own version.
Start with the "Tonight (Review 1)" tasks for my role in Section 13, then the Thursday tasks.
Write small, testable pieces. After each piece, tell me how to run and test it.
```

3. When your assistant proposes changing a contract (a function signature, an API route, a JSON field), **stop** and tell the team first. Contracts are shared.

---

## 1. Hackathon context (read this first)

| Item | Detail |
|---|---|
| Event | IEEE-CS VIT **Internal Hack** — site: internalhack.ieeecsvit.com |
| Track | **Track 1: Agentic AI & AI Tooling** — "Build agents. Extend capabilities. Automate workflows." Projects must go beyond basic LLM wrappers and show meaningful reasoning, tool use, orchestration, memory, evaluation or execution. |
| Team | 4 people (Section 13) |
| Review 1 | **Wed 9 Dec, 8:00 pm, online.** Bring the problem, the plan, and whatever already runs. |
| Submissions close | **Fri 11 Dec, 8:00 pm.** Team leader submits a description + GitHub repo link. Make sure repo, Figma (if any) and demo links work. |
| Final review | **Fri 11 Dec, 9:00 pm, in person.** Live demo to the panel. |
| Judging criteria | Not published. Assume: usefulness, originality, technical depth (agentic, not a wrapper), working demo, proof that it works. |

**Track 1's suggested problem areas that Swaad.ai covers:** agent orchestration (multi-step morning workflow), agent memory (pantry and household memory), observability (agent trace panel), agent evaluation (tests + 30-day simulator), tool use (voice, payments, messaging, ordering).

---

## 2. One-paragraph summary

Swaad.ai is an AI agent for Indian households that have a cook. Every morning it **calls the cook** (in our demo, a phone-style page in the browser), talks in **Hindi/Hinglish**, learns what groceries are running low, offers **3 menus that respect every family member's health rules**, lets the cook pick one, and then **reorders groceries on its own** when it is confident and the spend is under a limit the family set. When it is unsure or the spend is high, it **asks the family on WhatsApp** instead. Payments use a **pre-authorised hold** so the family is charged only the real bill.

**Pitch line:** *ChatGPT can suggest a menu. It can't call your cook at 7 am, remember that the atta runs out on Thursday, and order it within your budget.*

---

## 3. Problem, users, goals

### 3.1 Problem
In many Indian homes, someone has to decide "aaj kya banega?" every day, track groceries in their head, and remember who in the family can't eat what (diabetes, low salt, Tuesday no non-veg, fasting days). Groceries run out mid-week, the same dishes repeat, health limits get missed, and the working family members get interrupted with small decisions all day. The team's founding story: watching family members struggle with daily meal planning and grocery shopping.

### 3.2 Users
| User | Who | How they use Swaad.ai |
|---|---|---|
| **Family admin** | A working parent or adult child | Sets family members, health rules, budget and auto-order limit on a **web dashboard** (mobile-friendly). Gets WhatsApp alerts only when needed. |
| **Cook** | Household cook, speaks Hindi/Hinglish, may only have a basic phone | **Never installs anything.** Talks to the agent on a call each morning. |

### 3.3 Goals (hackathon)
1. A working **morning loop**: call → understand stock → ask only about uncertain items → 3 safe menus → cook picks → order automatically or ask the family.
2. **Health rules enforced by code**, never by the LLM. Zero violations, proven by tests.
3. **Proof with numbers** on the final slide: parsing accuracy, rule violations (0), unhappy paths handled (7/7), 30-day simulation results vs a fixed weekly order.
4. A clear, reliable **3-minute live demo** with a backup video.

### 3.4 Non-goals (this week)
- Real phone calls to arbitrary numbers, real money, real deliveries.
- A mobile app, multiple households at scale, login/auth beyond a single demo household.
- Recipes or cooking instructions.

### 3.5 Competitors and how we differ
Similar products exist: **CookMate** (AI kitchen companion; coordinates with your cook on WhatsApp using voice notes; orders groceries automatically), **KitchenOS** (WhatsApp bot for shared flats; sends the cook the meal plan as text + voice note), **RasoiOS**. Our differences — repeat these to judges:
1. **Works on any phone call.** Competitors need WhatsApp and a smartphone-comfortable cook. A normal call works on a basic keypad phone.
2. **Health rules enforced by code**, not left to the AI. Unsafe dishes are removed before the AI ever sees them.
3. **A pantry that knows what it doesn't know.** Every item has a confidence level; the agent only asks about uncertain items, so calls stay under a minute.
4. **Bounded autonomy.** Auto-orders only within family-set spend and confidence limits; everything else escalates.
5. **Tested, not just demoed.** A 30-day simulated household with measurable results.

---

## 4. Scope: features and priorities

**P0** = must work live on Friday. **P1** = makes it impressive. **P2** = only if time is left. "Mock" means our own fake service that **keeps the same request/response shape as the real one**, so it can be swapped later.

| ID | Priority | Feature | Real or mock |
|---|---|---|---|
| F1 | P0 | Browser "cook call" page: push-to-talk, Hindi/Hinglish speech in, spoken Hindi reply out | Real speech APIs (Gnani; Sarvam fallback; browser speech as last resort) |
| F2 | P0 | Understand stock from speech: item, amount, unit, confidence | Real (LLM with JSON output + rule-based normalisation) |
| F3 | P0 | Pantry model with confidence and days-left prediction | Real (Python) |
| F4 | P0 | Ask only about uncertain items (max 2 questions) | Real |
| F5 | P0 | Health rules as hard filters on dishes | Real |
| F6 | P0 | 3 menu suggestions; cook picks one by voice | Real |
| F7 | P0 | Decision engine: auto-order or ask the family, with a reason | Real |
| F8 | P0 | Family dashboard: Today, Pantry, Orders, Rules & Limits | Real |
| F9 | P0 | Agent trace panel: every step and why | Real |
| F10 | P1 | Weekly payment hold + one final capture | Real sandbox (Pine Labs UAT, test cards) |
| F11 | P1 | WhatsApp alert to family with Approve / Reject buttons | Real (WhatsApp Cloud API test number) |
| F12 | P1 | Shop catalog + order placement | Mock (stands in for an ONDC seller / local kirana) |
| F13 | P1 | Pincode serviceability + shipment creation | Mock (modelled on Delhivery) |
| F14 | P1 | 30-day household simulator + results page | Real (Python) |
| F15 | P1 | Unhappy paths U1–U7 handled (Section 6.3) | Real |
| F16 | P2 | Real outbound phone call | Twilio / Exotel trial, verified numbers only |
| F17 | P2 | Fasting calendar (Navratri, Ekadashi) | Real |
| F18 | P2 | Leftover tracking | Real |

---

## 5. Glossary

| Term | Meaning |
|---|---|
| Household | One family using Swaad.ai. The demo has exactly one (id `1`). |
| Member | A person in the household; has health rules and food likes/dislikes. |
| Rule | A hard restriction, e.g. "no added sugar" for a diabetic member. Enforced in code. |
| Pantry item | A grocery item the household keeps (atta, toor dal…), with estimated quantity, daily use and confidence. |
| Confidence | 0.0–1.0: how sure the agent is about an item's current quantity. Falls every day it isn't confirmed. |
| Days left | Estimated days until an item runs out = quantity ÷ daily use. |
| Dish | A single dish from `data/dishes.json` (e.g. "Aloo Gobi"). |
| Menu | A set of dishes for the day: one **main**, one **side**, one **staple** (roti/rice). |
| Call | One morning conversation with the cook, made of turns. |
| Turn | One cook utterance + one agent reply. |
| Escalation | A WhatsApp/dashboard request asking the family to approve or reject something. |
| Hold / pre-auth | Money blocked on the family's card but not yet charged. |
| Capture | Actually charging (part of) a held amount. |
| Trace | Ordered log of every step the agent took and why. |
| Mock | Our own fake version of an outside service with the same shapes. |

---

## 6. User flows

### 6.1 Setup (once, by family admin, on the dashboard)
1. Open **Rules & Limits**. Add members, e.g. Papa (40, no rule), Mummy (38, low salt), Nani (68, diabetic → no added sugar), Kid (10, no spicy).
2. Set **auto-order limit** (default ₹800 per order) and **weekly budget** (default ₹2,000).
3. Set **cook name**, **cook phone**, **call time** (default 07:00), **delivery pincode**.
4. Click **"Authorise this week's budget"** → Pine Labs hosted checkout opens → pay with a **sandbox test card** → a hold for the weekly budget is created (Section 11.3).
5. Seed pantry: either accept defaults from `data/default_pantry.json` or edit quantities.

### 6.2 The morning loop (happy path)
State IDs below are used in code (`call_flow.py`) and in the trace. If the team's KEN case document uses different names for the same states, keep the IDs here and put the KEN names in comments.

| State | Name | What happens |
|---|---|---|
| S0 | SCHEDULED | Scheduler (07:00) or "Run morning now" button creates a `call` row. |
| S1 | CALLING | Cook call page "rings". Cook presses **Answer**. |
| S2 | GREETING | Agent: greeting + "What is running low today?" |
| S3 | STOCK_REPORT | Cook speaks. STT → text → `parse_stock()` → pantry updated with high confidence. |
| S4 | CLARIFY | Agent asks about at most **2** uncertain items that matter for the next 3 days (`pick_questions()`). Each answer → `parse_stock()` again. |
| S5 | OFFER_MENUS | `plan_menus()` returns 3 safe menus. Agent reads them out. Dashboard shows them as cards. |
| S6 | PICK | Cook says "pehla wala" / "rajma chawal" / "do number". `parse_menu_choice()` → index. |
| S7 | CONFIRM_CLOSE | Agent confirms dish and says whether groceries are ordered or the family will be asked. Call ends. |
| S8 | DECIDE | `build_reorder()` + `decide()` → `auto` or `ask_family`. |
| S9a | AUTO_ORDER | Check pincode (mock Delhivery) → place shop order (mock) → create shipment (mock) → record spend against weekly hold. |
| S9b | ESCALATE | WhatsApp alert with Approve / Reject. On Approve → go to S9a. On Reject → no order, trace logs it. |
| S10 | DELIVERED | Demo button "Mark delivered" (or mock delivery timer) → pantry quantities increase. Weekly capture happens at end of week (or via "Close week" demo button). |

### 6.3 Unhappy paths (must all be handled — each has a test)

| ID | Situation | Detection | Behaviour |
|---|---|---|---|
| U1 | Cook doesn't answer | No "Answer" within 60 s (demo: 15 s) | Retry once after 10 min (demo: 30 s). Second miss → WhatsApp family "Cook not reachable; suggested menu: …" using last-known pantry. No auto-order that day. |
| U2 | Unclear answer | STT empty, or `parse_*` returns nothing / confidence < 0.4 | Agent: "माफ़ कीजिए, फिर से बोलिए?" (once). Second failure → skip that question; for stock, mark items as unconfirmed; for menu pick, choose menu 1 and say so. |
| U3 | Pincode not served | Mock Delhivery `serviceable: false` | Don't place order. Escalate: "Delivery not available at {pincode}; please buy locally: {items}". |
| U4 | No rider assigned | Mock shipment returns `status: "UNASSIGNED"` | Retry once after 5 min (demo: 10 s). Still unassigned → notify family, keep order pending. |
| U5 | Payment problem | No active weekly hold, or hold remaining < order total, or Pine Labs error | Don't place order. Escalate with reason; dashboard shows "Authorise budget" button. |
| U6 | Voice service fails | STT/TTS API error or timeout > 8 s | Switch to fallback provider (Gnani → Sarvam → browser). If all fail, show text on cook page and send the menu to family as text. Trace logs the fallback. |
| U7 | Family doesn't respond | Escalation open > 60 min (demo: 2 min) | Send one reminder. Still nothing → expire escalation, no order, item stays flagged on dashboard. |

---

## 7. System architecture

```
                ┌───────────────────────────── Frontend (Next.js) ─────────────────────────────┐
                │  /call  (cook phone page)   /  (Today)   /pantry   /orders   /settings   /trace   /results │
                └───────────────┬──────────────────────────────────────────────────────────────┘
                                │ REST (JSON, multipart audio), polling every 2 s
                ┌───────────────▼──────────────── Backend (FastAPI, Python) ───────────────────┐
                │ routes (main.py)                                                              │
                │   ├── voice/  stt.py  tts.py  call_flow.py (S0–S10, U1–U7)                     │
                │   ├── brain/  parse.py pantry.py rules.py menus.py decide.py  (pure Python)    │
                │   ├── integrations/ pinelabs.py whatsapp.py shop_mock.py delhivery_mock.py     │
                │   ├── sim/    household_sim.py cook_persona.py baseline.py                    │
                │   ├── trace.py  scheduler.py  db.py  models.py  contracts.py                   │
                └───────┬───────────────┬───────────────┬───────────────┬──────────────────────┘
                        │               │               │               │
                  SQLite file     Gnani / Sarvam     Pine Labs UAT   WhatsApp Cloud API
                  (swaad.db)      (speech)           (payments)      (family alerts)
```

**Key principle:** the LLM is used for only two things — (1) turning the cook's words into structured JSON, and (2) optionally making replies sound natural. **Every decision** (what's safe to cook, what to order, whether to ask the family) is plain, testable Python in `brain/`. This is our answer to "isn't this just an LLM wrapper?"

---

## 8. Tech stack and setup

### 8.1 Stack

| Layer | Choice | Notes |
|---|---|---|
| Frontend | **Next.js 14+ (App Router) + React + TypeScript + Tailwind CSS + shadcn/ui** | Mobile-friendly. |
| Charts | **Recharts** | Simulation results, pantry bars. |
| Backend | **Python 3.11 + FastAPI + Uvicorn** | Auto docs at `/docs`. |
| ORM / DB | **SQLModel + SQLite** (`backend/swaad.db`) | No setup. |
| Scheduler | **APScheduler** | 07:00 daily job + manual trigger endpoint. |
| HTTP client | **httpx** | For all outside APIs. |
| Speech | **Gnani Vachana** (STT + TTS) → **Sarvam** fallback → browser Web Speech API last resort | Hindi/Hinglish. |
| LLM | Any one model with JSON output the team has a key for (e.g. Claude, GPT, Gemini), **or** a local model via **Ollama** (e.g. Qwen 2.5 7B Instruct) on a laptop GPU | Wrap behind `llm.py` so it can be swapped. |
| Payments | **Pine Labs Online (Plural) UAT sandbox** | Card pre-auth via hosted checkout + capture. |
| Messaging | **WhatsApp Cloud API** test number | Up to 5 verified recipients. |
| Tests | **pytest** (backend), optional Playwright (frontend) | |
| Tunnel (webhooks) | **cloudflared** or **ngrok** | WhatsApp & Pine Labs webhooks need a public HTTPS URL. |
| Hosting | Local laptop for demo; optional Vercel (frontend) + Render (backend) | Always keep a local fallback. |

### 8.2 Repository layout (exact)

```
swaad/
├── README.md                  # run steps (copy Section 8.3)
├── .gitignore                 # includes .env, *.db, node_modules, __pycache__, .next
├── .env.example               # all variable names from Section 8.4, no values
├── data/
│   ├── dishes.json            # Section 10.3
│   ├── catalog.json           # Section 10.4
│   ├── items.json             # canonical item list + Hindi aliases (Section 10.2)
│   ├── default_pantry.json
│   ├── default_household.json
│   └── test_utterances.jsonl  # Section 15.2
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py            # FastAPI app + all routes (Person 3)
│   │   ├── models.py          # SQLModel tables (Person 3)
│   │   ├── db.py              # engine/session, seed() (Person 3)
│   │   ├── contracts.py       # shared dataclasses + stub functions (Section 9.4)
│   │   ├── trace.py           # log_trace() helper (Person 3)
│   │   ├── scheduler.py       # APScheduler setup (Person 3)
│   │   ├── llm.py             # call_llm_json(prompt, schema) wrapper (Person 2)
│   │   ├── brain/             # Person 2 — pure Python, NO FastAPI imports
│   │   │   ├── parse.py
│   │   │   ├── pantry.py
│   │   │   ├── rules.py
│   │   │   ├── menus.py
│   │   │   └── decide.py
│   │   ├── voice/             # Person 1
│   │   │   ├── stt.py
│   │   │   ├── tts.py
│   │   │   ├── phrases.py     # Hindi reply templates (Section 13.1.1)
│   │   │   └── call_flow.py   # state machine S0–S10, U1–U7
│   │   ├── integrations/      # Person 3
│   │   │   ├── pinelabs.py
│   │   │   ├── whatsapp.py
│   │   │   ├── shop_mock.py
│   │   │   └── delhivery_mock.py
│   │   └── sim/               # Person 4
│   │       ├── household_sim.py
│   │       ├── cook_persona.py
│   │       └── baseline.py
│   ├── static/audio/          # generated TTS files (git-ignored)
│   └── tests/
│       ├── test_parse.py      # Person 2
│       ├── test_rules.py      # Person 2
│       ├── test_menus.py      # Person 2
│       ├── test_decide.py     # Person 2
│       ├── test_unhappy.py    # Person 1 (U1–U7)
│       └── test_api.py        # Person 3
└── frontend/
    ├── package.json
    ├── lib/
    │   ├── api.ts             # fetch helpers (Person 4)
    │   └── types.ts           # TS mirrors of Section 9 types (Person 4, agreed with all)
    └── app/
        ├── layout.tsx
        ├── page.tsx           # Today (Person 4)
        ├── pantry/page.tsx    # Person 4
        ├── orders/page.tsx    # Person 4
        ├── settings/page.tsx  # Person 4
        ├── trace/page.tsx     # Person 4
        ├── results/page.tsx   # Person 4
        └── call/page.tsx      # Cook phone page (Person 1)
```

### 8.3 Local setup

```bash
# backend
cd backend
python3.11 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env   # then fill in keys
uvicorn app.main:app --reload --port 8000                  # API docs: http://localhost:8000/docs

# frontend
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev       # http://localhost:3000

# tests
cd backend && pytest -q

# public URL for webhooks (pick one)
cloudflared tunnel --url http://localhost:8000
# or: ngrok http 8000
```

`backend/requirements.txt` (starting point):
```
fastapi
uvicorn[standard]
sqlmodel
httpx
python-multipart
python-dotenv
apscheduler
pydantic>=2
pytest
```
Add the LLM SDK you use (`anthropic`, `openai`, `google-genai`, or `ollama`) and `gnani-vachana` if you use Gnani's Python client.

### 8.4 Environment variables (`.env`, never committed)

| Variable | Used by | Example / note |
|---|---|---|
| `LLM_PROVIDER` | llm.py | `anthropic` \| `openai` \| `gemini` \| `ollama` |
| `LLM_API_KEY` | llm.py | empty for ollama |
| `LLM_MODEL` | llm.py | the model name for your provider |
| `OLLAMA_URL` | llm.py | `http://localhost:11434` |
| `STT_PROVIDER` | stt.py | `gnani` \| `sarvam` \| `browser` |
| `TTS_PROVIDER` | tts.py | `gnani` \| `sarvam` \| `browser` |
| `GNANI_API_KEY` | stt/tts | from speechstack@gnani.ai |
| `SARVAM_API_KEY` | stt/tts | from sarvam.ai dashboard |
| `PINELABS_CLIENT_ID` | pinelabs.py | Dashboard → Settings → API Keys (test mode) |
| `PINELABS_CLIENT_SECRET` | pinelabs.py | same |
| `PINELABS_BASE_URL` | pinelabs.py | `https://pluraluat.v2.pinepg.in` |
| `WHATSAPP_TOKEN` | whatsapp.py | temporary token, expires in 24 h |
| `WHATSAPP_PHONE_NUMBER_ID` | whatsapp.py | from Meta App Dashboard → WhatsApp → API Setup |
| `WHATSAPP_VERIFY_TOKEN` | whatsapp.py | any string you choose, used for webhook verification |
| `FAMILY_WHATSAPP_NUMBER` | whatsapp.py | E.164, e.g. `+9198XXXXXXXX`, must be a verified test recipient |
| `PUBLIC_BASE_URL` | pinelabs/whatsapp | the tunnel URL |
| `DEMO_MODE` | everywhere | `true` shortens timers (Section 6.3) |
| `PAYMENTS_MOCK` | pinelabs.py | `true` fakes hold/capture if the sandbox misbehaves |
| `MOCK_NO_RIDER` | delhivery_mock.py | `true` makes shipments come back `UNASSIGNED` (demo U4) |
| `NEXT_PUBLIC_API_URL` | frontend | `http://localhost:8000` |

---

## 9. Contracts (shared — do not change without telling the team)

### 9.1 Python types (`backend/app/contracts.py`)

```python
from dataclasses import dataclass, field
from typing import Literal, Optional

Unit = Literal["kg", "g", "l", "ml", "pcs", "pack"]

@dataclass
class StockReport:            # one item mentioned by the cook
    item_id: str              # canonical id from data/items.json, e.g. "toor_dal"
    qty: Optional[float]      # numeric amount in `unit`, or None if only a level was said
    unit: Optional[Unit]
    level: Optional[Literal["empty", "low", "half", "enough", "full"]]  # when no number was said
    confidence: float         # 0.0–1.0, how sure the parser is
    raw_text: str             # the words this came from

@dataclass
class PantryItem:
    item_id: str
    name_en: str
    name_hi: str
    qty: float                # in base unit of the item
    unit: Unit
    daily_use: float          # base units per day
    confidence: float         # 0.0–1.0
    last_confirmed: str       # ISO date
    days_left: float          # computed

@dataclass
class Dish:
    id: str
    name_en: str
    name_hi: str
    course: Literal["main", "side", "staple"]
    ingredients: dict[str, float]   # item_id -> base units per serving
    tags: list[str]

@dataclass
class Menu:
    index: int                # 1, 2 or 3
    main: Dish
    side: Dish
    staple: Dish
    score: float
    why: list[str]            # short reasons, e.g. ["uses leftover rice", "not cooked this week"]
    uses_items: list[str]

@dataclass
class OrderLine:
    item_id: str
    sku: str
    qty_packs: int
    price_inr: float

@dataclass
class Decision:
    action: Literal["auto", "ask_family", "none"]
    lines: list[OrderLine]
    total_inr: float
    reason_code: Literal["OK", "OVER_LIMIT", "LOW_CONFIDENCE", "NOT_IN_CATALOG",
                         "PINCODE", "NO_HOLD", "OVER_BUDGET", "NOTHING_NEEDED"]
    reason_text: str          # human sentence for the trace and WhatsApp
```

### 9.2 Brain function signatures (Person 2 implements; everyone calls)

```python
# brain/parse.py
def parse_stock(text: str) -> list[StockReport]: ...
def parse_menu_choice(text: str, menus: list[Menu]) -> Optional[int]: ...   # returns 1/2/3 or None
def parse_yes_no(text: str) -> Optional[bool]: ...

# brain/pantry.py
def apply_reports(pantry: list[PantryItem], reports: list[StockReport], today: str) -> list[PantryItem]: ...
def daily_decay(pantry: list[PantryItem], days: int = 1) -> list[PantryItem]: ...
def pick_questions(pantry: list[PantryItem], candidate_dishes: list[Dish], max_q: int = 2) -> list[str]: ...  # item_ids
def add_delivery(pantry: list[PantryItem], lines: list[OrderLine], catalog: dict) -> list[PantryItem]: ...

# brain/rules.py
def allowed_dishes(dishes: list[Dish], members: list[dict], rules: list[dict], date: str) -> list[Dish]: ...
def violations(menu: Menu, members: list[dict], rules: list[dict], date: str) -> list[str]: ...  # must be [] for any returned menu

# brain/menus.py
def plan_menus(household: dict, pantry: list[PantryItem], dishes: list[Dish],
               history: list[dict], date: str, n: int = 3) -> list[Menu]: ...

# brain/decide.py
def build_reorder(pantry: list[PantryItem], catalog: dict, horizon_days: int = 7) -> list[OrderLine]: ...
def decide(lines: list[OrderLine], pantry: list[PantryItem], household: dict,
           hold: Optional[dict], pincode_ok: bool) -> Decision: ...
```

Brain functions must be **pure** (no database, no network, no FastAPI). They take data in and return data out. This lets the simulator call them thousands of times.

### 9.3 REST API (Person 3 implements in `main.py`)

All responses are JSON. Base URL `http://localhost:8000`. Household is always `1` in the demo.

| Method & path | Request | Response | Used by |
|---|---|---|---|
| `POST /api/demo/reset` | — | `{ok: true}` (re-seeds DB from `data/`) | P4 demo |
| `POST /api/demo/run-morning` | — | `{call_id}` (creates call in S1) | P4 Today page |
| `POST /api/call/{call_id}/answer` | — | `TurnResponse` (greeting, S2) | P1 call page |
| `POST /api/call/{call_id}/turn` | multipart `audio` (webm/wav) **or** JSON `{text}` | `TurnResponse` | P1 call page, tests |
| `GET /api/call/{call_id}` | — | `{id, state, turns:[…], menus:[…], chosen_menu}` | P1, P4 |
| `GET /api/calls/{call_id}/trace` | — | `[{seq, time, state, step, detail}]` | P4 trace |
| `GET /api/households/1/today` | — | `{call_status, chosen_menu, order, escalation}` | P4 |
| `GET /api/households/1/pantry` | — | `PantryItem[]` | P4 |
| `PATCH /api/households/1/pantry/{item_id}` | `{qty?, daily_use?}` | `PantryItem` | P4 |
| `GET /api/households/1/settings` | — | `{household, members, rules}` | P4 |
| `PUT /api/households/1/settings` | same shape | same | P4 |
| `GET /api/households/1/orders` | — | `Order[]` | P4 |
| `POST /api/orders/{id}/approve` | — | `Order` | P4, WhatsApp webhook |
| `POST /api/orders/{id}/reject` | — | `Order` | P4, WhatsApp webhook |
| `POST /api/orders/{id}/deliver` | — | `Order` (demo button) | P4 |
| `POST /api/payments/hold` | `{amount_inr}` | `{checkout_url, hold_id}` | P4 settings |
| `POST /api/payments/close-week` | — | `{captured_inr, released_inr}` | P4 demo |
| `GET /api/payments/hold` | — | `{status, amount_inr, spent_inr, remaining_inr}` | P4 |
| `GET /webhooks/whatsapp` | Meta verify query | echo `hub.challenge` | Meta |
| `POST /webhooks/whatsapp` | Meta payload | `200` | Meta |
| `POST /webhooks/pinelabs` | Pine Labs event | `200` | Pine Labs |
| `POST /api/sim/run` | `{days: 30, seed: 42, cook_noise: 0.3}` | `SimResult` | P4 |
| `GET /api/sim/results/latest` | — | `SimResult` | P4 |
| `GET /mock/shop/catalog` | — | catalog JSON | internal |
| `POST /mock/shop/orders` | `{lines}` | `{shop_order_id, status:"CONFIRMED"}` | internal |
| `GET /mock/delhivery/pincode/{pin}` | — | `{pincode, serviceable: bool}` | internal |
| `POST /mock/delhivery/shipments` | `{shop_order_id, pincode}` | `{waybill, status:"ASSIGNED"\|"UNASSIGNED"}` | internal |

```ts
// TurnResponse
{
  call_id: number,
  state: "S2"|"S3"|"S4"|"S5"|"S6"|"S7"|"S8"|"S9a"|"S9b"|"S10"|"U1"|"U2"|"U3"|"U4"|"U5"|"U6"|"U7",
  transcript: string | null,       // what the cook said (null on answer)
  reply_text: string,              // Hindi text the agent says
  reply_audio_url: string | null,  // e.g. "/static/audio/call12_turn3.mp3"; null => frontend uses browser TTS
  menus: Menu[] | null,            // present in S5/S6
  done: boolean                    // true after S7
}

// SimResult
{
  days: number, seed: number,
  swaad:    { stockout_days: number, waste_kg: number, spend_inr: number, family_alerts: number,
              rule_violations: number, avg_questions_per_call: number, daily: DailyPoint[] },
  baseline: { stockout_days: number, waste_kg: number, spend_inr: number, family_alerts: number,
              rule_violations: number, avg_questions_per_call: number, daily: DailyPoint[] }
}
// DailyPoint = { day: number, stockouts: number, spend_inr: number, alerts: number }
```

### 9.4 Stubs (exist from hour one)

`contracts.py` contains every function in 9.2 as a **stub that returns fixed fake data in the correct shape** (e.g. `plan_menus` returns 3 hard-coded menus from `dishes.json`). Person 3's routes call the stubs first. As Person 2 finishes each real function, routes switch to the real import. Person 1 and Person 4 never wait on anyone.

---

## 10. Data

### 10.1 Database tables (`models.py`, SQLModel)

| Table | Columns |
|---|---|
| `household` | id, name, cook_name, cook_phone, cook_salutation ("didi"/"bhaiya"), call_time ("07:00"), pincode, auto_limit_inr (800), weekly_budget_inr (2000), language ("hi") |
| `member` | id, household_id, name, age, likes (JSON list of dish ids/tags), dislikes (JSON list) |
| `rule` | id, household_id, member_id (nullable = whole family), type ("exclude_tag" \| "exclude_ingredient" \| "weekday_exclude_tag" \| "fasting_dates"), value (e.g. "added_sugar"), weekday (0–6, nullable), dates (JSON, nullable), note |
| `pantry_item` | id, household_id, item_id, qty, unit, daily_use, confidence, last_confirmed |
| `usage_event` | id, household_id, item_id, date, qty_before, qty_after, source ("cook" \| "delivery" \| "decay" \| "manual") |
| `dish_history` | id, household_id, date, menu_index, main_id, side_id, staple_id |
| `call` | id, household_id, date, state, attempts, chosen_menu_index, menus_json, started_at, ended_at |
| `call_turn` | id, call_id, seq, speaker ("agent" \| "cook"), text, audio_url, state, created_at |
| `order` | id, household_id, call_id, status ("PENDING_APPROVAL" \| "APPROVED" \| "REJECTED" \| "PLACED" \| "SHIPPED" \| "DELIVERED" \| "FAILED" \| "EXPIRED"), lines_json, total_inr, decision_reason, shop_order_id, waybill, created_at |
| `escalation` | id, household_id, order_id (nullable), kind ("APPROVE_ORDER" \| "COOK_UNREACHABLE" \| "PINCODE" \| "PAYMENT" \| "NO_RIDER"), message, status ("OPEN" \| "APPROVED" \| "REJECTED" \| "EXPIRED"), reminders_sent, created_at |
| `payment_hold` | id, household_id, pinelabs_order_id, amount_inr, spent_inr, status ("CREATED" \| "AUTHORIZED" \| "CAPTURED" \| "CANCELLED" \| "FAILED"), week_start |
| `trace_event` | id, call_id (nullable), seq, time, state, step, detail |

### 10.2 `data/items.json` (canonical items + aliases)
Every item the system can understand. The parser maps cook words to these ids only — **the LLM may never invent an item**.

```json
[
  {"item_id":"atta","name_en":"Wheat flour","name_hi":"आटा","unit":"kg","aliases":["atta","aata","gehun ka atta","आटा"],"pack_size":5,"default_daily_use":0.5},
  {"item_id":"rice","name_en":"Rice","name_hi":"चावल","unit":"kg","aliases":["chawal","chaawal","rice","चावल"],"pack_size":5,"default_daily_use":0.3},
  {"item_id":"toor_dal","name_en":"Toor dal","name_hi":"अरहर दाल","unit":"kg","aliases":["dal","daal","arhar","toor","tuvar","अरहर","दाल"],"pack_size":1,"default_daily_use":0.1},
  {"item_id":"moong_dal","name_en":"Moong dal","name_hi":"मूंग दाल","unit":"kg","aliases":["moong","mung","मूंग"],"pack_size":1,"default_daily_use":0.05},
  {"item_id":"rajma","name_en":"Kidney beans","name_hi":"राजमा","unit":"kg","aliases":["rajma","राजमा"],"pack_size":1,"default_daily_use":0.03},
  {"item_id":"chana","name_en":"Chickpeas","name_hi":"छोले","unit":"kg","aliases":["chana","chole","kabuli","छोले","चना"],"pack_size":1,"default_daily_use":0.03},
  {"item_id":"potato","name_en":"Potato","name_hi":"आलू","unit":"kg","aliases":["aloo","alu","potato","आलू"],"pack_size":2,"default_daily_use":0.3},
  {"item_id":"onion","name_en":"Onion","name_hi":"प्याज़","unit":"kg","aliases":["pyaaz","pyaz","kanda","onion","प्याज"],"pack_size":2,"default_daily_use":0.25},
  {"item_id":"tomato","name_en":"Tomato","name_hi":"टमाटर","unit":"kg","aliases":["tamatar","tomato","टमाटर"],"pack_size":1,"default_daily_use":0.25},
  {"item_id":"cauliflower","name_en":"Cauliflower","name_hi":"गोभी","unit":"pcs","aliases":["gobi","phool gobi","गोभी"],"pack_size":1,"default_daily_use":0.15},
  {"item_id":"spinach","name_en":"Spinach","name_hi":"पालक","unit":"pack","aliases":["palak","पालक"],"pack_size":1,"default_daily_use":0.15},
  {"item_id":"paneer","name_en":"Paneer","name_hi":"पनीर","unit":"g","aliases":["paneer","पनीर"],"pack_size":200,"default_daily_use":40},
  {"item_id":"milk","name_en":"Milk","name_hi":"दूध","unit":"l","aliases":["doodh","milk","दूध"],"pack_size":1,"default_daily_use":1.0},
  {"item_id":"curd","name_en":"Curd","name_hi":"दही","unit":"g","aliases":["dahi","curd","दही"],"pack_size":400,"default_daily_use":150},
  {"item_id":"oil","name_en":"Cooking oil","name_hi":"तेल","unit":"l","aliases":["tel","oil","तेल"],"pack_size":1,"default_daily_use":0.05},
  {"item_id":"ghee","name_en":"Ghee","name_hi":"घी","unit":"g","aliases":["ghee","घी"],"pack_size":500,"default_daily_use":15},
  {"item_id":"salt","name_en":"Salt","name_hi":"नमक","unit":"kg","aliases":["namak","salt","नमक"],"pack_size":1,"default_daily_use":0.02},
  {"item_id":"sugar","name_en":"Sugar","name_hi":"चीनी","unit":"kg","aliases":["cheeni","chini","sugar","चीनी"],"pack_size":1,"default_daily_use":0.03},
  {"item_id":"besan","name_en":"Gram flour","name_hi":"बेसन","unit":"kg","aliases":["besan","बेसन"],"pack_size":1,"default_daily_use":0.03},
  {"item_id":"eggs","name_en":"Eggs","name_hi":"अंडे","unit":"pcs","aliases":["anda","ande","eggs","अंडे"],"pack_size":12,"default_daily_use":2},
  {"item_id":"chicken","name_en":"Chicken","name_hi":"चिकन","unit":"kg","aliases":["chicken","murga","चिकन"],"pack_size":1,"default_daily_use":0.1}
]
```

### 10.3 `data/dishes.json` (schema + starter set — expand to ~40–60)
Tags used by rules: `veg`, `non_veg`, `egg`, `added_sugar`, `high_salt`, `fried`, `spicy`, `vrat_ok`, `light`, `protein`.

```json
[
  {"id":"aloo_gobi","name_en":"Aloo Gobi","name_hi":"आलू गोभी","course":"main","ingredients":{"potato":0.1,"cauliflower":0.08,"onion":0.03,"tomato":0.04,"oil":0.01},"tags":["veg"]},
  {"id":"rajma","name_en":"Rajma","name_hi":"राजमा","course":"main","ingredients":{"rajma":0.06,"onion":0.04,"tomato":0.05,"oil":0.01},"tags":["veg","protein"]},
  {"id":"chole","name_en":"Chole","name_hi":"छोले","course":"main","ingredients":{"chana":0.06,"onion":0.04,"tomato":0.05,"oil":0.01},"tags":["veg","protein","spicy"]},
  {"id":"palak_paneer","name_en":"Palak Paneer","name_hi":"पालक पनीर","course":"main","ingredients":{"spinach":0.25,"paneer":50,"onion":0.02,"oil":0.01},"tags":["veg","protein"]},
  {"id":"egg_curry","name_en":"Egg Curry","name_hi":"अंडा करी","course":"main","ingredients":{"eggs":2,"onion":0.04,"tomato":0.05,"oil":0.01},"tags":["egg","protein"]},
  {"id":"chicken_curry","name_en":"Chicken Curry","name_hi":"चिकन करी","course":"main","ingredients":{"chicken":0.15,"onion":0.05,"tomato":0.05,"oil":0.015,"curd":30},"tags":["non_veg","protein","spicy"]},
  {"id":"aloo_sabzi","name_en":"Aloo Sabzi","name_hi":"आलू की सब्ज़ी","course":"main","ingredients":{"potato":0.15,"tomato":0.04,"oil":0.01},"tags":["veg","vrat_ok"]},
  {"id":"besan_kadhi","name_en":"Kadhi","name_hi":"कढ़ी","course":"main","ingredients":{"besan":0.02,"curd":100,"oil":0.01},"tags":["veg"]},
  {"id":"toor_dal_tadka","name_en":"Dal Tadka","name_hi":"दाल तड़का","course":"side","ingredients":{"toor_dal":0.05,"onion":0.02,"tomato":0.02,"ghee":5},"tags":["veg","protein"]},
  {"id":"moong_dal","name_en":"Moong Dal","name_hi":"मूंग दाल","course":"side","ingredients":{"moong_dal":0.05,"ghee":5},"tags":["veg","protein","light"]},
  {"id":"raita","name_en":"Raita","name_hi":"रायता","course":"side","ingredients":{"curd":100},"tags":["veg","light","vrat_ok"]},
  {"id":"papad_pickle","name_en":"Papad & Pickle","name_hi":"पापड़ अचार","course":"side","ingredients":{},"tags":["veg","high_salt","fried"]},
  {"id":"kheer","name_en":"Kheer","name_hi":"खीर","course":"side","ingredients":{"milk":0.25,"rice":0.02,"sugar":0.03},"tags":["veg","added_sugar"]},
  {"id":"roti","name_en":"Roti","name_hi":"रोटी","course":"staple","ingredients":{"atta":0.1},"tags":["veg"]},
  {"id":"rice","name_en":"Rice","name_hi":"चावल","course":"staple","ingredients":{"rice":0.08},"tags":["veg"]},
  {"id":"jeera_rice","name_en":"Jeera Rice","name_hi":"जीरा राइस","course":"staple","ingredients":{"rice":0.08,"ghee":5},"tags":["veg"]},
  {"id":"puri","name_en":"Puri","name_hi":"पूरी","course":"staple","ingredients":{"atta":0.1,"oil":0.03},"tags":["veg","fried"]}
]
```
Ingredient amounts are **per serving**; multiply by household size (number of members).

### 10.4 `data/catalog.json` (mock shop — placeholder prices for the demo)
```json
{
  "atta":      {"sku":"ATTA-5KG",   "pack_size":5,   "unit":"kg",  "price_inr":260},
  "rice":      {"sku":"RICE-5KG",   "pack_size":5,   "unit":"kg",  "price_inr":400},
  "toor_dal":  {"sku":"TOOR-1KG",   "pack_size":1,   "unit":"kg",  "price_inr":160},
  "moong_dal": {"sku":"MOONG-1KG",  "pack_size":1,   "unit":"kg",  "price_inr":140},
  "rajma":     {"sku":"RAJMA-1KG",  "pack_size":1,   "unit":"kg",  "price_inr":170},
  "chana":     {"sku":"CHANA-1KG",  "pack_size":1,   "unit":"kg",  "price_inr":120},
  "potato":    {"sku":"POTATO-2KG", "pack_size":2,   "unit":"kg",  "price_inr":70},
  "onion":     {"sku":"ONION-2KG",  "pack_size":2,   "unit":"kg",  "price_inr":80},
  "tomato":    {"sku":"TOMATO-1KG", "pack_size":1,   "unit":"kg",  "price_inr":40},
  "cauliflower":{"sku":"GOBI-1PC",  "pack_size":1,   "unit":"pcs", "price_inr":40},
  "spinach":   {"sku":"PALAK-1",    "pack_size":1,   "unit":"pack","price_inr":30},
  "paneer":    {"sku":"PANEER-200G","pack_size":200, "unit":"g",   "price_inr":90},
  "milk":      {"sku":"MILK-1L",    "pack_size":1,   "unit":"l",   "price_inr":66},
  "curd":      {"sku":"CURD-400G",  "pack_size":400, "unit":"g",   "price_inr":50},
  "oil":       {"sku":"OIL-1L",     "pack_size":1,   "unit":"l",   "price_inr":180},
  "ghee":      {"sku":"GHEE-500G",  "pack_size":500, "unit":"g",   "price_inr":330},
  "salt":      {"sku":"SALT-1KG",   "pack_size":1,   "unit":"kg",  "price_inr":28},
  "sugar":     {"sku":"SUGAR-1KG",  "pack_size":1,   "unit":"kg",  "price_inr":48},
  "besan":     {"sku":"BESAN-1KG",  "pack_size":1,   "unit":"kg",  "price_inr":110},
  "eggs":      {"sku":"EGGS-12",    "pack_size":12,  "unit":"pcs", "price_inr":84},
  "chicken":   {"sku":"CHICKEN-1KG","pack_size":1,   "unit":"kg",  "price_inr":260}
}
```

### 10.5 `data/default_household.json`
```json
{
  "household": {"id":1,"name":"Sharma family","cook_name":"Sunita","cook_salutation":"didi","cook_phone":"+91XXXXXXXXXX",
                "call_time":"07:00","pincode":"632014","auto_limit_inr":800,"weekly_budget_inr":2000,"language":"hi"},
  "members": [
    {"id":1,"name":"Papa","age":48,"likes":["rajma","chole"],"dislikes":[]},
    {"id":2,"name":"Mummy","age":45,"likes":["palak_paneer"],"dislikes":["puri"]},
    {"id":3,"name":"Nani","age":72,"likes":["moong_dal"],"dislikes":[]},
    {"id":4,"name":"Riya","age":10,"likes":["aloo_sabzi","jeera_rice"],"dislikes":["besan_kadhi"]}
  ],
  "rules": [
    {"member_id":3,"type":"exclude_tag","value":"added_sugar","note":"Nani is diabetic"},
    {"member_id":2,"type":"exclude_tag","value":"high_salt","note":"Mummy: low salt"},
    {"member_id":4,"type":"exclude_tag","value":"spicy","note":"Riya: no spicy"},
    {"member_id":null,"type":"weekday_exclude_tag","value":"non_veg","weekday":1,"note":"No non-veg on Tuesday"},
    {"member_id":null,"type":"weekday_exclude_tag","value":"egg","weekday":1,"note":"No egg on Tuesday"}
  ]
}
```
(Weekday: Monday = 0 … Sunday = 6, Python `date.weekday()`.)

---

## 11. Outside services (how each integration works)

> Exact endpoint paths and field names below come from the providers' public docs as of Dec 2026. **Before coding, open the linked docs and confirm** — providers change things. Anything we could not confirm is marked *(verify)*.

### 11.1 Speech: Gnani Vachana (primary)
- **Access:** email **speechstack@gnani.ai** with name, team/college and use case. Credentials usually arrive within 1 business day; new accounts get free credits, no credit card. **Send this email first thing.**
- **Python client:** `pip install gnani-vachana` (official client for the Vachana STT API; 10 Indian languages, automatic language detection, code-switching). Docs: docs.inya.ai/vachana. Use the client for STT; check the docs for TTS *(verify method names)*.
- **Our wrapper:** `voice/stt.py → transcribe(audio_bytes: bytes, mime: str) -> str` and `voice/tts.py → synthesize(text: str, out_path: str) -> str` (returns URL path). Keep clips short (one turn, under ~20 s).

### 11.2 Speech: Sarvam (fallback)
- Sign up at sarvam.ai; free credits on signup. Speech-to-text supports 22 Indian languages and code-mixing (Hinglish). Has text-to-speech too.
- Same wrapper interface; selected by `STT_PROVIDER` / `TTS_PROVIDER`. *(verify endpoint paths and auth header in Sarvam docs)*
- **Last resort:** set provider to `browser` → the frontend uses the Web Speech API (`webkitSpeechRecognition` with `lang="hi-IN"` and `speechSynthesis`), and sends `{text}` instead of audio to `/turn`.

### 11.3 Payments: Pine Labs Online (Plural) — UAT sandbox
- **Account:** create a free Pine Labs Online developer account; get test **Client ID / Client Secret** from Dashboard → Settings → API Keys. UAT works without production credentials.
- **Base URLs:** sandbox `https://pluraluat.v2.pinepg.in`, production `https://api.pluralpay.in`.
- **Auth:** OAuth2 `client_credentials` — call the **Generate Token API** to get a Bearer access token, then send `Authorization: Bearer <token>` *(verify token path in docs)*.
- **Pre-authorisation:** set `pre_auth: true` when creating a **hosted checkout** order (`POST /api/checkout/v1/orders`); pre-auth works **for card payments only, through hosted checkout**. The response has a `redirect_url` — open it, pay with a **sandbox test card** (Docs → Developer Tools → Test Card Details).
- **Webhook:** on success Pine Labs sends `ORDER_AUTHORIZED` and the payment status becomes `AUTHORIZED`. Point the webhook at `{PUBLIC_BASE_URL}/webhooks/pinelabs`.
- **Capture:** `PUT /api/pay/v1/orders/{order_id}/capture` with `merchant_capture_reference` and `capture_amount`. **One partial capture per order is supported — any remaining amount is auto-reversed.** You can also cancel an authorised order.
- **Amounts:** amounts are objects with value + currency *(verify whether value is in paise)*.
- **Our design (fits "one capture per order"):** once a week the family authorises a **hold for the weekly budget** (e.g. ₹2,000). Each auto-order is checked against `remaining = amount − spent` and recorded as spend (no money moves). At week end (demo: "Close week" button) we **capture the actual total once**; the rest is released automatically. If no active hold or not enough remaining → **U5**.
- **Note for judges:** in production, UPI-based recurring block/debit products (Pine Labs lists "UPI Reserve Pay") would replace the weekly card hold *(verify before claiming specifics)*.
- **Wrapper (`integrations/pinelabs.py`):** `get_token()`, `create_hold(amount_inr) -> {pinelabs_order_id, redirect_url}`, `capture(pinelabs_order_id, amount_inr)`, `cancel(pinelabs_order_id)`, `handle_webhook(payload)`.
- Docs: pinelabs.com/docs/online-payments (Pre-Authorization Flow, Capture Order, Test Cards, Postman collection).

### 11.4 WhatsApp Cloud API (family alerts)
- **Setup:** Meta for Developers → create app → add WhatsApp. This auto-creates a **test business number** that can send **free** messages to **up to 5 verified recipient numbers**, plus a pre-approved `hello_world` template. Add each teammate's number under API Setup → "Manage phone number list".
- **Token:** the temporary access token **expires in ~24 hours** → generate a fresh one on Friday afternoon.
- **Send:** `POST https://graph.facebook.com/<version>/<WHATSAPP_PHONE_NUMBER_ID>/messages` with `Authorization: Bearer <WHATSAPP_TOKEN>`.
- **Conversation window:** free-form and interactive messages can be sent within 24 h after the user last messaged the business number. **Before the demo, have the "family" phone send "hi" to the test number** so the window is open. Outside the window only approved templates (e.g. `hello_world`) can be sent.
- **Approve/Reject:** use an **interactive reply-buttons** message (up to 3 buttons). Button ids: `approve:<order_id>`, `reject:<order_id>`.
- **Webhook:** `GET /webhooks/whatsapp` must echo `hub.challenge` when `hub.verify_token == WHATSAPP_VERIFY_TOKEN`. `POST /webhooks/whatsapp` receives button replies → call approve/reject. Needs the public tunnel URL.
- **Fallback:** the dashboard has the same Approve / Reject buttons, so the demo never depends on WhatsApp alone.
- **Wrapper (`integrations/whatsapp.py`):** `send_text(to, body)`, `send_approval(to, order_id, body)`, `parse_webhook(payload) -> Optional[(action, order_id)]`.

### 11.5 Shop (mock, stands in for an ONDC seller / kirana)
- `GET /mock/shop/catalog` returns `data/catalog.json`.
- `POST /mock/shop/orders {lines}` → `{shop_order_id: "SHOP-<n>", status: "CONFIRMED"}`; unknown SKU → `400`.
- Real-world note: a production version would use an ONDC seller or a partner kirana; ONDC participation needs formal onboarding, so it is out of scope this week.

### 11.6 Delivery (mock, modelled on Delhivery)
- Real Delhivery has a **pincode serviceability API** and **shipment creation**; staging base `https://staging-express.delhivery.com`, tokens come from their onboarding team (won't arrive by Friday). Our mock keeps the same two operations:
- `GET /mock/delhivery/pincode/{pin}` → `{pincode, serviceable}`. Serviceable list in `delhivery_mock.py`, e.g. `{"632014","632006","600001"}`; anything else → `false` (used to demo **U3**).
- `POST /mock/delhivery/shipments` → `{waybill:"DL<n>", status:"ASSIGNED"}`; if env `MOCK_NO_RIDER=true` → `status:"UNASSIGNED"` (demo **U4**).

### 11.7 Phone calls (P2 only)
- **Exotel** trial: free credits, but outbound calls only to verified (whitelisted) numbers; full signup needs business KYC (PAN/GST).
- **Twilio** trial: about $15 credit, no card; calls only to up to 5 verified numbers, max 10 minutes per call, and trial calls only within your own country *(so calling Indian numbers from a non-Indian trial number may not work — verify)*.
- **Decision:** the demo uses the **browser cook page**. Only attempt real calls if everything else is done by Friday noon.

---

## 12. Agent brain — detailed logic (Person 2)

### 12.1 Parsing (`parse.py`, uses `llm.py`)
**Approach:** LLM with a strict JSON schema → then Python normalisation against `items.json`. Anything not matching a canonical item is dropped (and logged).

**LLM prompt for `parse_stock`:**
```
You extract grocery stock information from what an Indian household cook said, in Hindi, English or Hinglish.
Return ONLY JSON matching this schema:
{"items":[{"item_id": string, "qty": number|null, "unit": "kg"|"g"|"l"|"ml"|"pcs"|"pack"|null,
           "level": "empty"|"low"|"half"|"enough"|"full"|null, "confidence": number, "raw_text": string}]}
Rules:
- item_id MUST be one of: {comma-separated item_ids}. Aliases: {item_id: [aliases]...}.
  If the cook mentions something not in this list, skip it.
- "khatam", "nahi hai", "bilkul nahi" => level "empty", qty 0.
- "thoda", "kam", "thoda sa bacha" => level "low".
- "aadha" => level "half". "kaafi hai", "hai" => level "enough". "bhara hua", "poora" => "full".
- A number with a unit ("do kilo", "500 gram", "ek packet") => qty + unit; Hindi numbers: ek=1, do=2, teen=3, chaar=4, paanch=5, aadha=0.5, dedh=1.5, dhai=2.5.
- confidence: 0.9 if clear, 0.6 if vague, 0.3 if you are guessing.
- Do not invent items the cook did not mention.
Cook said: "{text}"
```
**Few-shot examples to include:**
| Cook said | Expected |
|---|---|
| "दाल खत्म हो गई है, आलू थोड़े बचे हैं" | toor_dal empty 0.9; potato low 0.9 |
| "atta do kilo hai, chawal bhi kaafi hai" | atta 2 kg 0.9; rice enough 0.9 |
| "pyaaz nahi hai aur tamatar ek kilo" | onion empty 0.9; tomato 1 kg 0.9 |
| "doodh aadha packet bacha hai" | milk half 0.8 |
| "sab theek hai didi" | [] |

**Level → quantity conversion (Python, not LLM):** `empty → 0`, `low → 0.2 × pack_size`, `half → 0.5 × pack_size`, `enough → max(current_qty, 3 × daily_use)`, `full → pack_size`.

**`parse_menu_choice`:** first try regex/keywords — "pehla/pehle/ek/1/first" → 1, "doosra/do/2/second" → 2, "teesra/teen/3/third" → 3; then match dish names (en/hi) against the 3 menus' main dishes; only if both fail, ask the LLM to return `{"choice": 1|2|3|null}`.

**`parse_yes_no`:** "haan/ha/ji/theek hai/yes/ok" → True; "nahi/na/mat/no" → False; else None.

### 12.2 Pantry model (`pantry.py`)
- Each item: `qty`, `daily_use`, `confidence` (0–1), `last_confirmed`.
- **Daily decay** (run once per day, before the call): `qty = max(0, qty − daily_use)`, `confidence = confidence × 0.85`.
- **Apply cook report:** set `qty` from the report (numeric, or via level conversion), set `confidence = report.confidence`, `last_confirmed = today`.
- **Learn daily use:** if an item was confirmed on day A with `q_a` and day B with `q_b` and no delivery in between, `observed = (q_a − q_b) / (B − A)`; if `observed > 0`: `daily_use = 0.7 × daily_use + 0.3 × observed`.
- **Days left:** `days_left = qty / daily_use` (if `daily_use == 0` → 99).
- **`pick_questions`:** candidates = items used by any dish that is still allowed today; keep those with `confidence < 0.6` **and** `days_left < 4`; sort by `confidence` ascending, then `days_left` ascending; return the first `max_q` (default 2) item_ids. Items the cook already mentioned this call are excluded.
- **`add_delivery`:** `qty += qty_packs × pack_size`, `confidence = 0.95`, `last_confirmed = today`.

### 12.3 Rules (`rules.py`)
- One menu feeds the whole family, so **a dish is allowed only if it breaks no rule of any member**, plus all family-wide rules.
- Rule types:
  - `exclude_tag` → dish's `tags` must not contain `value`.
  - `exclude_ingredient` → dish's `ingredients` must not contain `value`.
  - `weekday_exclude_tag` → if `date.weekday() == weekday`, dish must not contain tag `value`.
  - `fasting_dates` (P2) → on those dates, only dishes tagged `vrat_ok`.
- `allowed_dishes()` filters **before** scoring. `violations(menu, …)` re-checks a finished menu and must return `[]` — call it as an assertion in `plan_menus` and in tests.

### 12.4 Menus (`menus.py`)
1. `ok = allowed_dishes(...)`; split into mains, sides, staples.
2. For every (main, side, staple) combination, compute:
   - `stock` = fraction of required ingredients (for `n_members` servings) with `qty ≥ needed` → weight **3**
   - `repeat` = −1 for each of main/side cooked in the last 3 days (from `dish_history`) → weight **2**
   - `likes` = +1 per member who likes the main or side, −1 per dislike → weight **1**
   - `protein` = +1 if main or side has tag `protein` → weight **1**
   - `score = 3·stock + 2·repeat + 1·likes + 1·protein`
3. Pick the top 3 menus with **different mains**. Fill `why` with short reasons ("all ingredients in stock", "Papa likes rajma", "not cooked this week").
4. If fewer than 3 valid menus, return what exists; if none, return `[]` and the call flow escalates.

### 12.5 Reorder and decision (`decide.py`)
- **`build_reorder`:** for each item with `days_left < 3` (lead time 1 day + buffer 2): `need = horizon_days × daily_use − qty`; `qty_packs = ceil(need / pack_size)` (min 1); look up SKU and price in catalog. Items not in catalog → kept aside for `NOT_IN_CATALOG`.
- **`decide`** checks in this order and returns the first failing reason:
  1. no lines → `none` / `NOTHING_NEEDED`
  2. any item not in catalog → `ask_family` / `NOT_IN_CATALOG`
  3. `not pincode_ok` → `ask_family` / `PINCODE` (U3)
  4. no hold or hold status ≠ AUTHORIZED → `ask_family` / `NO_HOLD` (U5)
  5. `total > hold.remaining` → `ask_family` / `OVER_BUDGET` (U5)
  6. `total > household.auto_limit_inr` → `ask_family` / `OVER_LIMIT`
  7. any ordered item with `confidence < 0.7` → `ask_family` / `LOW_CONFIDENCE`
  8. otherwise → `auto` / `OK`
- `reason_text` example: *"Ordering 5 kg atta and 1 kg toor dal (₹420) because they run out in 1.5 days and ₹420 is under your ₹800 limit."*

### 12.6 `llm.py`
```python
def call_llm_json(prompt: str, schema_hint: str, temperature: float = 0) -> dict:
    """Calls the configured provider, forces JSON output, retries once on invalid JSON, raises LLMError otherwise."""
```
Log every LLM call (prompt length, latency, success) to the trace when a `call_id` is available.

---

## 13. Team roles — who builds what

Names: fill in before starting. Person 1 is the team leader (submits on the dashboard).

| Person | Role | Owns (folders/files) |
|---|---|---|
| **1** | Voice & call flow, team leader, pitch | `frontend/app/call/`, `backend/app/voice/`, `tests/test_unhappy.py`, final pitch |
| **2** | Agent brain | `backend/app/brain/`, `backend/app/llm.py`, `data/items.json`, `data/dishes.json`, `data/test_utterances.jsonl`, `tests/test_parse.py`, `test_rules.py`, `test_menus.py`, `test_decide.py` |
| **3** | Backend, data & integrations (integrator) | `main.py`, `models.py`, `db.py`, `trace.py`, `scheduler.py`, `contracts.py` (stubs), `backend/app/integrations/`, `data/catalog.json`, `data/default_*.json`, `requirements.txt`, `tests/test_api.py`, tunnel + keys |
| **4** | Frontend, simulator & demo | `frontend/` (except `app/call/`), `frontend/lib/`, `backend/app/sim/`, demo video, submission text, slides |

### 13.1 Person 1 — Voice & call flow (leader)
**Goal:** the cook call works end to end and survives every unhappy path.

**Builds**
- `frontend/app/call/page.tsx` — a phone-style screen: cook name, a ringing state with **Answer**, then one big **hold-to-talk** mic button (MediaRecorder → webm), live captions of agent and cook lines, the 3 menus as large numbered cards in S5/S6, and a "call ended" screen. Plays `reply_audio_url`; if null, uses `speechSynthesis` with `lang="hi-IN"`. Polls `GET /api/call/{id}` every 2 s for state.
- `voice/stt.py`, `voice/tts.py` — provider switch (gnani → sarvam → browser), 8-second timeout, fallback on error (**U6**), saves TTS audio to `backend/static/audio/`.
- `voice/phrases.py` — all Hindi templates (Section 13.1.1).
- `voice/call_flow.py` — the state machine. Function `handle_turn(call_id, text) -> TurnResponse` and `answer(call_id) -> TurnResponse`. Calls brain functions (stubs at first), writes `call_turn` rows and trace events via `trace.log_trace()`. Implements U1, U2, U6 timers/logic; U3–U5, U7 are triggered by Person 3's code but the call flow must say the right closing line.
- `tests/test_unhappy.py` — one test per U1–U7 (use `{text}` turns, no audio).

**Tonight (Review 1)** — [ ] speak one Hindi line on the call page and hear a reply (stub brain is fine) · [ ] slide/outline for the problem and plan.
**Thursday** — [ ] full S0–S7 flow with real brain · [ ] Gnani or Sarvam working · [ ] U1, U2, U6 working.
**Friday** — [ ] all 7 unhappy tests passing · [ ] rehearse pitch twice · [ ] submit by 7 pm.

#### 13.1.1 Hindi phrase templates — `voice/phrases.py`
Use Devanagari for TTS. `{s}` = salutation ("दीदी"/"भैया").
| Key | Text |
|---|---|
| `greet` | नमस्ते {s}, मैं स्वाद बोल रही हूँ। आज रसोई में क्या ख़त्म हो रहा है? |
| `ask_item` | {s}, {item_hi} कितना बचा है? |
| `got_it` | ठीक है, नोट कर लिया। |
| `menus` | आज के लिए तीन विकल्प हैं। एक: {m1}। दो: {m2}। तीन: {m3}। कौन सा बनाएँगी? |
| `confirm_auto` | ठीक है, आज {menu} बनेगा। {items} मैंने मँगवा दिया है, कल तक आ जाएगा। |
| `confirm_ask` | ठीक है, आज {menu} बनेगा। {items} के लिए मैं घर वालों से पूछ लेती हूँ। |
| `confirm_none` | ठीक है, आज {menu} बनेगा। सामान पूरा है। |
| `repeat` | माफ़ कीजिए, एक बार फिर से बोलिए? |
| `default_pick` | कोई बात नहीं, आज पहला विकल्प बना लीजिए: {m1}। |
| `bye` | धन्यवाद {s}, नमस्ते। |
(If the cook is male, change "बनाएँगी" → "बनाएँगे". Ask a native speaker on the team to proofread.)

### 13.2 Person 2 — Agent brain
**Goal:** every decision is correct, explainable and tested. This is the technical core judges will probe.

**Builds:** everything in Section 12 (`parse.py`, `pantry.py`, `rules.py`, `menus.py`, `decide.py`, `llm.py`), the data files `items.json`, `dishes.json` (grow to 40–60 dishes with correct tags), `test_utterances.jsonl` (30+ lines, ideally recorded from real cooks/family members), and the four test files.

**Rules for this code:** pure functions, no DB, no FastAPI, no global state; type hints everywhere; every function has at least 3 tests.

**Tonight** — [ ] `parse_stock` working on 5 sample sentences · [ ] `allowed_dishes` + `plan_menus` returning 3 safe menus for the default household · [ ] `decide` returning a decision with a reason.
**Thursday** — [ ] pantry decay/learning · [ ] `pick_questions` · [ ] all tests passing · [ ] 30 test utterances collected.
**Friday** — [ ] parsing accuracy report (`python -m app.brain.eval` prints % correct) · [ ] 1,000-day rule-violation test = 0 · [ ] help Person 4 wire the simulator.

### 13.3 Person 3 — Backend, data & integrations (integrator)
**Goal:** one running API that glues voice, brain, money and messaging together; the main branch always runs.

**Builds**
- Repo skeleton (first hour, before anyone else codes): folders from 8.2, `.gitignore`, `.env.example`, `README.md`, `contracts.py` with **stubs** for all brain functions, `models.py`, `db.py` with `seed()` from `data/`.
- All routes in 9.3 (`main.py`), CORS for `http://localhost:3000`, static files at `/static`.
- `trace.py → log_trace(call_id, state, step, detail)`.
- `scheduler.py` — 07:00 daily job + `POST /api/demo/run-morning`; daily `daily_decay` before the call.
- Order pipeline after S8: pincode check → shop order → shipment → update order status; escalation creation and expiry (**U3, U4, U5, U7**).
- `integrations/pinelabs.py`, `whatsapp.py`, `shop_mock.py`, `delhivery_mock.py` (Section 11).
- Webhooks + public tunnel; keep all keys in `.env`.
- `tests/test_api.py` (FastAPI `TestClient`): reset → run-morning → answer → 3 text turns → order exists.

**Tonight** — [ ] skeleton pushed by 2 pm · [ ] API running with stubs · [ ] `/api/demo/reset` and `/api/demo/run-morning` work · [ ] WhatsApp `hello_world` sent to your own phone.
**Thursday** — [ ] full order pipeline with mocks · [ ] Pine Labs hold + webhook + capture in sandbox · [ ] WhatsApp Approve/Reject round trip · [ ] escalation expiry (U7).
**Friday** — [ ] fresh WhatsApp token · [ ] demo seed data finalised · [ ] run the whole demo twice from a clean reset.

### 13.4 Person 4 — Frontend, simulator & demo
**Goal:** judges can see and trust what the agent does.

**Builds**
- `frontend/lib/types.ts` (mirror of Section 9 types) and `lib/api.ts`.
- Pages (Section 14): Today, Pantry, Orders, Settings (Rules & Limits), Trace, Results. Shared nav, mobile-first, Hindi + English labels.
- `backend/app/sim/` (Section 15.3) — runs the brain over 30 simulated days for Swaad vs baseline and returns `SimResult`.
- Results page charts; demo video (screen recording, 3 min); submission description; 5–6 slides.

**Tonight** — [ ] Today and Pantry pages rendering fake data from `types.ts` · [ ] nav + layout · [ ] trace page polling a stub.
**Thursday** — [ ] all pages on real API · [ ] Settings editable · [ ] simulator v1 producing numbers.
**Friday** — [ ] Results charts by noon · [ ] backup demo video recorded by 5 pm · [ ] slides with the final numbers.

---

## 14. Screens and UI/UX (Person 4, except Cook call = Person 1)

**Design language:** warm and calm (off-white background, saffron/turmeric accent, green for "ok", amber for "low", red for "out"), large type (16 px base, 20–28 px headings), rounded cards, one primary action per screen, Hindi + English labels side by side (e.g. "आटा · Atta"). Use shadcn/ui `Card`, `Badge`, `Button`, `Progress`, `Table`, `Switch`, `Input`, `Dialog`.

| Route | Screen | Contents |
|---|---|---|
| `/` | **Today** | Call status card (Scheduled / Ringing / Talking / Done / Missed) with **Run morning now** button; chosen menu card with `why` reasons; today's order card with status timeline (Held → Placed → Shipped → Delivered) and **Mark delivered** demo button; open escalation card with **Approve / Reject**; weekly budget bar (spent / remaining). |
| `/pantry` | **Pantry** | List of items: Hindi + English name, quantity, a **days-left bar** (green ≥ 4, amber 2–4, red < 2), a confidence dot (filled = confirmed recently, hollow = guess), last confirmed date. Inline edit qty. Sort by days left. |
| `/orders` | **Orders** | Table: date, items, total ₹, status badge, decision reason, actions. |
| `/settings` | **Rules & Limits** | Members with their rules as removable chips + "Add rule" dialog (type dropdown, value dropdown from known tags/items); auto-order limit (₹), weekly budget (₹), **Authorise this week's budget** button (opens Pine Labs checkout), cook name/phone/salutation, call time, pincode. |
| `/trace` | **Agent trace** | Left: call transcript bubbles. Right: timeline of trace events (state badge, step, detail, time). Polls every 2 s. This is the "observability" proof. |
| `/results` | **Results** | Buttons: **Run 30-day simulation**. Cards: stockout days, waste, spend, family alerts, rule violations — Swaad vs baseline. Line chart: stockouts per day; bar chart: alerts per week. Below: parsing accuracy and unhappy-path test results (static numbers updated Friday). |
| `/call` | **Cook call** (Person 1) | Phone-style page: big mic, captions, menu cards. |

**UX rules**
- Every agent action shows **"because …"** in one line.
- Every alert can be approved or rejected on the dashboard too (not only WhatsApp).
- The call never asks more than 3 questions in total and always repeats the chosen dish.
- **Demo layout:** split screen — `/call` on the left, `/trace` on the right — readable from the back of a room (zoom 125%).

---

## 15. Testing and metrics

### 15.1 Targets (these go on the final slide)
| Test | How | Target | Owner |
|---|---|---|---|
| Parsing accuracy | `data/test_utterances.jsonl` (30+ lines), compare item + level/qty | ≥ 85% items correct | P2 |
| Rule safety | Random 1,000 dates × default household → every returned menu has `violations == []` | 0 violations | P2 |
| Unhappy paths | One scripted test per U1–U7 | 7 / 7 pass | P1 |
| Call length | Simulated calls with `pick_questions` | ≤ 3 questions, < 60 s | P1/P4 |
| 30-day household | Simulator, Swaad vs fixed weekly order, same seed | Fewer stockout days, less waste, < 1 family alert per week | P4 |
| Payment sandbox | Hold ₹2,000 with test card, capture ₹1,240 | ₹760 auto-released | P3 |
| End-to-end API | `test_api.py` | passes on every merge | P3 |

### 15.2 `data/test_utterances.jsonl` format
```json
{"text":"दाल खत्म हो गई है, आलू थोड़े बचे हैं","expected":[{"item_id":"toor_dal","level":"empty"},{"item_id":"potato","level":"low"}]}
{"text":"atta do kilo hai, chawal bhi kaafi hai","expected":[{"item_id":"atta","qty":2,"unit":"kg"},{"item_id":"rice","level":"enough"}]}
{"text":"pyaaz nahi hai aur tamatar ek kilo","expected":[{"item_id":"onion","level":"empty"},{"item_id":"tomato","qty":1,"unit":"kg"}]}
{"text":"doodh aadha packet bacha hai","expected":[{"item_id":"milk","level":"half"}]}
{"text":"sab theek hai didi kuch nahi chahiye","expected":[]}
```
Collect the rest from real cooks (ask family members to forward voice notes, transcribe them) — real speech makes the number credible.

### 15.3 Simulator (`sim/`, Person 4 with Person 2)
- **Ground truth:** a hidden "true pantry" with true daily usage = item `default_daily_use × random(0.8–1.2)` each day.
- **Cook persona (`cook_persona.py`):** each day the cook reports 2–4 items the household is low on. With probability `cook_noise` the report is vague (level instead of number); 10% of reports have the wrong amount (±50%); 10% of days the cook misses the call (U1).
- **Swaad strategy:** each day run `daily_decay → apply_reports → pick_questions (answered by the persona from ground truth) → plan_menus → build_reorder → decide`. "Ask family" decisions are approved after one day (simulating a busy family). Deliveries arrive next day.
- **Baseline strategy (`baseline.py`):** every Sunday order a fixed list sized for 7 days of default usage; no daily adjustment.
- **Metrics per strategy:** stockout days (a day where any ingredient of the chosen menu is truly at 0), waste (perishables — milk, curd, spinach, paneer, tomato — held more than 5 days are counted as wasted kg), total spend ₹, family alerts, rule violations, average questions per call.
- Run with fixed seeds (e.g. 42, 7, 2026) and report averages.

### 15.4 Continuous checks
`pytest -q` must pass before every merge. Optional: a GitHub Actions workflow that runs backend tests on each pull request.

---

## 16. Git workflow (how 4 people build separately and merge)

1. **Person 3 creates the repo** (GitHub, private or public) with the full skeleton, stubs and seed data, and invites everyone. Everyone clones it.
2. **`main` must always run.** Nobody commits directly to `main`.
3. **One branch per task**, named `<area>/<task>`: `voice/stt`, `brain/rules`, `api/orders`, `ui/pantry`, `sim/v1`.
4. **Stay in your folders** (Section 13). Shared files (`main.py`, `models.py`, `contracts.py`, `requirements.txt`, `package.json`) are changed only by Person 3 — ask in the group chat.
5. **Code against contracts.** If you need something that isn't built yet, use the stub. Never change a contract silently.
6. **Merge small and often** (at least 3 times a day):
```bash
git checkout main && git pull
git checkout -b brain/rules
# ...work...
git add -A && git commit -m "brain: rules filter + tests"
git pull origin main          # bring in teammates' work; fix conflicts here, not on main
cd backend && pytest -q       # must pass
git push -u origin brain/rules
# open a Pull Request on GitHub → one teammate reviews (5 min) → merge
```
7. **Conflicts:** whoever merges second resolves them. **Never force-push `main`.** Never commit `.env` or `swaad.db`.
8. **Merge checkpoints:** Wed 7 pm (Review 1 build) · Thu 1 pm (parts connect) · Thu 9 pm (full loop works) · **Fri 3 pm feature freeze** → only bug fixes → tag `demo-final`.

---

## 17. Timeline

| When | Milestone |
|---|---|
| Wed 9 Dec, by 1 pm | Gnani email sent; Sarvam, Pine Labs, WhatsApp, LLM accounts created; repo skeleton pushed |
| Wed 9 Dec, 7 pm | Merge for Review 1: one spoken line understood and answered; dashboard on fake data |
| **Wed 9 Dec, 8 pm** | **Review 1 (online):** problem, this plan, the running pieces |
| Thu 10 Dec, 1 pm | Real brain wired into the call flow; order pipeline with mocks |
| Thu 10 Dec, 9 pm | Full morning loop end to end; Pine Labs + WhatsApp working |
| Fri 11 Dec, 12 pm | Simulator results + charts; all unhappy-path tests passing |
| Fri 11 Dec, 3 pm | Feature freeze, tag `demo-final` |
| Fri 11 Dec, 5 pm | Backup demo video recorded; slides final |
| Fri 11 Dec, 7 pm | Submission (description + repo) done — deadline is 8 pm |
| **Fri 11 Dec, 9 pm** | **Final review, in person** |

---

## 18. Demo script (3 minutes)

| Time | What | Who drives |
|---|---|---|
| 0:00–0:20 | **Problem:** the family story; "aaj kya banega" every day; Nani's diabetes. | P1 |
| 0:20–0:40 | **Setup:** Settings — 4 members, rules, ₹800 auto limit, weekly hold already authorised. | P4 |
| 0:40–1:40 | **Live call:** teammate plays the cook in Hinglish: "Didi, dal khatam ho gayi, aloo thode bache hain." Agent asks about one uncertain item, reads 3 safe menus (no kheer for Nani), cook says "doosra wala". Trace panel updates live on the right. | P1 + cook actor |
| 1:40–2:00 | **Small order:** atta + dal ₹420 → auto-ordered; budget bar moves; "because…" line. | P4 |
| 2:00–2:20 | **Big order:** reset pantry so ₹1,500 is needed → WhatsApp alert arrives on a teammate's phone → tap Approve → order placed. | P3 |
| 2:20–3:00 | **Proof:** parsing 8x%, 0 rule violations in 1,000 days, 7/7 unhappy paths, 30-day results vs weekly order. Close with the pitch line. | P1 |

**Backup plan:** if Wi-Fi or an API fails, switch providers to `browser`, or play the recorded video. Keep a phone hotspot ready.

---

## 19. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Gnani key doesn't arrive | Sarvam; last resort browser speech (`STT_PROVIDER=browser`) |
| LLM mishears or invents items | Canonical item list + normalisation; cook confirmation line; low confidence → ask family |
| Venue Wi-Fi fails | Everything runs on one laptop + phone hotspot; local Ollama model; backup video |
| WhatsApp token expires / window closed | New token Friday afternoon; family phone sends "hi" before demo; dashboard Approve buttons |
| Pine Labs sandbox issues | Keep hold/capture behind `pinelabs.py`; show recorded sandbox screenshots; `PAYMENTS_MOCK=true` switch |
| Integration hell on Thursday night | Stubs from hour one; merge 3× a day; integrator (P3) owns shared files |
| Judges: "How is this different from CookMate/KitchenOS?" | Any phone call, no app; rules enforced by code; bounded autonomy; tested over 30 simulated days |
| Judges: "Isn't this an LLM wrapper?" | Show `brain/`: LLM only parses words; all decisions are deterministic, tested Python; trace shows each step |

---

## 20. Definition of done (Friday 3 pm)

- [ ] Fresh clone → setup commands in README → app runs on a new laptop in under 10 minutes
- [ ] `POST /api/demo/reset` gives the exact demo starting state
- [ ] Full morning loop works live by voice, at least 3 times in a row
- [ ] Auto-order and WhatsApp-approval paths both work
- [ ] All tests pass (`pytest -q`), including 7 unhappy paths and the 1,000-day rule test
- [ ] Results page shows simulator numbers
- [ ] Trace page shows every step of a call
- [ ] No keys in the repo; `.env.example` complete
- [ ] README has: problem, features, architecture diagram (Section 7), setup, demo steps, team
- [ ] Backup video recorded; slides ready; submission text written

---

## 21. Submission description (draft — Person 4 polishes, Person 1 submits)

> **Swaad.ai — an AI kitchen agent that calls your cook.** Every morning Swaad.ai calls the household cook in Hindi, learns what's running low, offers three menus that respect every family member's health rules, and reorders groceries on its own within limits the family sets. When it's unsure or the spend is high, it asks the family on WhatsApp. The LLM only turns speech into data; every decision — what's safe to cook, what to order, when to ask — is deterministic, tested code with a live trace. Payments use a weekly pre-authorised hold (Pine Labs sandbox) so the family pays only the real bill. Tested with 30+ real Hinglish utterances, 1,000 simulated days of menus (0 rule violations), 7 failure scenarios, and a 30-day household simulation against a fixed weekly order. Track 1: Agentic AI & AI Tooling. Repo: <link>.

---

## 22. Open questions (decide in the first team call)

1. Which LLM provider/key do we use? (Default: whichever key a teammate already has; Ollama as offline backup.)
2. Who plays the cook in the demo, and in which language mix?
3. Exact names for Persons 1–4.
4. Do we deploy online (Vercel/Render) or demo only from a laptop? (Default: laptop + tunnel.)
5. Does the KEN case document use different state names? If yes, add them as comments next to S0–S10 / U1–U7 in `call_flow.py`.
