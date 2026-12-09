"""The engine both agents run on (PRD 9.2, 11.2).

def start_run(agent: str, system_prompt: str, goal: str, ctx: ToolContext,
              parent_run_id: int | None = None) -> int: ...          # creates agent_run, returns id
def run_agent(run_id: int, max_steps: int | None = None) -> str: ...  # until WAITING/DONE/FAILED; returns status
def resume_agent(run_id: int, payload: dict, background: bool = True) -> None: ...

Owner: P2. Edit only if you are P2 (PRD Section 7.2)."""
