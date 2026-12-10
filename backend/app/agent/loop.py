"""Agent engine: run / pause / resume (PRD 11.2). Owner: P2. Runs both the Ops and the Call agent."""
import json
import threading
import time
from dataclasses import asdict

from app import llm
from app.agent import registry, store
from app.config import settings
from app.contracts import GuardrailBlock, ToolContext

MAX_RESULT_CHARS = 4000


def _dump(res: dict) -> str:
    s = json.dumps(res, ensure_ascii=False, default=str)
    if len(s) > MAX_RESULT_CHARS:      # the full result stays in the trace; the model gets a clipped copy
        s = json.dumps({"ok": res.get("ok", True), "truncated": True, "partial": s[:MAX_RESULT_CHARS - 100]},
                       ensure_ascii=False)
    return s


def _kind(name: str) -> str:
    try:
        return registry.get(name).kind
    except KeyError:
        return "read"                  # unknown tool: _execute will answer with an error


def start_run(agent, system_prompt, goal, ctx: ToolContext, parent_run_id=None) -> int:
    root = store.load(parent_run_id)["root_run_id"] if parent_run_id else None
    run_id = store.create(agent=agent, system_prompt=system_prompt, goal=goal,
                          parent_run_id=parent_run_id, root_run_id=root, household_id=ctx.household_id)
    ctx.run_id, ctx.agent = run_id, agent
    ctx.root_run_id = root or run_id
    store.save(run_id, root_run_id=ctx.root_run_id, ctx=asdict(ctx),
               messages=[{"role": "system", "content": system_prompt},
                         {"role": "user", "content": goal}])
    store.add_event(run_id, "start", data={"agent": agent, "goal": goal})
    return run_id


def _execute(run_id, ctx, tc):
    """Run one tool call. Returns (result_dict, spec_or_None)."""
    try:
        spec = registry.get(tc.name)
        if ctx.agent not in spec.agents:
            raise KeyError(tc.name)
    except KeyError:
        res = {"ok": False, "error": f"unknown or unavailable tool: {tc.name}"}
        store.add_event(run_id, "tool_result", tc.name, res)
        return res, None
    store.add_event(run_id, "tool_call", tc.name, {"args": tc.args})
    t0 = time.time()
    try:
        res = spec.fn(ctx, **tc.args)
        if not isinstance(res, dict):
            res = {"ok": True, "result": res}
        store.add_event(run_id, "tool_result", tc.name, res, duration_ms=int((time.time() - t0) * 1000))
    except GuardrailBlock as g:
        res = {"ok": False, "blocked": True, "reason_code": g.code, "reason": g.text}
        store.add_event(run_id, "blocked", tc.name, res)
    except TypeError as e:             # wrong or missing arguments from the model
        res = {"ok": False, "error": f"Bad arguments: {e}"}
        store.add_event(run_id, "tool_result", tc.name, res)
    except Exception as e:
        res = {"ok": False, "error": str(e)}
        store.add_event(run_id, "error", tc.name, res)
    return res, spec


def run_agent(run_id: int, max_steps: int | None = None) -> str:
    """Run until the agent waits (WAITING), finishes (DONE) or fails (FAILED). Returns the status."""
    run = store.load(run_id)
    ctx = ToolContext(**run["ctx"])
    agent = run["agent"]
    messages = run["messages"]
    tools = [t.schema() for t in registry.tools_for(agent)]
    model = llm.FAST_MODEL if agent == "call" else llm.MODEL
    limit = max_steps or (settings.call_agent_max_steps if agent == "call" else settings.agent_max_steps)
    steps, llm_calls, tokens = run["step_count"], run["llm_calls"], run["tokens"]
    last_blocked = None
    store.running(run_id)

    def persist():
        store.save(run_id, messages=messages, step_count=steps, llm_calls=llm_calls, tokens=tokens)

    try:
        for _ in range(limit):
            reply = llm.chat_with_tools(messages, tools, model=model)
            llm_calls += 1
            tokens += int((reply.usage or {}).get("total_tokens", 0) or 0)
            messages.append(reply.raw_message)
            if reply.text.strip():
                store.add_event(run_id, "thought", data={"text": reply.text.strip()})

            if not reply.tool_calls:   # model talked without acting: nudge
                messages.append({"role": "user",
                                 "content": "Use a tool to continue. Call finish (or say/end_call) when you are done."})
                steps += 1
                persist()
                continue

            ordinary = [c for c in reply.tool_calls if _kind(c.name) not in ("wait", "terminal")]
            special = [c for c in reply.tool_calls if _kind(c.name) in ("wait", "terminal")]

            for tc in ordinary:
                res, _ = _execute(run_id, ctx, tc)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": _dump(res)})
                if res.get("blocked"):
                    key = (tc.name, json.dumps(tc.args, sort_keys=True, default=str))
                    if key == last_blocked:
                        messages.append({"role": "user", "content":
                                         f"That action was blocked for: {res.get('reason')}. Choose a different action."})
                    last_blocked = key

            for extra in special[1:]:  # every tool_call id needs a result
                messages.append({"role": "tool", "tool_call_id": extra.id,
                                 "content": json.dumps({"ok": False, "error": "Only one waiting/ending action per step."})})

            if special:
                tc = special[0]
                res, spec = _execute(run_id, ctx, tc)
                if spec is None or not res.get("ok", True):          # blocked finish/end_call, bad args…
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": _dump(res)})
                elif spec.kind == "wait" or spec.name == "say":      # pause; resume_agent supplies the result
                    wait_for = "cook" if spec.name == "say" else spec.wait_for
                    steps += 1
                    persist()
                    store.wait(run_id, wait_for, tc.id)
                    store.add_event(run_id, "wait", tc.name, {"waiting_for": wait_for})
                    return "WAITING"
                else:                                                # finish / end_call
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": _dump(res)})
                    steps += 1
                    persist()
                    store.done(run_id, res)
                    store.add_event(run_id, "done", tc.name, res)
                    return "DONE"
            steps += 1
            persist()

        persist()
        store.fail(run_id, "step limit reached")
        store.add_event(run_id, "error", "step_limit", {"limit": limit})
        return "FAILED"
    except Exception as e:
        persist()
        store.fail(run_id, f"LLM error: {e}")
        store.add_event(run_id, "error", "llm", {"error": str(e)})
        return "FAILED"


def resume_agent(run_id: int, payload: dict, background: bool = True) -> None:
    run = store.load(run_id)
    if run["status"] != "WAITING":
        return                                   # ignore duplicate webhooks
    messages = run["messages"]
    messages.append({"role": "tool", "tool_call_id": run["pending_tool_call_id"],
                     "content": json.dumps(payload, ensure_ascii=False, default=str)})
    store.save(run_id, messages=messages, pending_tool_call_id=None)
    store.running(run_id)                        # flip status before the thread starts
    store.add_event(run_id, "resume", data=payload)
    if background:
        threading.Thread(target=run_agent, args=(run_id,), daemon=True).start()
    else:
        run_agent(run_id)
