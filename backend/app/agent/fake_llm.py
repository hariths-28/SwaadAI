"""Mock LLM for LLM_PROVIDER=mock: offline demo and deterministic tests (PRD A13). Owner: P2.

A small rule-based "policy" that reads the conversation so far (the tool results already in `messages`)
and decides the next tool call, exactly like the real model would. No network, no randomness.

Ops path:  get_household -> get_pantry_status -> get_budget_status -> start_cook_call
           -> (MISSED: schedule_retry_call once, then notify_family + finish)
           -> build_reorder -> evaluate_order -> place_order | request_family_approval
           -> (approved: place_order, rejected: notify_family) -> finish
Call path: say greeting -> record_stock -> offer_menus -> say menus -> record_menu_choice -> end_call
Tools that don't exist in the registry yet are skipped, so the mock works with whatever is built.
"""
import json
import uuid

from app.contracts import LLMReply, ToolCall


# ---------------------------------------------------------------- helpers
def _history(messages: list[dict]) -> list[tuple[str, dict, dict]]:
    """[(tool_name, args, result)] in order, matching tool results to the assistant call that made them."""
    calls: dict[str, tuple[str, dict]] = {}
    out = []
    for m in messages:
        if m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                try:
                    args = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                calls[tc["id"]] = (tc["function"]["name"], args)
        elif m.get("role") == "tool" and m.get("tool_call_id") in calls:
            name, args = calls[m["tool_call_id"]]
            try:
                res = json.loads(m.get("content") or "{}")
            except json.JSONDecodeError:
                res = {}
            out.append((name, args, res if isinstance(res, dict) else {"result": res}))
    return out


def _last(hist, name):
    for n, a, r in reversed(hist):
        if n == name:
            return a, r
    return None


def _count(hist, name) -> int:
    return sum(1 for n, _, _ in hist if n == name)


