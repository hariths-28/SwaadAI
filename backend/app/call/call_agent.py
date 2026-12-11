"""Runs the cook conversation (PRD 9.2, 11.3, 12.2).

def create_call(root_run_id, focus_item_ids, note_for_cook, today, ring_in_s=0) -> int   # RINGING, or SCHEDULED
def answer(call_id) -> TurnResponse                                         # starts the Call run, returns greeting
def handle_turn(call_id, text) -> TurnResponse                              # resumes with the cook's words
def mark_missed(call_id) -> None                                            # MISSED CallSummary -> on_call_finished

Missed calls (U1): a call that rings for ring_timeout_s() (demo 20 s, otherwise 60 s) without an answer, or
that the cook declines, becomes MISSED and the waiting Ops run resumes with a MISSED CallSummary. A retry
(call_tools.schedule_retry_call) is created right away as SCHEDULED, so the trace and the evals runner see
its call_id, and starts RINGING after retry_delay_s() (demo 30 s). A SCHEDULED call can still be answered
or marked missed directly; that is what the evals runner does.

The Call agent runs SYNCHRONOUSLY inside the HTTP request (usually 2-5 s). If it errors, produces no
reply, or takes longer than agent_turn_timeout_s() (12 s), fallback_script.py takes over the rest of
the call (U6): greet -> stock -> 1 question -> menus -> pick -> close, with no LLM. The trace shows it.

P2's engine (agent.loop, agent.ops_agent) is imported inside functions, because P2's modules import
ours (registry -> call_tools -> this file) and a top-level import would be circular.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import logging
import threading

from app.call import phrases, prompts, store
from app.call.models import Call
from app.call.store import CallNotFound, CallStateError  # re-exported for call_routes
from app.config import settings
from app.contracts import CallSummary, Menu, StockReport, ToolContext, TurnResponse
from app.db import repo

log = logging.getLogger(__name__)

MAX_CALLS_PER_DAY = 2
COOK_TEXT_MAX = 500
ANSWERABLE = {"RINGING", "SCHEDULED"}

# Tests switch this off so no background timer outlives a test's database.
TIMERS_ENABLED = True


def ring_timeout_s() -> float:
    """How long a call rings before it counts as missed (PRD 16.3: demo 20 s)."""
    return 20.0 if settings.demo_mode else 60.0


def retry_delay_s(after_minutes: int) -> float:
    """How long until a retry rings (PRD 10.1 #9: demo 30 s)."""
    return 30.0 if settings.demo_mode else float(after_minutes) * 60


def _start_timer(delay_s: float, fn, *args) -> None:
    if not TIMERS_ENABLED:
        return
    timer = threading.Timer(delay_s, _run_safely, args=(fn, *args))
    timer.daemon = True
    timer.start()


def _run_safely(fn, *args) -> None:
    try:
        fn(*args)
    except Exception as e:  # a timer must never crash the server
        log.warning("call timer %s%s failed: %s", fn.__name__, args, e)


# --------------------------------------------------------------------------- create / answer / turn

def create_call(root_run_id: int, focus_item_ids: list[str], note_for_cook: str | None, today: str,
                ring_in_s: float = 0) -> int:
    """A call that rings now, or (ring_in_s > 0) a SCHEDULED retry that starts ringing later."""
    attempt = min(store.count_calls_on(today) + 1, MAX_CALLS_PER_DAY)
    ringing = ring_in_s <= 0
    token = store.now_precise()          # also a unique id for this call; _start_ringing sets a fresh one
    call = store.create_call(root_run_id=root_run_id, date=today, status="RINGING" if ringing else "SCHEDULED",
                             attempt=attempt, focus_items=list(focus_item_ids), note_for_cook=note_for_cook,
                             started_at=token)
    if ringing:
        _start_timer(ring_timeout_s(), _ring_timed_out, call.id, token)
    else:
        _start_timer(ring_in_s, _start_ringing, call.id)
    return call.id


def _start_ringing(call_id: int) -> None:
    token = store.now_precise()
    if store.transition_call(call_id, {"SCHEDULED"}, status="RINGING", started_at=token):
        _start_timer(ring_timeout_s(), _ring_timed_out, call_id, token)


def _ring_timed_out(call_id: int, token: str) -> None:
    # The token makes sure we only end the ring this timer started (not a newer call after a demo reset).
    if store.transition_call(call_id, {"RINGING"}, match_started_at=token, status="MISSED",
                             ended_at=store.now_iso()):
        _finish_missed(call_id, reason="no answer")


def answer(call_id: int) -> TurnResponse:
    call = store.get_call(call_id)
    if not store.transition_call(call_id, ANSWERABLE, status="IN_PROGRESS"):
        raise CallStateError(f"call {call_id} is {store.get_call(call_id).status}, not RINGING")

    household = repo.get_household(call.household_id)
    salutation = household.get("cook_salutation", "didi")
    meta = repo.get_items_meta()
    focus_hi = [meta[i]["name_hi"] for i in call.focus_items if i in meta]
    system_prompt = prompts.build_call_system_prompt(household.get("cook_name", ""),
                                                     phrases.salutation_hi(salutation),
                                                     focus_hi, call.note_for_cook)

    from app.agent import loop  # P2
    from app.call import fallback_script

    # run_id is filled in by start_run once the agent_run row exists.
    ctx = ToolContext(run_id=0, root_run_id=call.root_run_id or 0, agent="call",
                      household_id=call.household_id, today=call.date, call_id=call_id)
    try:
        run_id = loop.start_run("call", system_prompt, prompts.CALL_FIRST_MESSAGE, ctx,
                                parent_run_id=call.root_run_id)
        store.update_call(call_id, call_run_id=run_id)
        ok, reason = _run_with_timeout(loop.run_agent, run_id)
    except Exception as e:
        ok, reason = False, f"could not start the call agent: {e}"

    if not ok or store.count_turns(call_id, "agent") == 0:
        fallback_script.take_over(call_id, reason or "the call agent produced no greeting")
        fallback_script.greet(call_id)

    fallback = (phrases.say("greet_focus", salutation, items_hi=" और ".join(focus_hi)) if focus_hi
                else phrases.say("greet", salutation))
    return _turn_response(call_id, transcript=None, agent_turns_before=0, fallback_text=fallback)


def handle_turn(call_id: int, text: str) -> TurnResponse:
    call = store.get_call(call_id)
    if call.status != "IN_PROGRESS" or not (call.call_run_id or call.fallback):
        raise CallStateError(f"call {call_id} is {call.status}; answer it first" if call.status == "RINGING"
                             else f"call {call_id} is {call.status}")

    from app.call import fallback_script

    text = (text or "").strip()[:COOK_TEXT_MAX]
    store.add_turn(call_id, "cook", text)
    store.trace_log(call.call_run_id or call.root_run_id, "call", "heard", None, {"text": text, "call_id": call_id})
    before = store.count_turns(call_id, "agent")

    if not call.fallback:
        from app.agent import loop  # P2

        ok, reason = _run_with_timeout(loop.resume_agent, call.call_run_id, {"cook_said": text}, background=False)
        if not ok or store.count_turns(call_id, "agent") <= before:
            fallback_script.take_over(call_id, reason or "the call agent produced no reply")
            call = store.get_call(call_id)
    if call.fallback and store.count_turns(call_id, "agent") <= before:
        fallback_script.handle(call_id, text)

    salutation = repo.get_household(call.household_id).get("cook_salutation", "didi")
    return _turn_response(call_id, transcript=text, agent_turns_before=before,
                          fallback_text=phrases.say("repeat", salutation))


def agent_turn_timeout_s() -> float:
    """How long the cook waits for the Call agent before the fallback script answers (PRD 11.3: 12 s)."""
    return 12.0


def _run_with_timeout(fn, *args, **kwargs) -> tuple[bool, str | None]:
    """Run one Call-agent activation, but give up after agent_turn_timeout_s(). A run that is still going
    afterwards can't talk over the script: every call tool refuses once the call is in fallback mode."""
    outcome: dict = {}

    def target():
        try:
            outcome["result"] = fn(*args, **kwargs)
        except Exception as e:
            outcome["error"] = e

    limit = agent_turn_timeout_s()
    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(limit)
    if worker.is_alive():
        return False, f"the call agent took longer than {limit:.0f} s"
    if "error" in outcome:
        return False, f"call agent error: {outcome['error']}"
    if outcome.get("result") == "FAILED":
        return False, "the call agent run failed"
    return True, None


def mark_missed(call_id: int, reason: str = "no answer") -> None:
    """The cook didn't pick up (or declined). Ends the ring and resumes the waiting Ops run."""
    if not store.transition_call(call_id, ANSWERABLE, status="MISSED", ended_at=store.now_iso()):
        raise CallStateError(f"call {call_id} is {store.get_call(call_id).status}, not RINGING")
    _finish_missed(call_id, reason)


def decline(call_id: int) -> None:
    """The cook pressed Decline on the /call screen (U1)."""
    mark_missed(call_id, reason="declined by the cook")


def _finish_missed(call_id: int, reason: str) -> None:
    # The trace shows the miss when the Ops run resumes with this MISSED summary; `reason` is for logs only.
    call = store.get_call(call_id)
    log.info("call %s (attempt %s) missed: %s", call_id, call.attempt, reason)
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
            "salutation": household.get("cook_salutation", "didi"),
            "attempt": call.attempt, "max_attempts": MAX_CALLS_PER_DAY}


def call_view(call_id: int) -> dict:
    """GET /api/call/{call_id}."""
    call = store.get_call(call_id)
    return {
        "id": call.id,
        "status": call.status,
        "attempt": call.attempt,
        "max_attempts": MAX_CALLS_PER_DAY,
        "turns": [{"speaker": t.speaker, "text": t.text, "created_at": t.created_at}
                  for t in store.get_turns(call_id)],
        "menus": [m.model_dump() for m in menus_of(call)],
        "chosen_menu_index": call.chosen_menu_index,
    }


__all__ = ["create_call", "answer", "handle_turn", "mark_missed", "decline", "ring_timeout_s",
           "retry_delay_s", "build_summary", "notify_ops",
           "menus_of", "phase_of", "current_call_view", "call_view", "CallNotFound", "CallStateError"]
