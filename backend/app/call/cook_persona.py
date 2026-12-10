"""Simulated cook for evals: CookPersona(...).reply(agent_text, call_state) (PRD 20.3).

Owner: P3. Edit only if you are P3 (PRD Section 7.2).
Drafted by P2 so the evals runner can run end to end; reviewed by P3 (menus now take priority over
item answers once they are on offer).

Scenario "cook" block (data/scenarios/E*.json):
  answers_call / retry_answers  handled by the runner (mark_missed), not here
  stock_report                  first thing the cook says
  unclear_first                 optional vague line said BEFORE stock_report (E8)
  answers                       {item_id: reply}, used when the agent asks about that item
  menu_pick                     reply once menus have been offered
"""
import json

from app.config import DATA_DIR

MAX_TURNS = 14
DEFAULT_REPLY = "haan didi, theek hai"

_words_cache: dict[str, list[str]] | None = None


def _item_words() -> dict[str, list[str]]:
    """item_id -> lowercase words the agent may use for it (English, Hindi, aliases)."""
    global _words_cache
    if _words_cache is None:
        _words_cache = {}
        try:
            for it in json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8")):
                words = [it["item_id"], it.get("name_en", ""), it.get("name_hi", "")] + it.get("aliases", [])
                _words_cache[it["item_id"]] = [w.lower() for w in words if w]
        except (OSError, ValueError, KeyError):
            pass
    return _words_cache


class CookPersona:
    def __init__(self, cook: dict | None):
        self.cook = cook or {}
        self._turn = 0
        self._menu_answered = False

    def reply(self, agent_text: str, call_state: dict | None = None) -> str | None:
        """What the cook says next, or None to hang up. Deterministic."""
        state = call_state or {}
        n, self._turn = self._turn, self._turn + 1
        if n >= MAX_TURNS:
            return None

        stock = self.cook.get("stock_report", DEFAULT_REPLY)
        unclear = self.cook.get("unclear_first")
        if n == 0:                                         # first turn: stock report (E8: vague line first)
            return unclear or stock
        if n == 1 and unclear:                             # agent re-asked after the vague line
            return stock

        # Menus first: a menu read-out often names items ("मूंग दाल", "दाल तड़का"), and the cook should pick
        # a menu, not answer a stock question nobody asked. Clarifying questions come before menus anyway.
        if state.get("menus_offered") and not self._menu_answered:
            self._menu_answered = True
            return self.cook.get("menu_pick", DEFAULT_REPLY)

        text = (agent_text or "").lower()
        for item_id, answer in (self.cook.get("answers") or {}).items():
            if any(w in text for w in _item_words().get(item_id, [item_id.lower()])):
                return answer
        return DEFAULT_REPLY
