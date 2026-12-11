# Cook call API: guide for the `/call` screen

For Person 1. Everything here is on `main` and tested. Owner of the backend side: Person 3.
All paths are relative (`/api/...`); the Next.js rewrites forward them to the backend.

## The flow

```
No call ──poll GET /api/call/current every 1 s──► status RINGING
   │                                                │
   │                              [Answer] POST /api/call/{id}/answer ──► greeting (TurnResponse)
   │                              [Decline] POST /api/call/{id}/decline ──► {ok: true}, call is MISSED
   ▼
In call: cook speaks or types ──► POST /api/call/{id}/turn ──► agent reply (TurnResponse)
         repeat until TurnResponse.done == true ──► "Call ended" screen
```

## 1. `GET /api/call/current`

Poll every 1 s while the screen is open. Returns the most recent call, or `null` before any call today.

```json
{"call_id": 7, "status": "RINGING", "cook_name": "Sunita", "salutation": "didi",
 "attempt": 1, "max_attempts": 2}
```

`attempt` is 1 for the first call of the day and 2 for the retry. A `MISSED` call with
`attempt == max_attempts` was the last try: show "Couldn't reach the cook today; the family has been told",
not "the agent will try once more".

| `status` | Show |
|---|---|
| `null` (no body) or `SCHEDULED` | "No call" idle screen. `SCHEDULED` is a retry that rings by itself in ~30 s. |
| `RINGING` | Ringing screen: pulsing avatar, cook name, **Answer** (green), **Decline** (red). Rings for 20 s, then becomes `MISSED` on its own. |
| `IN_PROGRESS` | The in-call view (this phone already answered; restore it with `GET /api/call/{id}`). |
| `ENDED` | "Call ended" with the chosen dish. |
| `MISSED` | "Missed call". If `attempt < max_attempts` the agent may call back once (it shows up as `SCHEDULED`); if `attempt == max_attempts` there are no more calls today. |

## 2. `POST /api/call/{id}/answer`, no body

Starts the Call agent and returns its greeting as a `TurnResponse` (below). Takes 2-5 s with a real AI: show "स्वाद सोच रही है…" meanwhile. `409` if the call isn't ringing any more.

## 3. `POST /api/call/{id}/turn`: one cook turn

Send **either** form:

```http
POST /api/call/7/turn
Content-Type: application/json

{"text": "didi dal khatam ho gayi, atta thoda sa hai"}
```

Use JSON with `webkitSpeechRecognition` (`lang = "hi-IN"`, send the final result) or the "Type instead" box.

```js
const form = new FormData();
form.append("audio", blob, "turn.webm");          // MediaRecorder blob, e.g. audio/webm;codecs=opus
fetch(`/api/call/${id}/turn`, { method: "POST", body: form });
```

Use multipart only if you record audio yourself. The server transcribes it (Sarvam). If that fails, the reply is **`503` with `{"detail": {"fallback": "browser", "error": "..."}}`**. Nothing was added to the call, so switch to browser speech or the text box and send the same turn again as JSON.

Menu cards: tapping card 2 should send `{"text": "दूसरा वाला"}` (1 → `पहला वाला`, 3 → `तीसरा वाला`).

Errors: `404` unknown call, `409` call not in progress (answer it first, or it already ended), `422` bad body.

## `TurnResponse` (answer and turn)

```json
{
  "call_id": 7,
  "transcript": "didi dal khatam ho gayi, atta thoda sa hai",
  "reply_text": "दीदी, आलू कितना बचा है?",
  "reply_audio_url": "/static/audio/call7_turn3.mp3",
  "menus": null,
  "chosen_menu_index": null,
  "phase": "clarify",
  "done": false
}
```

| Field | Use |
|---|---|
| `transcript` | What the cook said, as the server understood it (`null` on answer). Show it as the cook's caption. |
| `reply_text` | The agent's Hindi line. Show it as a caption. |
| `reply_audio_url` | If set, **play it**. If `null`, **speak `reply_text`** with `speechSynthesis` and a `hi-IN` voice. |
| `menus` | Set once menus are offered: 3 objects, each with `index`, `main`, `side` and `staple` (each has `name_hi`, `name_en`), and `why` (reasons). Show 3 big numbered cards. |
| `chosen_menu_index` | 1, 2 or 3 once the cook has picked. Highlight that card. |
| `phase` | `greeting` → `stock` → `clarify` → `menus` → `closing` → `ended`. Use it for small UI hints. |
| `done` | `true` after the last line. Play or speak `reply_text`, then show "Call ended". |

## 4. `POST /api/call/{id}/decline`, no body

The cook presses Decline. Returns `{"ok": true}`; the call becomes `MISSED` and the Ops agent may schedule one retry (it shows up as `SCHEDULED`, then `RINGING`). `409` if it was already answered or over.

## 5. `GET /api/call/{id}`: restore or show the transcript

```json
{"id": 7, "status": "IN_PROGRESS", "attempt": 1, "max_attempts": 2,
 "turns": [{"speaker": "agent", "text": "नमस्ते दीदी…", "created_at": "2026-12-11T10:02:03"},
           {"speaker": "cook", "text": "dal khatam", "created_at": "…"}],
 "menus": [ … same objects as TurnResponse.menus … ],
 "chosen_menu_index": null}
```

Use it after a page reload, and for the transcript column on the laptop `/agent` view.

## Good to know

- **If the AI fails or takes more than 12 s**, the server answers from a fixed Hindi script instead (the "fallback" in the trace). The response shape is the same, so the screen doesn't need to do anything different.
- Agent replies are short (1-2 sentences, Devanagari). Keep captions large.
- Browser speech needs Chrome, and HTTPS on phones (the cloudflared tunnel). Show "Use Chrome, or type" if `webkitSpeechRecognition` is missing.
- For a quick test with no AI key: start the backend with `LLM_PROVIDER=mock`, then `POST /api/demo/reset` with `{"scenario_id": "E1"}` and `POST /api/demo/run-morning` with the same body. The call rings within a second.
