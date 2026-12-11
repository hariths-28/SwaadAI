# swaad.ai frontend

Mobile-first Next.js app (App Router, TypeScript, Tailwind v4) for the swaad.ai household agents.
Design source: the Figma file “design swaad.ai” (maroon glass cards on a lotus wallpaper; Berkshire Swash, Abhaya Libre, DM Sans, Noto Sans Devanagari).

## Run

```bash
npm install
Copy-Item .env.example .env.local   # PowerShell
# Set BACKEND_URL=http://localhost:8000 and NEXT_PUBLIC_USE_MOCK=false
npm run dev                    # http://localhost:3000
```

The backend reads the repository-root `.env`; Next.js reads `frontend/.env.local`.
Changing the frontend environment requires restarting the Next.js dev server.
Set `NEXT_PUBLIC_USE_MOCK=true` to run without the backend. `lib/mock.ts` plays the E2 story
(cook call → over-limit order → family approval → placed) through the same polling code as the real API.
The flag is read at build time, so restart `dev` / rebuild after changing it.

The browser only talks to its own origin. `next.config.ts` rewrites `/api`, `/static`, `/webhooks`
and `/mock` to `BACKEND_URL`, so one HTTPS tunnel (`cloudflared tunnel --url http://localhost:3000`)
serves both phones, and the cook's microphone works.

## Screens

| Route | Screen |
|---|---|
| `/` | Today: run morning, approval card, loop status, menu, groceries, budget, summary |
| `/agent` | Agent trace timeline (two columns ≥ 1024 px: live call + summary on the right) |
| `/call` | Cook phone: ringing → in call (hi-IN speech or type) → menus → ended. No tab bar |
| `/pantry` | Stock list, days-left bars, inline quantity edit |
| `/orders` | Order history with decision reasons |
| `/settings` | Rules, limits, cook, pincode, rule proposals; links to `/results`, `/demo` |
| `/results` | Eval runner and report |
| `/demo` | Scenario picker, reset, flags |

## Layout

- `lib/types.ts` mirrors `backend/app/contracts.py` and PRD §9.4 (same field names).
- `lib/api.ts` is the only place that calls `fetch`; `lib/mock.ts` implements the same `Api` interface.
- `hooks/usePolling.ts`, `hooks/useTrace.ts` poll Today (1.5 s), runs, and `trace?after_id=` (1 s).
- Pure logic (`lib/format.ts`, `lib/trace.ts`, `lib/today.ts`, `lib/settings.ts`) is unit-tested in `tests/`.

## Checks

```bash
npm run lint && npm run typecheck && npm test && npm run build
```

Voice needs Chrome (`webkitSpeechRecognition`); other browsers get a “type instead” fallback.
