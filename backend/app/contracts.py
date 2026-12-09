"""Shared contracts (PRD Section 9). Owner: Person 3 — DO NOT change a type or signature
without telling the team first.

Two parts:
  1. Dataclasses everyone codes against (9.1).
  2. STUB versions of every brain function (9.2 / 9.4). They return fixed fake data in the
     correct shape so Person 1 and Person 4 never wait on Person 2. As Person 2 finishes a real
     function in app/brain/, routes and the call flow switch their import from here to there.

Stubs do NOT enforce health rules. Never ship a stub to the demo.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Optional

from app.config import DATA_DIR

Unit = Literal["kg", "g", "l", "ml", "pcs", "pack"]
Level = Literal["empty", "low", "half", "enough", "full"]


# --------------------------------------------------------------------------- 9.1 types

@dataclass
class StockReport:            # one item mentioned by the cook
    item_id: str              # canonical id from data/items.json, e.g. "toor_dal"
    qty: Optional[float]      # numeric amount in `unit`, or None if only a level was said
    unit: Optional[Unit]
    level: Optional[Level]    # when no number was said
    confidence: float         # 0.0–1.0, how sure the parser is
    raw_text: str             # the words this came from


@dataclass
class PantryItem:
    item_id: str
    name_en: str
    name_hi: str
    qty: float                # in base unit of the item
    unit: Unit
    daily_use: float          # base units per day
    confidence: float         # 0.0–1.0
    last_confirmed: str       # ISO date
    days_left: float          # computed


@dataclass
class Dish:
    id: str
    name_en: str
    name_hi: str
    course: Literal["main", "side", "staple"]
    ingredients: dict[str, float]   # item_id -> base units per serving
    tags: list[str]


@dataclass
class Menu:
    index: int                # 1, 2 or 3
    main: Dish
    side: Dish
    staple: Dish
    score: float
    why: list[str]            # short reasons, e.g. ["uses leftover rice", "not cooked this week"]
    uses_items: list[str]


@dataclass
class OrderLine:
    item_id: str
    sku: str
    qty_packs: int
    price_inr: float


@dataclass
class Decision:
    action: Literal["auto", "ask_family", "none"]
    lines: list[OrderLine]
    total_inr: float
    reason_code: Literal["OK", "OVER_LIMIT", "LOW_CONFIDENCE", "NOT_IN_CATALOG",
                         "PINCODE", "NO_HOLD", "OVER_BUDGET", "NOTHING_NEEDED"]
    reason_text: str          # human sentence for the trace and WhatsApp


# --------------------------------------------------------------------------- data loaders

@lru_cache
def load_items() -> list[dict]:
    return json.loads((DATA_DIR / "items.json").read_text(encoding="utf-8"))


@lru_cache
def load_catalog() -> dict:
    return json.loads((DATA_DIR / "catalog.json").read_text(encoding="utf-8"))


@lru_cache
def load_dishes() -> list[Dish]:
    raw = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    return [Dish(**d) for d in raw]


def items_by_id() -> dict[str, dict]:
    return {it["item_id"]: it for it in load_items()}


def compute_days_left(qty: float, daily_use: float) -> float:
    return 99.0 if daily_use <= 0 else round(qty / daily_use, 2)


# --------------------------------------------------------------------------- 9.2 stubs
# Each stub keeps the real signature. Replace the import, not the signature.

# brain/parse.py ------------------------------------------------------------

def parse_stock(text: str) -> list[StockReport]:
    """STUB: finds item aliases in the text and reports each one as 'low'."""
    lowered = text.lower()
    reports: list[StockReport] = []
    for item in load_items():
        if any(alias.lower() in lowered for alias in item["aliases"]):
            reports.append(StockReport(item_id=item["item_id"], qty=None, unit=None,
                                       level="low", confidence=0.6, raw_text=text))
    return reports


def parse_menu_choice(text: str, menus: list[Menu]) -> Optional[int]:
    """STUB: keyword match for 1/2/3 only."""
    t = text.lower()
    if re.search(r"\b(pehla|pehle|first|1)\b|पहला|पहले", t):
        return 1
    if re.search(r"\b(doosra|dusra|second|2)\b|दूसरा", t):
        return 2
    if re.search(r"\b(teesra|tisra|third|3)\b|तीसरा", t):
        return 3
    return None


def parse_yes_no(text: str) -> Optional[bool]:
    """STUB: keyword match."""
    t = text.lower()
    if re.search(r"\b(nahi|nahin|na|mat|no)\b|नहीं|मत", t):
        return False
    if re.search(r"\b(haan|ha|ji|yes|ok|theek)\b|हाँ|हां|जी|ठीक", t):
        return True
    return None


# brain/pantry.py -----------------------------------------------------------

def apply_reports(pantry: list[PantryItem], reports: list[StockReport], today: str) -> list[PantryItem]:
    """STUB: marks reported items as confirmed today; quantity left as-is unless a number was said."""
    by_id = {r.item_id: r for r in reports}
    out = []
    for p in pantry:
        r = by_id.get(p.item_id)
        if r is None:
            out.append(p)
            continue
        qty = r.qty if r.qty is not None else p.qty
        out.append(PantryItem(**{**p.__dict__, "qty": qty, "confidence": r.confidence,
                                 "last_confirmed": today,
                                 "days_left": compute_days_left(qty, p.daily_use)}))
    return out


def daily_decay(pantry: list[PantryItem], days: int = 1) -> list[PantryItem]:
    """STUB: returns the pantry unchanged."""
    return list(pantry)


def pick_questions(pantry: list[PantryItem], candidate_dishes: list[Dish], max_q: int = 2) -> list[str]:
    """STUB: asks about nothing."""
    return []


def add_delivery(pantry: list[PantryItem], lines: list[OrderLine], catalog: dict) -> list[PantryItem]:
    """STUB: returns the pantry unchanged."""
    return list(pantry)


# brain/rules.py ------------------------------------------------------------

def allowed_dishes(dishes: list[Dish], members: list[dict], rules: list[dict], date: str) -> list[Dish]:
    """STUB: does NOT filter. Real version lives in brain/rules.py."""
    return list(dishes)


def violations(menu: Menu, members: list[dict], rules: list[dict], date: str) -> list[str]:
    """STUB: always clean."""
    return []


# brain/menus.py ------------------------------------------------------------

_STUB_MENUS = [
    ("aloo_gobi", "toor_dal_tadka", "roti", ["all ingredients in stock"]),
    ("rajma", "moong_dal", "rice", ["Papa likes rajma"]),
    ("palak_paneer", "raita", "jeera_rice", ["Mummy likes palak paneer"]),
]


def plan_menus(household: dict, pantry: list[PantryItem], dishes: list[Dish],
               history: list[dict], date: str, n: int = 3) -> list[Menu]:
    """STUB: 3 hard-coded menus from dishes.json (safe for the default household)."""
    by_id = {d.id: d for d in load_dishes()}
    menus = []
    for i, (main, side, staple, why) in enumerate(_STUB_MENUS[:n], start=1):
        m, s, st = by_id[main], by_id[side], by_id[staple]
        uses = sorted(set(m.ingredients) | set(s.ingredients) | set(st.ingredients))
        menus.append(Menu(index=i, main=m, side=s, staple=st, score=10.0 - i, why=why, uses_items=uses))
    return menus


# brain/decide.py -----------------------------------------------------------

def build_reorder(pantry: list[PantryItem], catalog: dict, horizon_days: int = 7) -> list[OrderLine]:
    """STUB: always orders 1 pack of atta and 1 pack of toor dal."""
    return [OrderLine(item_id=i, sku=catalog[i]["sku"], qty_packs=1, price_inr=catalog[i]["price_inr"])
            for i in ("atta", "toor_dal") if i in catalog]


def decide(lines: list[OrderLine], pantry: list[PantryItem], household: dict,
           hold: Optional[dict], pincode_ok: bool) -> Decision:
    """STUB: only checks 'nothing needed' and the auto-order limit."""
    total = float(sum(l.qty_packs * l.price_inr for l in lines))
    if not lines:
        return Decision("none", [], 0.0, "NOTHING_NEEDED", "Nothing needs ordering today.")
    limit = household.get("auto_limit_inr", 800)
    if total > limit:
        return Decision("ask_family", lines, total, "OVER_LIMIT",
                        f"₹{math.ceil(total)} is over your ₹{limit} auto-order limit.")
    return Decision("auto", lines, total, "OK",
                    f"Ordering because ₹{math.ceil(total)} is under your ₹{limit} limit.")


__all__ = [
    "Unit", "Level", "StockReport", "PantryItem", "Dish", "Menu", "OrderLine", "Decision",
    "load_items", "load_catalog", "load_dishes", "items_by_id", "compute_days_left",
    "parse_stock", "parse_menu_choice", "parse_yes_no",
    "apply_reports", "daily_decay", "pick_questions", "add_delivery",
    "allowed_dishes", "violations", "plan_menus", "build_reorder", "decide",
]
