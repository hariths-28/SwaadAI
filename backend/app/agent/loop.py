import json, threading
from dataclasses import asdict
from app.contracts import ToolContext, GuardrailBlock
from app.agent import store, registry

MAX_STEPS = 12


def _chat(messages, tools):
    from app import llm  # CONFIRM: real module + fake_llm fallback when no API key
    return llm.chat(messages, tools)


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
        res = {"ok": False, "error": f"unknown tool: {tc.name}"}
        store.add_event(run_id, "tool_result", tc.name, res)
        return res, None
    store.add_event(run_id, "tool_call", tc.name, {"args": tc.args})
    try:
        res = spec.fn(ctx, **tc.args)
        store.add_event(run_id, "tool_result", tc.name, res)
    except GuardrailBlock as g:
        res = {"ok": False, "blocked": True, "reason_code": g.code, "reason": g.text}
        store.add_event(run_id, "blocked", tc.name, res)
    except Exception as e:
        res = {"ok": False, "error": str(e)}
        store.add_event(run_id, "error", tc.name, res)
    return res, spec


def run_agent(run_id: int, max_steps: int | None = None) -> str:
    run = store.load(run_id)
    ctx = ToolContext(**run["ctx"])
    messages = run["messages"]
    tools = [t.schema() for t in registry.tools_for(run["agent"])]
    store.running(run_id)
    try:
        for _ in range(max_steps or MAX_STEPS):
            reply = _chat(messages, tools)
            messages.append(reply.raw_message)
            if reply.text:
                store.add_event(run_id, "thought", data={"text": reply.text})

            if not reply.tool_calls:
                messages.append({"role": "user", "content": "Use a tool, or call finish if you are done."})
                store.save(run_id, messages=messages)
                continue

            for i, tc in enumerate(reply.tool_calls):
                res, spec = _execute(run_id, ctx, tc)

                if spec and spec.kind == "wait" and res.get("ok"):
                    # leave the tool result for resume_agent; answer any remaining calls
                    for rest in reply.tool_calls[i + 1:]:
                        messages.append({"role": "tool", "tool_call_id": rest.id,
                                         "content": json.dumps({"ok": False, "error": "skipped: run is waiting"})})
                    store.save(run_id, messages=messages)
                    store.wait(run_id, spec.wait_for, tc.id)
                    store.add_event(run_id, "wait", tc.name, {"wait_for": spec.wait_for})
                    return "WAITING"

                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(res)})

                if spec and spec.kind == "terminal":
                    store.save(run_id, messages=messages)
                    store.done(run_id, res)
                    store.add_event(run_id, "done", data=res)
                    return "DONE"

            store.save(run_id, messages=messages, step_count=run["step_count"] + 1)

        store.fail(run_id, "step limit reached")
        store.add_event(run_id, "error", data={"error": "step limit reached"})
        return "FAILED"
    except Exception as e:
        store.fail(run_id, str(e))
        store.add_event(run_id, "error", data={"error": str(e)})
        return "FAILED"


def resume_agent(run_id: int, payload: dict, background: bool = True) -> None:
    run = store.load(run_id)
    if run["status"] != "WAITING":
        return                                   # ignore duplicate webhooks
    messages = run["messages"]
    messages.append({"role": "tool", "tool_call_id": run["pending_tool_call_id"],
                     "content": json.dumps(payload)})
    store.save(run_id, messages=messages, pending_tool_call_id=None)
    store.running(run_id)                        # flip status before the thread starts
    store.add_event(run_id, "resume", data=payload)
    if background:
        threading.Thread(target=run_agent, args=(run_id,), daemon=True).start()
    else:
        run_agent(run_id)