import threading
from datetime import date
from app.contracts import ToolContext, CallSummary
from app.agent import loop, store
from app.agent.prompts import OPS_SYSTEM_PROMPT, build_ops_goal


def start_morning(scenario_id: str | None = None, background: bool = True) -> int:
    """Create the Ops run and return its run_id. background=True returns at once (the run continues in a
    thread); background=False runs it here until it waits, finishes or fails (used by the evals runner)."""
    from app.agent.db import create_agent_tables
    create_agent_tables()
    today = None
    try:                                          # scenarios can override "today" via P4's demo flags
        from app.db import repo
        today = repo.get_demo_flags().get("today")
    except Exception:
        pass
    today = today or date.today().isoformat()
    ctx = ToolContext(run_id=0, root_run_id=0, agent="ops", today=today)   # start_run fills in real ids
    run_id = loop.start_run("ops", OPS_SYSTEM_PROMPT,
                            build_ops_goal(today=today, scenario_id=scenario_id), ctx)
    store.save(run_id, scenario_id=scenario_id)
    if background:
        threading.Thread(target=loop.run_agent, args=(run_id,), daemon=True).start()
    else:
        loop.run_agent(run_id)
    return run_id


def on_call_finished(summary: CallSummary) -> None:
    """P3 calls this when the call ends. Resumes the Ops run waiting on the call."""
    run_id = store.find_waiting("ops", "call")
    if run_id is None:
        return
    loop.resume_agent(run_id, {"ok": True, **summary.model_dump()})   # .dict() on pydantic v1


def on_family_reply(escalation_id: int, approved: bool, comment: str | None = None) -> None:
    """P4 calls this when the family answers on WhatsApp. Resumes the Ops run waiting on them."""
    run_id = store.find_waiting("ops", "family")
    if run_id is None:
        return
    loop.resume_agent(run_id, {"ok": True, "escalation_id": escalation_id,
                               "approved": approved, "comment": comment})