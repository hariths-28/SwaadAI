"""Runs the cook conversation (PRD 9.2, 11.3, 12.2).

def create_call(root_run_id, focus_item_ids, note_for_cook, today) -> int   # call row (RINGING)
def answer(call_id) -> TurnResponse                                         # starts the Call run, returns greeting
def handle_turn(call_id, text) -> TurnResponse                              # resumes with the cook's words
def mark_missed(call_id) -> None                                            # MISSED CallSummary -> on_call_finished

The Call agent runs SYNCHRONOUSLY inside the HTTP request (usually 2-5 s). If it produces no reply
(LLM error, step limit), the cook still hears something: the greeting template on answer, or
"माफ़ कीजिए, एक बार फिर से बोलिए?" on a turn, logged as `fallback`. The full fallback script is Thursday.

P2's engine (agent.loop, agent.ops_agent) is imported inside functions, because P2's modules import
ours (registry -> call_tools -> this file) and a top-level import would be circular.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

from app.call import phrases, prompts, store
from app.call.models import Call
from app.call.store import CallNotFound, CallStateError  # re-exported for call_routes
from app.contracts import CallSummary, Menu, StockReport, ToolContext, TurnResponse
from app.db import repo

MAX_CALLS_PER_DAY = 2
COOK_TEXT_MAX = 500


# --------------------------------------------------------------------------- create / answer / turn

def create_call(root_run_id: int, focus_item_ids: list[str], note_for_cook: str | None, today: str) -> int:
    attempt = min(store.count_calls_on(today) + 1, MAX_CALLS_PER_DAY)
    call = store.create_call(root_run_id=root_run_id, date=today, status="RINGING", attempt=attempt,
                             focus_items=list(focus_item_ids), note_for_cook=note_for_cook)
    return call.id


def answer(call_id: int) -> TurnResponse:
    call = store.get_call(call_id)
    if call.status != "RINGING":
        raise CallStateError(f"call {call_id} is {call.status}, not RINGING")

    household = repo.get_household(call.household_id)
    salutation = household.get("cook_salutation", "didi")
    meta = repo.get_items_meta()
    focus_hi = [meta[i]["name_hi"] for i in call.focus_items if i in meta]
    system_prompt = prompts.build_call_system_prompt(household.get("cook_name", ""),
                                                     phrases.salutation_hi(salutation),
                                                     focus_hi, call.note_for_cook)
    store.update_call(call_id, status="IN_PROGRESS", started_at=store.now_iso())

    from app.agent import loop  # P2

    # run_id is filled in by start_run once the agent_run row exists.
    ctx = ToolContext(run_id=0, root_run_id=call.root_run_id or 0, agent="call",
                      household_id=call.household_id, today=call.date, call_id=call_id)
    run_id = loop.start_run("call", system_prompt, prompts.CALL_FIRST_MESSAGE, ctx,
                            parent_run_id=call.root_run_id)
    store.update_call(call_id, call_run_id=run_id)
    try:
        loop.run_agent(run_id)
    except Exception as e:
        store.trace_log(run_id, "call", "error", "call_agent", {"error": str(e)})

    fallback = (phrases.say("greet_focus", salutation, items_hi=" और ".join(focus_hi)) if focus_hi
                else phrases.say("greet", salutation))
    return _turn_response(call_id, transcript=None, agent_turns_before=0, fallback_text=fallback)


def handle_turn(call_id: int, text: str) -> TurnResponse:
    call = store.get_call(call_id)
    if call.status != "IN_PROGRESS" or not call.call_run_id:
        raise CallStateError(f"call {call_id} is {call.status}; answer it first" if call.status == "RINGING"
                             else f"call {call_id} is {call.status}")

    text = (text or "").strip()[:COOK_TEXT_MAX]
    store.add_turn(call_id, "cook", text)
    store.trace_log(call.call_run_id, "call", "heard", None, {"text": text, "call_id": call_id})
    before = store.count_turns(call_id, "agent")

    from app.agent import loop  # P2

    try:
        loop.resume_agent(call.call_run_id, {"cook_said": text}, background=False)
    except Exception as e:
        store.trace_log(call.call_run_id, "call", "error", "call_agent", {"error": str(e)})

    salutation = repo.get_household(call.household_id).get("cook_salutation", "didi")
    return _turn_response(call_id, transcript=text, agent_turns_before=before,
                          fallback_text=phrases.say("repeat", salutation))


def mark_missed(call_id: int) -> None:
    call = store.get_call(call_id)
    if call.status != "RINGING":
        raise CallStateError(f"call {call_id} is {call.status}, not RINGING")
    store.update_call(call_id, status="MISSED", ended_at=store.now_iso())
    notify_ops(build_summary(call_id, "MISSED"), log_run_id=call.root_run_id, log_agent="ops")


# --------------------------------------------------------------------------- summary + hand-back

def menus_of(call: Call) -> list[Menu]:
    return [Menu.model_validate(m) for m in (call.menus_json or [])]


def build_summary(call_id: int, status: str) -> CallSummary:
    call = store.get_call(call_id)
    menus = {m.index: m for m in menus_of(call)}
    return CallSummary(
        call_id=call_id,
        status=status,
        stock_reports=[StockReport.model_validate(r) for r in call.stock_reports_json],
        questions_asked=call.questions_asked,
        chosen_menu_index=call.chosen_menu_index,
        chosen_menu=menus.get(call.chosen_menu_index),
        notes_for_family=call.notes_for_family,
        turns=store.count_turns(call_id, "cook"),
    )


def notify_ops(summary: CallSummary, log_run_id: int | None, log_agent: str) -> None:
    """Hand the result back to the waiting Ops run (PRD 11.3). A failure here is logged, not raised:
    the cook's side of the call is already over."""
    from app.agent import ops_agent  # P2

    try:
        ops_agent.on_call_finished(summary)
    except Exception as e:
        store.trace_log(log_run_id, log_agent, "error", "on_call_finished", {"error": str(e)})