def _reply(text: str, name: str, args: dict) -> LLMReply:
    cid = f"mock_{uuid.uuid4().hex[:8]}"
    call = ToolCall(id=cid, name=name, args=args)
    raw = {"role": "assistant", "content": text,
           "tool_calls": [{"id": cid, "type": "function",
                           "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}]}
    return LLMReply(text=text, tool_calls=[call], raw_message=raw,
                    usage={"total_tokens": 0}, latency_ms=1)


def _text_only(text: str) -> LLMReply:
    return LLMReply(text=text, tool_calls=[], raw_message={"role": "assistant", "content": text},
                    usage={"total_tokens": 0}, latency_ms=1)


# ---------------------------------------------------------------- Ops policy
def _ops(hist, available: set[str]) -> LLMReply:
    def has(n): return n in available
    def done(n): return _count(hist, n) > 0

    if has("get_household") and not done("get_household"):
        return _reply("Checking who we are cooking for.", "get_household", {})
    if has("get_pantry_status") and not done("get_pantry_status"):
        return _reply("Looking at the pantry.", "get_pantry_status", {})
    if has("get_budget_status") and not done("get_budget_status"):
        return _reply("Checking this week's budget.", "get_budget_status", {})

    if has("start_cook_call") and not done("start_cook_call"):
        _, pantry = _last(hist, "get_pantry_status") or ({}, {})
        items = sorted(pantry.get("items", []), key=lambda i: i.get("days_left", 99))
        focus = [i["item_id"] for i in items[:3] if "item_id" in i]
        return _reply("Asking the cook about the items running lowest.", "start_cook_call",
                      {"focus_item_ids": focus})

    # --- the call result (first call, or the retry)
    call_res = None
    for n in ("schedule_retry_call", "start_cook_call"):
        got = _last(hist, n)
        if got:
            call_res = got[1]
            break
    missed = bool(call_res) and call_res.get("status") == "MISSED"
    if missed:
        if has("schedule_retry_call") and not done("schedule_retry_call"):
            return _reply("The cook did not pick up. One retry in a few minutes.", "schedule_retry_call",
                          {"after_minutes": 30})
        if has("notify_family") and not done("notify_family"):
            return _reply("Cook unreachable twice. Telling the family; no order today.", "notify_family",
                          {"message": "The cook could not be reached today, so no order was placed. "
                                      "Please check the pantry and menu with her.", "kind": "warning"})
        return _reply("", "finish", {"summary_en": "The cook did not answer after one retry. "
                                                  "The family was notified and no order was placed."})

    # cook said something the family should know
    if (call_res and call_res.get("notes_for_family") and has("notify_family")
            and not done("notify_family")):
        return _reply("The cook left a note for the family.", "notify_family",
                      {"message": str(call_res["notes_for_family"])[:380], "kind": "info"})

    if has("build_reorder") and not done("build_reorder"):
        return _reply("Working out what to reorder.", "build_reorder", {})

    got = _last(hist, "build_reorder")
    draft = (got[1] if got else {}) or {}
    draft_id = draft.get("draft_id")
    if got and (not draft.get("ok", True) or draft_id is None or not draft.get("lines")):
        return _reply("", "finish", {"summary_en": "Nothing needed to be ordered today."})

    if has("evaluate_order") and not done("evaluate_order"):
        return _reply("Checking the draft against limits and budget.", "evaluate_order", {"draft_id": draft_id})

    ev = (_last(hist, "evaluate_order") or ({}, {}))[1]
    action, reason, total = ev.get("action"), ev.get("reason_code"), ev.get("total_inr", 0)
    placed = _last(hist, "place_order")
    asked = _last(hist, "request_family_approval")

    if asked:                                            # family answered
        answer = asked[1]
        if answer.get("approved") and not placed:
            return _reply("The family approved. Placing the order.", "place_order", {"draft_id": draft_id})
        if not answer.get("approved") and has("notify_family") and not done("notify_family"):
            why = answer.get("comment") or "no reason given"
            return _reply("The family said no. Not ordering.", "notify_family",
                          {"message": f"Order of ₹{total:.0f} was not placed ({why}).", "kind": "info"})
        if not answer.get("approved"):
            return _reply("", "finish", {"summary_en": f"The family rejected the ₹{total:.0f} order "
                                                      f"({answer.get('comment') or 'no response'}). Nothing ordered."})
    if placed:
        r = placed[1]
        if r.get("ok"):
            return _reply("", "finish", {"summary_en": f"Order placed for ₹{r.get('total_inr', total):.0f}."})
        return _reply("", "finish", {"summary_en": f"The order could not be placed: {r.get('reason', r.get('error'))}"})

    if action == "auto" and has("place_order"):
        return _reply("Within limits. Placing the order.", "place_order", {"draft_id": draft_id})
    if action == "ask_family" and reason in ("OVER_LIMIT", "LOW_CONFIDENCE") and has("request_family_approval"):
        return _reply("Needs the family's approval.", "request_family_approval",
                      {"draft_id": draft_id,
                       "message": f"Pantry is running low. Order of ₹{total:.0f} needs your OK ({reason})."})
    if has("notify_family") and not done("notify_family") and action != "none":
        return _reply("This cannot be fixed automatically. Telling the family.", "notify_family",
                      {"message": f"Order not placed: {ev.get('reason_text', reason)}", "kind": "warning"})
    return _reply("", "finish", {"summary_en": ev.get("reason_text") or "Nothing to order today."})


# ---------------------------------------------------------------- Call policy
def _call(hist, messages, available: set[str]) -> LLMReply:
    def done(n): return _count(hist, n) > 0

    cook_said = None
    for m in reversed(messages):                         # latest resume payload from the cook
        if m.get("role") == "tool":
            try:
                p = json.loads(m.get("content") or "{}")
            except json.JSONDecodeError:
                continue
            if isinstance(p, dict) and "cook_said" in p:
                cook_said = p["cook_said"]
                break

    spoke = _count(hist, "say")
    if spoke == 0:
        return _reply("", "say", {"text_hi": "नमस्ते! आज घर में कौन सा सामान कम है?"})
    if "record_stock" in available and not done("record_stock") and cook_said:
        return _reply("", "record_stock", {"cook_text": cook_said})
    if "offer_menus" in available and not done("offer_menus"):
        return _reply("", "offer_menus", {})
    menus = (_last(hist, "offer_menus") or ({}, {}))[1].get("menus", [])
    if menus and spoke == 1:
        lines = " ".join(f"{m['index']}. {m.get('main_hi', '')}" for m in menus[:3])
        return _reply("", "say", {"text_hi": f"आज के लिए ये विकल्प हैं: {lines}। कौन सा बनाएँगी?"})
    if "record_menu_choice" in available and not done("record_menu_choice") and cook_said:
        return _reply("", "record_menu_choice", {"cook_text": cook_said})
    return _reply("", "end_call", {"text_hi": "ठीक है दीदी, धन्यवाद!"})


# ---------------------------------------------------------------- public API
def chat_with_tools(messages: list[dict], tools: list[dict], model: str | None = None,
                    temperature: float = 0.2) -> LLMReply:
    available = {t["function"]["name"] for t in tools}
    hist = _history(messages)
    if "say" in available and "end_call" in available:
        return _call(hist, messages, available)
    if "finish" in available:
        return _ops(hist, available)
    return _text_only("Nothing to do.")


def chat_json(prompt: str, schema_hint: str, model: str | None = None) -> dict:
    """Offline stand-in for the JSON helper. Callers (P3's parse.py) must keep a rule-based fallback."""
    raise ValueError("mock LLM has no free-form JSON answers; use the rule-based fallback")
