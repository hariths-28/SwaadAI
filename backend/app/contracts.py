"""SHARED contracts. Owner: P2. PRD Section 9.1, copied exactly.

Change only via PRD Section 17: post the exact change in the group, P2 makes it in a small PR,
everyone pulls. TypeScript mirrors live in frontend/lib/types.ts (P1); field names are identical.

Tool result convention: every tool returns a dict. Success: {"ok": True, ...data}. Normal failure:
{"ok": False, "error": "..."}. A guardrail refusal is RAISED as GuardrailBlock; the engine turns it into
{"ok": False, "blocked": True, "reason_code": "...", "reason": "..."} and logs a red `blocked` event.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Optional
from pydantic import BaseModel

Unit = Literal["kg", "g", "l", "ml", "pcs", "pack"]
Level = Literal["empty", "low", "half", "enough", "full"]

# ---------- domain ----------
class StockReport(BaseModel):          # one item the cook mentioned
    item_id: str                       # canonical id from data/items.json
    qty: Optional[float] = None        # amount in `unit`, or None if only a level was said
    unit: Optional[Unit] = None
    level: Optional[Level] = None
    confidence: float                  # 0.0–1.0
    raw_text: str

class PantryItem(BaseModel):
    item_id: str
    name_en: str
    name_hi: str
    qty: float                         # in the item's base unit
    unit: Unit
    daily_use: float                   # base units per day
    confidence: float
    last_confirmed: str                # ISO date
    days_left: float                   # computed: qty / daily_use (99 if daily_use == 0)

class Dish(BaseModel):
    id: str
    name_en: str
    name_hi: str
    course: Literal["main", "side", "staple"]
    ingredients: dict[str, float]      # item_id -> base units per serving
    tags: list[str]

class Menu(BaseModel):
    index: int                         # 1, 2 or 3
    main: Dish
    side: Dish
    staple: Dish
    score: float
    why: list[str]                     # short reasons
    uses_items: list[str]

class OrderLine(BaseModel):
    item_id: str
    sku: str
    name_en: str
    qty_packs: int
    price_inr: float                   # price for this line (packs × pack price)
    priority: Literal["essential", "normal", "optional"] = "normal"

class Decision(BaseModel):
    action: Literal["auto", "ask_family", "none"]
    total_inr: float
    reason_code: Literal["OK", "NOTHING_NEEDED", "NOT_IN_CATALOG", "OUT_OF_STOCK",
                         "PINCODE", "NO_HOLD", "OVER_BUDGET", "OVER_LIMIT", "LOW_CONFIDENCE"]
    reason_text: str                   # one human sentence

class DraftOrder(BaseModel):
    draft_id: int                      # = order.id with status DRAFT
    lines: list[OrderLine]
    total_inr: float
    skipped: list[dict] = []           # [{item_id, reason}]

class CallSummary(BaseModel):
    call_id: int
    status: Literal["COMPLETED", "MISSED", "ABANDONED"]
    stock_reports: list[StockReport] = []
    questions_asked: int = 0
    chosen_menu_index: Optional[int] = None
    chosen_menu: Optional[Menu] = None
    notes_for_family: Optional[str] = None   # anything the cook said that matters (e.g. "kal chhutti")
    turns: int = 0

class TurnResponse(BaseModel):
    call_id: int
    transcript: Optional[str]          # what the cook said (None on answer)
    reply_text: str                    # Hindi text the agent says
    reply_audio_url: Optional[str]     # None => frontend uses browser speechSynthesis
    menus: Optional[list[Menu]] = None # present once offered
    chosen_menu_index: Optional[int] = None
    phase: Literal["greeting", "stock", "clarify", "menus", "closing", "ended"]
    done: bool

# ---------- agent engine ----------
AgentName = Literal["ops", "call"]
ToolKind = Literal["read", "act", "gated", "wait", "terminal"]

@dataclass
class ToolContext:
    run_id: int
    root_run_id: int                   # the Ops run this belongs to (== run_id for Ops)
    agent: AgentName
    household_id: int = 1
    today: str = ""                    # ISO date; scenarios can override it
    call_id: Optional[int] = None      # set for the Call agent

@dataclass
class ToolSpec:
    name: str
    description: str                   # written for the model: when and why to use it
    parameters: dict                   # JSON Schema (type: object)
    fn: Callable[..., dict]            # fn(ctx: ToolContext, **args) -> dict (JSON-serialisable)
    kind: ToolKind
    agents: tuple[AgentName, ...]      # which agents may use it
    owner: Literal["P2", "P3", "P4"]
    wait_for: Optional[Literal["call", "family", "cook"]] = None   # only for kind == "wait"

    def schema(self) -> dict:          # OpenAI tool format
        return {"type": "function",
                "function": {"name": self.name, "description": self.description,
                             "parameters": self.parameters}}

class GuardrailBlock(Exception):
    """Raised by a tool to refuse an action. The engine turns it into a BLOCKED result."""
    def __init__(self, code: str, text: str):
        super().__init__(text); self.code = code; self.text = text

@dataclass
class ToolCall:
    id: str
    name: str
    args: dict

@dataclass
class LLMReply:
    text: str                          # model's visible text (logged as a "thought")
    tool_calls: list[ToolCall]
    raw_message: dict                  # assistant message in OpenAI format, to append to history
    usage: dict = field(default_factory=dict)
    latency_ms: int = 0

TraceKind = Literal["start", "thought", "tool_call", "tool_result", "blocked", "wait", "resume",
                    "say", "heard", "handoff", "fallback", "error", "done"]
