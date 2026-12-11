"""Call tools (PRD 10.1 #8, 10.3). P2's registry imports the two lists below by name:

    CALL_TOOLS      record_stock, get_uncertain_items, offer_menus, record_menu_choice, say, end_call
    OPS_CALL_TOOLS  start_cook_call, schedule_retry_call

Each tool is fn(ctx: ToolContext, **args) -> dict. Success: {"ok": True, ...}. Normal failure:
{"ok": False, "error": ...}. Guardrail refusals are raised as GuardrailBlock. Results stay short:
the model reads them on every turn.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

from datetime import date

from app.brain import menus as menus_brain, pantry as pantry_brain, rules as rules_brain  # P4
from app.call import call_agent, parse, phrases, store
from app.contracts import GuardrailBlock, Menu, ToolContext, ToolSpec
from app.db import repo  # P4

MAX_FOCUS_ITEMS = 3
MAX_CALLS_PER_DAY = call_agent.MAX_CALLS_PER_DAY
MAX_RETRIES_PER_DAY = 1
RETRY_MINUTES_MIN, RETRY_MINUTES_MAX = 5, 120
MAX_QUESTIONS = 2
MAX_PICK_ATTEMPTS = 2
NOTE_MAX = 120
SAY_MAX = 220
END_MAX = 300
NOTES_FOR_FAMILY_MAX = 400


def _today(ctx: ToolContext) -> str:
    return ctx.today or date.today().isoformat()


def _call(ctx: ToolContext):
    if ctx.call_id is None:
        raise ValueError("This tool needs an active call (ctx.call_id is empty).")
    call = store.get_call(ctx.call_id)
    if call.fallback:
        # A slow agent run that finishes after the fallback script took over must not talk over it.
        raise ValueError("This call was handed to the fallback script. Stop; do not call more tools.")
    return call


def _check_hindi(text: str, limit: int) -> str | None:
    """Returns an error message, or None if the text is fine to speak."""
    if not text:
        return "Text is empty. Say something to the cook in Hindi."
    if len(text) > limit:
        return f"Too long ({len(text)} characters, max {limit}). Say it in 1-2 short sentences."
    if not any("ऀ" <= ch <= "ॿ" for ch in text):
        return "Speak Hindi in Devanagari script (for example: ठीक है, नोट कर लिया।)."
    return None


def _salutation(ctx: ToolContext) -> str:
    return repo.get_household(ctx.household_id).get("cook_salutation", "didi")


# =========================================================================== Ops agent tool

def start_cook_call(ctx: ToolContext, focus_item_ids: list[str], note_for_cook: str | None = None) -> dict:
    today = _today(ctx)
    if store.count_calls_on(today, ctx.household_id) >= MAX_CALLS_PER_DAY:
        raise GuardrailBlock("CALL_LIMIT", f"The cook was already called {MAX_CALLS_PER_DAY} times today. "
                                           "Do not call again; plan with what you know or notify the family.")
    meta = repo.get_items_meta()
    ids, dropped = [], []
    for item_id in focus_item_ids or []:
        item_id = str(item_id).strip()
        if item_id in meta and item_id not in ids:
            ids.append(item_id)
        elif item_id not in ids:
            dropped.append(item_id)
    ids = ids[:MAX_FOCUS_ITEMS]
    note = (note_for_cook or "").strip()[:NOTE_MAX] or None

    call_id = call_agent.create_call(ctx.root_run_id or ctx.run_id, ids, note, today)
    store.trace_log(ctx.run_id, ctx.agent, "handoff", "start_cook_call",
                    {"call_id": call_id, "focus_item_ids": ids,
                     "focus_hi": [meta[i]["name_hi"] for i in ids], "note_for_cook": note})
    result = {"ok": True, "call_id": call_id, "status": "RINGING", "focus_item_ids": ids}
    if dropped:
        result["dropped_unknown_items"] = dropped
    return result


START_COOK_CALL_PARAMS = {
    "type": "object",
    "properties": {
        "focus_item_ids": {"type": "array", "items": {"type": "string"}, "maxItems": MAX_FOCUS_ITEMS,
                           "description": "Canonical item ids to ask the cook about first, most important first."},
        "note_for_cook": {"type": "string", "maxLength": NOTE_MAX,
                          "description": "Optional short instruction for the call agent, in English."},
    },
    "required": ["focus_item_ids"],
}


def schedule_retry_call(ctx: ToolContext, after_minutes: int = 30) -> dict:
    """U1: the cook missed today's call. Ring once more later; the Ops run waits for that call's summary."""
    today = _today(ctx)
    calls = store.calls_on(today, ctx.household_id)
    if not calls:
        return {"ok": False, "error": "No call today to retry. Use start_cook_call first."}
    retries = sum(1 for c in calls if c.attempt > 1)
    if retries >= MAX_RETRIES_PER_DAY or len(calls) >= MAX_CALLS_PER_DAY:
        raise GuardrailBlock("RETRY_LIMIT", "The one retry for today was already used. Do not call again; "
                                            "tell the family with a menu suggestion instead, and do not order.")
    last = calls[-1]
    if last.status in ("SCHEDULED", "RINGING", "IN_PROGRESS"):
        return {"ok": False, "error": "The cook's call is still in progress. Wait for it to finish."}
    if last.status == "ENDED":
        return {"ok": False, "error": "The cook already answered today. No retry is needed."}

    try:
        minutes = int(after_minutes)
    except (TypeError, ValueError):
        minutes = 30
    minutes = max(RETRY_MINUTES_MIN, min(RETRY_MINUTES_MAX, minutes))
    delay = call_agent.retry_delay_s(minutes)
    call_id = call_agent.create_call(ctx.root_run_id or ctx.run_id, list(last.focus_items), last.note_for_cook,
                                     today, ring_in_s=delay)
    meta = repo.get_items_meta()
    store.trace_log(ctx.run_id, ctx.agent, "handoff", "schedule_retry_call",
                    {"call_id": call_id, "retry": True, "rings_in_seconds": round(delay),
                     "focus_item_ids": list(last.focus_items),
                     "focus_hi": [meta[i]["name_hi"] for i in last.focus_items if i in meta]})
    return {"ok": True, "call_id": call_id, "status": "SCHEDULED", "rings_in_seconds": round(delay)}


SCHEDULE_RETRY_CALL_PARAMS = {
    "type": "object",
    "properties": {
        "after_minutes": {"type": "integer", "minimum": RETRY_MINUTES_MIN, "maximum": RETRY_MINUTES_MAX,
                          "description": "Minutes to wait before calling again (demo mode rings after 30 s)."},
    },
    "required": ["after_minutes"],
}


# =========================================================================== Call agent tools

# --- steps shared by the tools below and by fallback_script.py ---------------------------

def save_stock(call, cook_text: str, hid: int, today: str) -> parse.ParseResult:
    """Parse what the cook said, update the pantry and remember the reports on the call row."""
    last = store.latest_agent_turn(call.id)
    asked = parse.asked_item(last.text) if last and not call.menus_json else None
    parsed = parse.parse_stock_detailed(cook_text, asked_item_id=asked)
    if parsed.reports:
        pantry = repo.get_pantry(hid)
        repo.save_pantry(pantry_brain.apply_reports(pantry, parsed.reports, today), source="cook", hid=hid)
        merged = {r["item_id"]: r for r in call.stock_reports_json}
        merged.update({r.item_id: r.model_dump() for r in parsed.reports})
        store.update_call(call.id, stock_reports_json=list(merged.values()))
    return parsed


def uncertain_items(call, hid: int, today: str, max_q: int) -> list:
    """Pantry items worth asking about (P4's pick_questions), minus what the cook already reported."""
    pantry = repo.get_pantry_current(today, hid)      # decayed to today, as build_reorder sees it
    candidates = rules_brain.allowed_dishes(repo.get_dishes(), repo.get_members(hid), repo.get_rules(hid), today)
    already = sorted({r["item_id"] for r in call.stock_reports_json})
    ids = pantry_brain.pick_questions(pantry, candidates, already, max_q=max_q)
    by_id = {p.item_id: p for p in pantry}
    return [by_id[i] for i in ids if i in by_id]


def plan_safe_menus(call_id: int, hid: int, today: str, log_run_id: int | None, agent: str) -> list[Menu]:
    """Up to 3 menus from P4's planner, re-checked against every rule, stored on the call row."""
    household, members, rules = repo.get_household(hid), repo.get_members(hid), repo.get_rules(hid)
    menus = menus_brain.plan_menus(household, members, rules, repo.get_pantry(hid), repo.get_dishes(),
                                   repo.get_history(3, hid), today, n=3)
    # Defence in depth: plan_menus already filters by rules; never let an unsafe menu reach the cook.
    safe = [m for m in menus if not rules_brain.violations(m, members, rules, today)]
    if len(safe) < len(menus):
        store.trace_log(log_run_id, agent, "error", "offer_menus",
                        {"error": "plan_menus returned a menu that breaks a rule; it was removed"})
    safe = [m.model_copy(update={"index": i}) for i, m in enumerate(safe, start=1)]
    if safe:
        store.update_call(call_id, menus_json=[m.model_dump() for m in safe], chosen_menu_index=None)
    return safe


def menus_read_out(menus: list[Menu], salutation: str) -> str | None:
    if len(menus) != 3:
        return None
    names = [phrases.menu_hi(m.main.name_hi, m.side.name_hi, m.staple.name_hi) for m in menus]
    return phrases.say("menus", salutation, m1=names[0], m2=names[1], m3=names[2])


def complete_call(call, text: str, chosen: int | None, notes: str | None, hid: int, today: str,
                  log_run_id: int | None, agent: str):
    """Say the last line, end the call, record the menu, and hand the summary back to the Ops agent."""
    store.add_turn(call.id, "agent", text)
    store.update_call(call.id, status="ENDED", ended_at=store.now_iso(), chosen_menu_index=chosen,
                      notes_for_family=notes)
    store.trace_log(log_run_id, agent, "say", "end_call", {"text": text, "call_id": call.id})
    summary = call_agent.build_summary(call.id, "COMPLETED" if chosen else "ABANDONED")
    if summary.chosen_menu:
        try:
            repo.add_history(today, summary.chosen_menu, hid)
        except Exception as e:
            store.trace_log(log_run_id, agent, "error", "add_history", {"error": str(e)})
    call_agent.notify_ops(summary, log_run_id=log_run_id, log_agent=agent)
    return summary


# --- the six tools -----------------------------------------------------------------------

# --- the next step, decided once per cook turn ----------------------------------------
# record_stock also works out what comes next (one clarifying question, or the 3 menus) so the model can
# speak straight away: 2 LLM round trips per cook turn instead of 4-5. get_uncertain_items and
# offer_menus stay available and return the SAME decision within that turn (no double counting), so a
# model, or the mock AI, that still calls them step by step gets identical results.
# Keyed by (call id, the call's unique ring timestamp, cook turn number): call ids restart after a demo
# reset, so the id alone could reuse an old morning's decision.
_NEXT: dict[tuple, dict] = {}


def _turn_key(call) -> tuple:
    return (call.id, call.started_at, store.count_turns(call.id, "cook"))


def _decide_next(call, ctx: ToolContext) -> dict:
    key = _turn_key(call)
    if key in _NEXT:
        return _NEXT[key]
    hid, today = ctx.household_id, _today(ctx)
    decision: dict = {}
    if call.questions_asked < MAX_QUESTIONS:
        items = uncertain_items(call, hid, today, max_q=1)
        if items:
            store.update_call(call.id, questions_asked=call.questions_asked + 1)
            p = items[0]
            decision = {"ask_about": {"item_id": p.item_id, "name_hi": p.name_hi,
                                      "days_left": round(p.days_left, 1), "confidence": round(p.confidence, 2)},
                        "say": phrases.say("ask_item", _salutation(ctx), item_hi=p.name_hi)}
    if not decision:
        menus = plan_safe_menus(call.id, hid, today, ctx.run_id, ctx.agent)
        if menus:
            decision = {"offer_menus": [{"index": m.index, "main_hi": m.main.name_hi, "side_hi": m.side.name_hi,
                                         "staple_hi": m.staple.name_hi, "why": m.why} for m in menus]}
            read_out = menus_read_out(menus, _salutation(ctx))
            if read_out:
                decision["say"] = read_out
        else:
            decision = {"no_menus": "No safe menu could be planned today. Tell the cook the family will decide "
                                    "the menu, then end the call."}
    _NEXT[key] = decision
    return decision


def record_stock(ctx: ToolContext, cook_text: str) -> dict:
    call = _call(ctx)
    parsed = save_stock(call, cook_text, ctx.household_id, _today(ctx))
    meta = repo.get_items_meta()

    result = {
        "ok": True,
        "updated": [{"item_id": r.item_id, "name_hi": meta.get(r.item_id, {}).get("name_hi", r.item_id),
                     "qty": r.qty, "unit": r.unit, "level": r.level, "confidence": r.confidence}
                    for r in parsed.reports],
        "ignored": parsed.ignored,
    }
    if not parsed.reports:
        result["note"] = "No stock recognised. Ask once more in simpler words, then move on."
    call = store.get_call(call.id)
    if not call.menus_json or _turn_key(call) in _NEXT:
        result["next"] = _decide_next(call, ctx)
    return result


def get_uncertain_items(ctx: ToolContext) -> dict:
    call = _call(ctx)
    decided = _NEXT.get(_turn_key(call))
    if decided is not None:                                  # record_stock already decided this turn
        ask = decided.get("ask_about")
        return {"ok": True, "items": [ask] if ask else []}
    if call.questions_asked >= MAX_QUESTIONS:
        return {"ok": True, "items": [], "note": f"{MAX_QUESTIONS} questions already asked. Move on to menus."}

    items = uncertain_items(call, ctx.household_id, _today(ctx), MAX_QUESTIONS - call.questions_asked)
    if not items:
        return {"ok": True, "items": []}

    # The agent asks about the first item this turn, so that is one question used.
    store.update_call(call.id, questions_asked=call.questions_asked + 1)
    return {"ok": True, "items": [{"item_id": p.item_id, "name_hi": p.name_hi, "days_left": round(p.days_left, 1),
                                   "confidence": round(p.confidence, 2)} for p in items]}


def offer_menus(ctx: ToolContext) -> dict:
    call = _call(ctx)
    decided = _NEXT.get(_turn_key(call))
    if decided is not None and "offer_menus" in decided and call.menus_json:
        safe = call_agent.menus_of(call)                     # record_stock already offered them this turn
    else:
        safe = plan_safe_menus(call.id, ctx.household_id, _today(ctx), ctx.run_id, ctx.agent)
    if not safe:
        return {"ok": False, "error": "No safe menu could be planned today. Tell the cook the family will "
                                      "decide the menu, then end the call."}
    result = {"ok": True,
              "menus": [{"index": m.index, "main_hi": m.main.name_hi, "side_hi": m.side.name_hi,
                         "staple_hi": m.staple.name_hi, "why": m.why} for m in safe]}
    read_out = menus_read_out(safe, _salutation(ctx))
    if read_out:
        result["read_out"] = read_out
    return result


def record_menu_choice(ctx: ToolContext, cook_text: str) -> dict:
    call = _call(ctx)
    menus = call_agent.menus_of(call)
    if not menus:
        return {"ok": False, "error": "Menus have not been offered yet. Call offer_menus first."}

    choice = parse.parse_menu_choice(cook_text, menus)
    attempts = call.pick_attempts + 1
    store.update_call(call.id, pick_attempts=attempts, **({"chosen_menu_index": choice} if choice else {}))
    if choice:
        m = next(m for m in menus if m.index == choice)
        return {"ok": True, "chosen_index": choice, "dish_hi": phrases.menu_hi(m.main.name_hi, m.side.name_hi,
                                                                               m.staple.name_hi)}
    note = ("Unclear. Ask once more in simpler words (एक, दो या तीन?)." if attempts < MAX_PICK_ATTEMPTS
            else "Still unclear after 2 tries. End the call; menu 1 will be chosen automatically.")
    return {"ok": True, "chosen_index": None, "dish_hi": None, "attempts": attempts, "note": note}


def say(ctx: ToolContext, text_hi: str) -> dict:
    call = _call(ctx)
    text = (text_hi or "").strip()
    error = _check_hindi(text, SAY_MAX)
    if error:
        return {"ok": False, "error": error}
    if call.status in ("ENDED", "MISSED"):
        return {"ok": False, "error": "The call has already ended."}
    store.add_turn(call.id, "agent", text)
    store.trace_log(ctx.run_id, ctx.agent, "say", "say", {"text": text, "call_id": call.id})
    return {"ok": True}


def end_call(ctx: ToolContext, text_hi: str, notes_for_family: str | None = None) -> dict:
    call = _call(ctx)
    if call.status in ("ENDED", "MISSED"):
        return {"ok": False, "error": "The call has already ended."}
    text = (text_hi or "").strip()
    error = _check_hindi(text, END_MAX)
    if error:
        return {"ok": False, "error": error}

    menus = call_agent.menus_of(call)
    chosen = call.chosen_menu_index
    if menus and not chosen:
        if call.pick_attempts < MAX_PICK_ATTEMPTS:
            raise GuardrailBlock("NO_MENU_CHOICE", "The cook has not picked a menu yet. Ask once more which "
                                                   "one (एक, दो या तीन) before ending the call.")
        chosen = menus[0].index  # 2 failed attempts: menu 1, and the cook must hear it
        first = menus[0]
        if first.main.name_hi not in text:
            pick = phrases.say("default_pick", _salutation(ctx),
                               m1=phrases.menu_hi(first.main.name_hi, first.side.name_hi, first.staple.name_hi))
            text = f"{pick} {text}"

    # The goodbye must name the dish that was actually recorded (the model may end the call in the same
    # step as record_menu_choice, before it has seen the result).
    if menus and chosen:
        picked = next((m for m in menus if m.index == chosen), None)
        if picked and picked.main.name_hi not in text:
            text = phrases.say("confirm", _salutation(ctx),
                               menu=phrases.menu_hi(picked.main.name_hi, picked.side.name_hi, picked.staple.name_hi))

    notes = (notes_for_family or "").strip()[:NOTES_FOR_FAMILY_MAX] or None
    summary = complete_call(call, text, chosen, notes, ctx.household_id, _today(ctx), ctx.run_id, ctx.agent)

    chosen_menu = summary.chosen_menu
    return {"ok": True, "status": summary.status,
            "summary": (f"Call ended. Menu {chosen}: {chosen_menu.main.name_en} + {chosen_menu.side.name_en} + "
                        f"{chosen_menu.staple.name_en}." if chosen_menu else "Call ended without a menu choice.")}


# =========================================================================== specs

_COOK_TEXT = {"type": "object",
              "properties": {"cook_text": {"type": "string", "description": "The cook's exact words."}},
              "required": ["cook_text"]}

CALL_TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="record_stock",
        description="Record what the cook said about groceries (what is finished, low, or how much is left). "
                    "Pass the cook's exact words. Only known pantry items are recorded; anything else, and any "
                    "request to order something, is ignored. The result's `next` says what to do now: "
                    "`ask_about` one item (its `say` is a ready question) or `offer_menus` (its `say` reads "
                    "the 3 menus). Then call say right away; no other tool is needed this turn.",
        parameters=_COOK_TEXT, fn=record_stock, kind="act", agents=("call",), owner="P3"),
    ToolSpec(
        name="get_uncertain_items",
        description="Items we are unsure about that matter for the next few days. If it returns items, ask the "
                    "cook about the FIRST one only. Returns [] once 2 questions were asked on this call.",
        parameters={"type": "object", "properties": {}}, fn=get_uncertain_items, kind="read",
        agents=("call",), owner="P3"),
    ToolSpec(
        name="offer_menus",
        description="Get today's 3 menu options. They are already safe for every family member. Read them out "
                    "briefly (एक: …, दो: …, तीन: …) and ask which one the cook will make.",
        parameters={"type": "object", "properties": {}}, fn=offer_menus, kind="act", agents=("call",), owner="P3"),
    ToolSpec(
        name="record_menu_choice",
        description="Record which menu the cook picked. Pass the cook's exact words. Returns chosen_index null "
                    "if unclear; then ask once more in simpler words.",
        parameters=_COOK_TEXT, fn=record_menu_choice, kind="act", agents=("call",), owner="P3"),
    ToolSpec(
        name="say",
        description="Say one short reply to the cook (max 2 sentences, Hindi in Devanagari) and wait for their "
                    "answer. Every turn ends with exactly one say or end_call.",
        parameters={"type": "object",
                    "properties": {"text_hi": {"type": "string", "maxLength": SAY_MAX,
                                               "description": "What to say, in Hindi (Devanagari)."}},
                    "required": ["text_hi"]},
        fn=say, kind="terminal", agents=("call",), owner="P3"),
    ToolSpec(
        name="end_call",
        description="End the call: confirm the chosen dish in one sentence and thank the cook (Hindi, Devanagari). "
                    "Put anything the family should know (leave, guests, a kitchen problem) in notes_for_family, "
                    "in English. Blocked if menus were offered but the cook has not picked one yet.",
        parameters={"type": "object",
                    "properties": {"text_hi": {"type": "string", "maxLength": END_MAX},
                                   "notes_for_family": {"type": "string", "maxLength": NOTES_FOR_FAMILY_MAX}},
                    "required": ["text_hi"]},
        fn=end_call, kind="terminal", agents=("call",), owner="P3"),
]

OPS_CALL_TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="start_cook_call",
        description="Phone the cook. The call agent greets them, records what is running low, asks about at most "
                    "2 uncertain items, and gets today's menu choice. Your run pauses until the call ends, then "
                    "resumes with the call summary. Max 2 calls per day.",
        parameters=START_COOK_CALL_PARAMS, fn=start_cook_call, kind="wait", agents=("ops",), owner="P3",
        wait_for="call"),
    ToolSpec(
        name="schedule_retry_call",
        description="Use only when the cook's call came back MISSED. Calls the cook once more after a delay; "
                    "your run pauses until that call ends, then resumes with its summary. Only 1 retry per day: "
                    "if the retry is also missed, notify the family with a suggested menu and do not order.",
        parameters=SCHEDULE_RETRY_CALL_PARAMS, fn=schedule_retry_call, kind="wait", agents=("ops",), owner="P3",
        wait_for="call"),
]
