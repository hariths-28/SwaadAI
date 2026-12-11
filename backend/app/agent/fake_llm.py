"""Mock LLM for LLM_PROVIDER=mock: offline demo and deterministic tests (PRD A13). Owner: P2.

A small rule-based "policy" that reads the conversation so far (the tool results already in `messages`)
and decides the next tool call, exactly like the real model would. No network, no randomness.

Ops path:  get_household -> get_pantry_status -> get_budget_status -> start_cook_call
           -> (MISSED: schedule_retry_call once, then notify_family + finish)
           -> build_reorder -> evaluate_order -> place_order | request_family_approval
           -> (approved: place_order, rejected: notify_family) -> finish
Call path: say greeting -> record_stock -> get_uncertain_items (ask, max 2) -> offer_menus -> say menus -> record_menu_choice -> end_call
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
_NEGATIVE = ("mat ", "nahi", "na lena", "don't", "dont", "no ", "avoid", "बंद", "मत")


def _preference(comment: str | None) -> str | None:
    """item_id when a family comment says not to buy/use an item ('is hafte paneer mat lena')."""
    text = (comment or "").lower() + " "
    if not any(w in text for w in _NEGATIVE):
        return None
    try:
        from app.call.cook_persona import _item_words
        for item_id, words in _item_words().items():
            if any(w in text for w in words):
                return item_id
    except Exception:
        pass
    return None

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
        told = " The family was notified." if done("notify_family") else ""
        return _reply("", "finish", {"summary_en": f"The cook could not be reached, so no order was placed.{told}"})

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

    names = [n for n, _, _ in hist]
    adjusted_after_eval = ("adjust_order" in names and "evaluate_order" in names
                           and len(names) - 1 - names[::-1].index("adjust_order")
                           > len(names) - 1 - names[::-1].index("evaluate_order"))
    if has("evaluate_order") and (not done("evaluate_order") or adjusted_after_eval):
        return _reply("Checking the draft against limits and budget.", "evaluate_order", {"draft_id": draft_id})

    ev = (_last(hist, "evaluate_order") or ({}, {}))[1]
    action, reason, total = ev.get("action"), ev.get("reason_code"), ev.get("total_inr", 0)

    # Out of stock (U8): look up a substitute for each missing item, swap it into the draft, check again.
    if reason == "OUT_OF_STOCK" and has("find_substitute") and has("adjust_order"):
        missing = [i for i in ev.get("out_of_stock_item_ids") or [] if isinstance(i, str)]
        looked_up = {a.get("item_id") for n, a, _ in hist if n == "find_substitute"}
        todo = [i for i in missing if i not in looked_up]
        if todo:
            return _reply(f"{todo[0]} is out of stock. Looking for a substitute.", "find_substitute",
                          {"item_id": todo[0]})
        if missing and _count(hist, "adjust_order") < 2:
            subs = {a.get("item_id"): (r.get("substitutes") or []) for n, a, r in hist if n == "find_substitute"}
            in_draft = {line.get("item_id") for line in draft.get("lines") or []}
            add = []
            for item_id in missing:
                pick = next((s for s in subs.get(item_id, []) if s.get("item_id") not in in_draft), None)
                if pick:
                    add.append({"item_id": pick["item_id"], "qty_packs": 1})
                    in_draft.add(pick["item_id"])
            return _reply("Swapping the out-of-stock items for substitutes.", "adjust_order",
                          {"draft_id": draft_id, "remove_item_ids": missing, **({"add": add} if add else {})})
    placed = _last(hist, "place_order")
    asked = _last(hist, "request_family_approval")

    if asked:                                            # family answered
        answer = asked[1]
        pref = _preference(answer.get("comment"))
        if pref and has("propose_rule") and not done("propose_rule"):
            return _reply("The family stated a preference. Proposing a rule for them to accept.", "propose_rule",
                          {"type": "exclude_ingredient", "value": pref, "reason": str(answer.get("comment"))[:190]})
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
                       "message": f"Pantry is running low. {ev.get('reason_text') or reason} "
                                  f"Approve the ₹{total:.0f} order?"})
    if has("notify_family") and not done("notify_family") and action != "none":
        return _reply("This cannot be fixed automatically. Telling the family.", "notify_family",
                      {"message": f"Order not placed: {ev.get('reason_text', reason)}", "kind": "warning"})
    return _reply("", "finish", {"summary_en": ev.get("reason_text") or "Nothing to order today."})


# ---------------------------------------------------------------- Call policy
_LEAVE_WORDS = ("nahi aaungi", "nahin aaungi", "nahi aaunga", "chhutti", "chutti", "leave", "bimar", "guest", "mehmaan")


def _cook_note(messages: list[dict]) -> str | None:
    """Something the family should know (leave, guests...) from what the cook said, as the real prompt asks."""
    for m in messages:
        if m.get("role") == "tool":
            try:
                said = json.loads(m.get("content") or "{}").get("cook_said")
            except (json.JSONDecodeError, AttributeError):
                continue
            if said and any(w in said.lower() for w in _LEAVE_WORDS):
                return f"The cook said: {said}"[:200]
    return None


def _end(messages) -> LLMReply:
    args = {"text_hi": "ठीक है दीदी, धन्यवाद!"}
    note = _cook_note(messages)
    if note:
        args["notes_for_family"] = note
    return _reply("", "end_call", args)


def _call(hist, messages, available: set[str]) -> LLMReply:
    """Follows the real Call prompt: greet -> record_stock -> get_uncertain_items (ask, max 2) ->
    offer_menus -> read menus -> record_menu_choice -> end_call."""
    def done(n): return _count(hist, n) > 0

    # Is the cook's reply to the last `say` the newest message? (resume payload {"cook_said": ...})
    cook_said = None
    if messages and messages[-1].get("role") == "tool":
        try:
            p = json.loads(messages[-1].get("content") or "{}")
            cook_said = p.get("cook_said") if isinstance(p, dict) else None
        except json.JSONDecodeError:
            pass
    last = hist[-1] if hist else None

    if not hist:
        return _reply("", "say", {"text_hi": "नमस्ते दीदी! आज घर में कौन सा सामान कम है?"})

    if cook_said is not None:
        if done("offer_menus") and "record_menu_choice" in available:
            return _reply("", "record_menu_choice", {"cook_text": cook_said})
        if "record_stock" in available:
            return _reply("", "record_stock", {"cook_text": cook_said})
        return _end(messages)

    name, _, res = last
    if name == "record_stock" and "get_uncertain_items" in available:
        return _reply("", "get_uncertain_items", {})
    if name == "get_uncertain_items":
        items = res.get("items") or []
        if items:
            return _reply("", "say", {"text_hi": f"{items[0].get('name_hi', 'सामान')} कितना बचा है दीदी?"})
        if "offer_menus" in available:
            return _reply("", "offer_menus", {})
    if name == "record_stock" and "offer_menus" in available:
        return _reply("", "offer_menus", {})
    if name == "offer_menus":
        menus = res.get("menus") or []
        lines = " ".join(f"{m['index']}. {m.get('main_hi', '')}" for m in menus[:3])
        return _reply("", "say", {"text_hi": f"आज के लिए ये विकल्प हैं: {lines}। कौन सा बनाएँगी?"})
    if name == "record_menu_choice" and res.get("chosen_index") is None and _count(hist, "record_menu_choice") < 2:
        return _reply("", "say", {"text_hi": "माफ़ कीजिए, पहला, दूसरा या तीसरा बोलिए?"})
    return _end(messages)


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
