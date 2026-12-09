"""Runs the cook conversation (PRD 9.2).

def create_call(root_run_id: int, focus_item_ids: list[str], note_for_cook: str | None,
                today: str) -> int: ...                              # call row (RINGING), returns call_id
def answer(call_id: int) -> TurnResponse: ...                        # starts the Call run, returns greeting
def handle_turn(call_id: int, text: str) -> TurnResponse: ...        # resumes with the cook's words
def mark_missed(call_id: int) -> None: ...                           # MISSED CallSummary -> on_call_finished

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
