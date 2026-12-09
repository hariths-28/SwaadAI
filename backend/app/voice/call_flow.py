"""Morning call state machine S0-S10 and unhappy paths U1-U7 (PRD 6.2/6.3). Owner: Person 1.

Call brain functions through app.contracts (stubs) until Person 2's real ones land.
Write call_turn rows and trace events via app.trace.log_trace().
Both functions return a TurnResponse dict (PRD 9.3):
  {call_id, state, transcript, reply_text, reply_audio_url, menus, done}
"""


def answer(call_id: int) -> dict:
    """Cook pressed Answer: S1 -> S2 greeting."""
    raise NotImplementedError


def handle_turn(call_id: int, text: str) -> dict:
    """One cook utterance (already transcribed) -> next agent reply."""
    raise NotImplementedError
