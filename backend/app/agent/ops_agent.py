"""Morning orchestration (PRD 9.2, 6.2).

def start_morning(scenario_id: str | None = None) -> int: ...       # starts Ops run in background, returns run_id
def on_call_finished(summary: CallSummary) -> None: ...              # P3 calls this
def on_family_reply(escalation_id: int, approved: bool, comment: str | None) -> None: ...  # P4 calls this

Owner: P2. Edit only if you are P2 (PRD Section 7.2)."""