# --------------------------------------------------------------------------- views for routes

def phase_of(call: Call) -> str:
    if call.status in ("ENDED", "MISSED"):
        return "ended"
    if call.chosen_menu_index:
        return "closing"
    if call.menus_json:
        return "menus"
    if call.questions_asked:
        return "clarify"
    if store.count_turns(call.id, "cook"):
        return "stock"
    return "greeting"


def _turn_response(call_id: int, transcript: str | None, agent_turns_before: int,
                   fallback_text: str) -> TurnResponse:
    agent_turns = [t for t in store.get_turns(call_id) if t.speaker == "agent"]
    call = store.get_call(call_id)
    if len(agent_turns) <= agent_turns_before:
        turn = store.add_turn(call_id, "agent", fallback_text)
        store.trace_log(call.call_run_id or call.root_run_id, "call", "fallback", "no_reply",
                        {"text": fallback_text, "reason": "the call agent produced no reply"})
        agent_turns.append(turn)
    latest = agent_turns[-1]
    menus = menus_of(call)
    return TurnResponse(
        call_id=call_id,
        transcript=transcript,
        reply_text=latest.text,
        reply_audio_url=latest.audio_url,
        menus=menus or None,
        chosen_menu_index=call.chosen_menu_index,
        phase=phase_of(call),
        done=call.status in ("ENDED", "MISSED"),
    )


def current_call_view() -> dict | None:
    """GET /api/call/current: the most recent call, or None."""
    call = store.latest_call()
    if call is None:
        return None
    household = repo.get_household(call.household_id)
    return {"call_id": call.id, "status": call.status, "cook_name": household.get("cook_name"),
            "salutation": household.get("cook_salutation", "didi")}


def call_view(call_id: int) -> dict:
    """GET /api/call/{call_id}."""
    call = store.get_call(call_id)
    return {
        "id": call.id,
        "status": call.status,
        "turns": [{"speaker": t.speaker, "text": t.text, "created_at": t.created_at}
                  for t in store.get_turns(call_id)],
        "menus": [m.model_dump() for m in menus_of(call)],
        "chosen_menu_index": call.chosen_menu_index,
    }


__all__ = ["create_call", "answer", "handle_turn", "mark_missed", "build_summary", "notify_ops",
           "menus_of", "phase_of", "current_call_view", "call_view", "CallNotFound", "CallStateError"]
