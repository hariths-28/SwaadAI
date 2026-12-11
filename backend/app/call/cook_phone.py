"""Terminal "cook phone": play the cook from a terminal, through the same HTTP API the /call screen uses.

    cd backend
    python -m app.call.cook_phone                    # wait for a call to ring (press Run morning elsewhere)
    python -m app.call.cook_phone --run E1           # reset to scenario E1, run the morning, then ring
    python -m app.call.cook_phone --base https://<tunnel>.trycloudflare.com --run E2

While ringing: Enter answers, "d" declines. In the call, type what the cook says (Hinglish or Hindi);
"1"/"2"/"3" picks a menu card, "/quit" hangs up the terminal (the call stays open on the server).
With --run, it also shows the family approval card (y/n) and the final order and summary.

For rehearsing before the frontend exists, and as a backup during the demo. Needs the backend running
(any LLM_PROVIDER; mock works without a key).

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import argparse
import sys
import time

import httpx

MENU_WORDS = {"1": "पहला वाला", "2": "दूसरा वाला", "3": "तीसरा वाला"}


class Phone:
    def __init__(self, client: httpx.Client, ask=input, say=print, poll_s: float = 1.0):
        self.c, self.ask, self.say, self.poll_s = client, ask, say, poll_s

    # --------------------------------------------------------------- helpers
    def _json(self, method: str, path: str, **kwargs):
        r = self.c.request(method, path, **kwargs)
        if r.status_code >= 400:
            raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json()

    def _show_reply(self, resp: dict) -> None:
        self.say(f"\n  स्वाद: {resp['reply_text']}")
        if resp.get("reply_audio_url"):
            self.say(f"         (audio: {resp['reply_audio_url']})")
        if resp.get("menus") and not resp.get("chosen_menu_index"):
            for m in resp["menus"]:
                self.say(f"    [{m['index']}] {m['main']['name_hi']} + {m['side']['name_hi']} + {m['staple']['name_hi']}"
                         f"   ({m['main']['name_en']}, {m['side']['name_en']}, {m['staple']['name_en']})")

    # --------------------------------------------------------------- steps
    def start_morning(self, scenario_id: str | None) -> int:
        body = {"scenario_id": scenario_id} if scenario_id else None
        self._json("POST", "/api/demo/reset", json=body)
        run = self._json("POST", "/api/demo/run-morning", json=body)
        self.say(f"Reset{' to ' + scenario_id if scenario_id else ''} and started the morning (run {run.get('run_id')}).")
        return run.get("run_id")

    def wait_for_ring(self, timeout_s: float = 600) -> dict | None:
        self.say("Waiting for the call to ring… (Ctrl+C to stop)")
        deadline, last = time.time() + timeout_s, None
        while time.time() < deadline:
            call = self._json("GET", "/api/call/current")
            status = call["status"] if call else None
            if status != last and status in ("SCHEDULED", "MISSED", "ENDED"):
                self.say(f"  (latest call: {status})")
            last = status
            if status == "RINGING":
                return call
            time.sleep(self.poll_s)
        return None

    def take_call(self, call: dict) -> dict | None:
        self.say(f"\n📞 Ringing… Swaad is calling {call.get('cook_name') or 'the cook'}.")
        if self.ask("   Enter = answer, d = decline: ").strip().lower().startswith("d"):
            self._json("POST", f"/api/call/{call['call_id']}/decline")
            self.say("Declined. The agent may call back once (a retry rings in about 30 s).")
            return None
        resp = self._json("POST", f"/api/call/{call['call_id']}/answer")
        self._show_reply(resp)
        while not resp["done"]:
            text = self.ask("\n  you (cook): ").strip()
            if text == "/quit":
                self.say("Left the call (it is still open on the server).")
                return resp
            text = MENU_WORDS.get(text, text) if resp.get("menus") else text
            try:
                resp = self._json("POST", f"/api/call/{call['call_id']}/turn", json={"text": text})
            except RuntimeError as e:
                self.say(f"  !! {e}")
                continue
            self._show_reply(resp)
        self.say("\n📴 Call ended.")
        return resp

    def follow_the_morning(self, timeout_s: float = 300) -> dict:
        """After the call: approve or reject if asked, then show the order and summary."""
        self.say("\nThe Ops agent is planning the order…")
        deadline, handled = time.time() + timeout_s, set()
        today = {}
        while time.time() < deadline:
            today = self._json("GET", "/api/households/1/today")
            run, esc = today.get("run") or {}, today.get("escalation") or {}
            if esc.get("status") == "OPEN" and esc.get("id") not in handled:
                handled.add(esc.get("id"))
                self.say(f"\n🔔 Family approval: {esc.get('message')}")
                yes = self.ask("   approve? y/n: ").strip().lower().startswith("y")
                self._json("POST", f"/api/escalations/{esc['id']}/{'approve' if yes else 'reject'}", json={})
            if run.get("status") in ("DONE", "FAILED"):
                break
            time.sleep(self.poll_s)
        order = today.get("draft_or_order") or {}
        if order:
            items = ", ".join(f"{l.get('item_id')} x{l.get('qty_packs')}" for l in order.get("lines", []))
            self.say(f"\n🛒 Order {order.get('status')}: ₹{order.get('total_inr')}  [{items}]")
        self.say(f"📝 {today.get('summary') or (today.get('run') or {}).get('summary') or '(no summary yet)'}")
        return today


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Play the cook from a terminal")
    ap.add_argument("--base", default="http://localhost:8000", help="backend URL (default http://localhost:8000)")
    ap.add_argument("--run", nargs="?", const="", metavar="SCENARIO",
                    help="reset and run the morning first, optionally with a scenario id like E1")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    phone = Phone(httpx.Client(base_url=args.base, timeout=60))
    try:
        if args.run is not None:
            phone.start_morning(args.run or None)
        call = phone.wait_for_ring()
        if call is None:
            print("No call rang.")
            return 1
        resp = phone.take_call(call)
        if args.run is not None and resp is not None and resp.get("done"):
            phone.follow_the_morning()
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
    except (httpx.HTTPError, RuntimeError) as e:
        print(f"\n!! {e}\n   Is the backend running at {args.base}?")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
