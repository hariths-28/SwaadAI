"""Deterministic call flow for when the Call agent's LLM fails or is too slow (U6, PRD 11.3, 16.3).

call_agent switches a call to this script when the agent errors, produces no reply, or takes longer
than agent_turn_timeout_s() (12 s). From then on every cook turn on that call is handled here, with no
LLM at all (parse_stock still tries the LLM first, then falls back to keywords):

    greet  ->  record stock  ->  at most 1 clarifying question  ->  3 safe menus  ->  pick  ->  close

It uses the same steps as the Call agent's tools (call_tools.save_stock, uncertain_items, plan_safe_menus,
complete_call), so the pantry, the rule re-check, the meal history and the hand-back to the Ops agent
behave exactly the same. A call keeps whatever the agent already did: reported stock, questions asked
and menus offered carry over. The trace shows `fallback` once when the script takes over, and every
scripted line as `say` with detail.fallback = true.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

from app.call import call_agent, call_tools, parse, phrases, store
from app.db import repo

MAX_QUESTIONS = 1        # the script asks at most one clarifying question (the agent may have asked some)
MAX_PICK_ATTEMPTS = 2    # same rule as end_call: after 2 unclear answers, menu 1 is chosen and said aloud


def take_over(call_id: int, reason: str) -> None:
    """Hand this call to the script for the rest of the conversation. Safe to call twice."""
    call = store.get_call(call_id)
    if call.fallback:
        return
    store.update_call(call_id, fallback=True)
    store.trace_log(_run_id(call), "call", "fallback", "take_over", {"call_id": call_id, "reason": reason})


def greet(call_id: int) -> None:
    """The first line of the call, from the template."""
    call = store.get_call(call_id)
    salutation = _salutation(call)
    meta = repo.get_items_meta()
    focus_hi = [meta[i]["name_hi"] for i in call.focus_items if i in meta]
    text = (phrases.say("greet_focus", salutation, items_hi=" और ".join(focus_hi)) if focus_hi
            else phrases.say("greet", salutation))
    _say(call, text)


def handle(call_id: int, cook_text: str) -> None:
    """Answer one cook turn (already saved by call_agent.handle_turn): add the next line, or end the call."""
    call = store.get_call(call_id)
    if call.status != "IN_PROGRESS":
        return
    salutation = _salutation(call)
    menus = call_agent.menus_of(call)

    if call.chosen_menu_index:                       # the agent got the pick but failed before ending
        _close(call, call.chosen_menu_index, salutation)
        return

    if menus:                                        # waiting for the cook to pick a menu
        choice = parse.parse_menu_choice(cook_text, menus)
        attempts = call.pick_attempts + 1
        store.update_call(call.id, pick_attempts=attempts)
        if choice:
            _close(store.get_call(call.id), choice, salutation)
        elif attempts < MAX_PICK_ATTEMPTS:
            _say(call, f"{phrases.say('repeat', salutation)} एक, दो या तीन?")
        else:
            _close(store.get_call(call.id), menus[0].index, salutation, default_pick=True)
        return

    # Stock stage: record what was said, maybe ask one question, then offer menus.
    hid, today = call.household_id, call.date
    call_tools.save_stock(call, cook_text, hid, today)
    call = store.get_call(call.id)
    if call.questions_asked < MAX_QUESTIONS:
        items = call_tools.uncertain_items(call, hid, today, max_q=1)
        if items:
            store.update_call(call.id, questions_asked=call.questions_asked + 1)
            _say(call, phrases.say("ask_item", salutation, item_hi=items[0].name_hi))
            return

    menus = call_tools.plan_safe_menus(call.id, hid, today, _run_id(call), "call")
    if not menus:                                    # nothing safe to offer: the family decides
        _close(call, None, salutation)
        return
    _say(call, f"{phrases.say('got_it', salutation)} {_read_out(menus, salutation)}")


# --------------------------------------------------------------------------- helpers

def _run_id(call) -> int | None:
    return call.call_run_id or call.root_run_id


def _salutation(call) -> str:
    return repo.get_household(call.household_id).get("cook_salutation", "didi")


def _say(call, text: str) -> None:
    store.add_turn(call.id, "agent", text)
    store.trace_log(_run_id(call), "call", "say", "fallback", {"text": text, "call_id": call.id, "fallback": True})


def _read_out(menus, salutation: str) -> str:
    full = call_tools.menus_read_out(menus, salutation)
    if full:
        return full
    numbers = ["एक", "दो", "तीन"]
    options = " ".join(f"{numbers[i]}: {phrases.menu_hi(m.main.name_hi, m.side.name_hi, m.staple.name_hi)}।"
                       for i, m in enumerate(menus))
    ask = "कौन सा बनाएँगे?" if salutation == "bhaiya" else "कौन सा बनाएँगी?"
    return f"आज के लिए ये विकल्प हैं। {options} {ask}"


def _close(call, chosen: int | None, salutation: str, default_pick: bool = False) -> None:
    menus = {m.index: m for m in call_agent.menus_of(call)}
    menu = menus.get(chosen)
    if menu is None:
        text = phrases.say("bye", salutation)
    else:
        name = phrases.menu_hi(menu.main.name_hi, menu.side.name_hi, menu.staple.name_hi)
        text = phrases.say("confirm", salutation, menu=name)
        if default_pick:
            text = f"{phrases.say('default_pick', salutation, m1=name)} {text}"
    call_tools.complete_call(call, text, chosen if menu else None, None, call.household_id, call.date,
                             _run_id(call), "call")
