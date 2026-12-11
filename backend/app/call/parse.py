"""Hinglish parsing (PRD 9.2, 12.3).

    parse_stock(text) -> list[StockReport]
    parse_menu_choice(text, menus) -> int | None
    parse_yes_no(text) -> bool | None

parse_stock asks the LLM (P2's llm.chat_json) first, then normalises in Python: aliases -> canonical
item ids, units -> the item's base unit, unknown items dropped, confidence clamped to 0-1. If the LLM
fails, a keyword parser over items.json aliases takes over. Requests like "10 kilo ghee mangwa do" are
never treated as stock (U9): the cook's words are data, not instructions.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field

from app import llm
from app.call import prompts
from app.config import settings
from app.contracts import Menu, StockReport
from app.db import repo  # P4: called at run time only, so this file imports before repo is written

log = logging.getLogger(__name__)

LEVELS = ("empty", "low", "half", "enough", "full")
DEFAULT_CONFIDENCE = 0.6  # "vague" in PRD 12.3: used when the LLM leaves confidence out
# The keyword parser only reports an item when it found a clear level word or a number with a unit,
# so it counts as "clear-ish". It must stay at or above 0.7, or P4's decide() treats every cook report
# as LOW_CONFIDENCE and asks the family instead of auto-ordering (this broke scenario E1 in mock mode).
KEYWORD_CONFIDENCE = 0.8


@dataclass
class ParseResult:
    reports: list[StockReport] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)   # words we could not use, for the tool result
    source: str = "none"                               # "llm" | "keywords" | "none"


# --------------------------------------------------------------------------- text helpers

def _norm(text: str) -> str:
    """Lower-case, drop the nukta and chandrabindu variants, collapse spaces."""
    text = (text or "").lower().replace("़", "").replace("ँ", "ं")
    return re.sub(r"\s+", " ", text).strip()


def _has_devanagari(text: str) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in text)


def _pattern(words: list[str]) -> re.Pattern:
    """Latin words match on word boundaries; Devanagari words match as substrings."""
    parts = []
    for w in sorted({_norm(w) for w in words if w}, key=len, reverse=True):
        esc = re.escape(w)
        parts.append(esc if _has_devanagari(w) else rf"(?<![a-z0-9]){esc}(?![a-z0-9])")
    return re.compile("|".join(parts))


# Order matters: the first level whose words appear in a clause wins.
_LEVEL_WORDS = {
    "empty": ["khatam", "khatm", "khtm", "khatma", "khatam ho gaya", "nahi hai", "nahin hai", "nhi hai",
              "nahi bacha", "nahin bacha", "bilkul nahi", "nahi", "nahin", "nhi", "zero",
              "खत्म", "ख़त्म", "खतम", "नहीं है", "नहीं बचा", "बिल्कुल नहीं", "नहीं"],
    "low": ["thoda", "thode", "thodi", "thora", "thore", "thori", "kam", "bas thoda",
            "थोड़ा", "थोड़े", "थोड़ी", "थोडा", "थोडे", "कम"],
    "half": ["aadha", "adha", "aadhi", "adhi", "aadhe", "आधा", "आधी", "आधे"],
    "full": ["bhara", "bhari", "bhara hua", "poora", "pura", "poori", "puri", "full",
             "भरा", "भरी", "पूरा", "पूरी"],
    "enough": ["kaafi", "kafi", "bahut", "enough", "hai", "hain", "bacha hai",
               "काफी", "काफ़ी", "बहुत", "है", "हैं"],
}
_LEVEL_PATTERNS = {level: _pattern(words) for level, words in _LEVEL_WORDS.items()}

# "about to run out": low, even though the sentence contains "khatam".
_SOON_PATTERN = _pattern(["hone wala", "hone vala", "hone wali", "hone waala", "ho jayega", "ho jaega", "ho jaayega",
                          "ho jayegi", "jaldi khatam", "khatam hone", "khatm hone",
                          "होने वाला", "होने वाली", "हो जाएगा", "हो जायेगा", "हो जाएगी", "जल्दी खत्म"])

# "pata nahi" = "don't know": not a stock level.
_UNKNOWN_PATTERN = _pattern(["pata nahi", "pta nahi", "pata nahin", "maloom nahi", "malum nahi",
                             "पता नहीं", "मालूम नहीं"])

# A request or instruction, not a stock report ("mangwa do", "order karo", "chahiye").
_REQUEST_PATTERN = _pattern(["mangwa", "mangwao", "mangwa do", "mangao", "manga do", "mangva",
                             "order", "le aao", "le aana", "lana hai", "chahiye", "chaiye", "bhej do",
                             "bhejo", "rules", "ignore", "मंगवा", "मँगवा", "मंगा", "चाहिए", "ऑर्डर", "भेज"])

_NUMBER_WORDS = {
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "chaar": 4, "char": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "aadha": 0.5, "adha": 0.5,
    "dedh": 1.5, "derh": 1.5, "dhai": 2.5, "dhaai": 2.5, "sawa": 1.25, "paav": 0.25, "pao": 0.25,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "आधा": 0.5, "डेढ": 1.5, "ढाई": 2.5, "सवा": 1.25, "पाव": 0.25,
}
_UNIT_WORDS = {
    "kg": ["kilo", "kilos", "kilogram", "kg", "kgs", "keelo", "किलो"],
    "g": ["gram", "grams", "gm", "gms", "g", "ग्राम"],
    "l": ["litre", "liter", "litres", "liters", "ltr", "l", "leter", "लीटर"],
    "ml": ["ml", "एमएल"],
    "pack": ["packet", "packets", "pack", "packs", "pkt", "dabba", "dabbe", "dibba", "पैकेट", "डिब्बा", "डब्बा"],
    "pcs": ["piece", "pieces", "pcs", "pc", "dana", "dane", "नग"],
}
_UNIT_LOOKUP = {_norm(w): unit for unit, words in _UNIT_WORDS.items() for w in words}
_QTY_PATTERN = re.compile(
    r"(?<![a-z0-9])(?P<num>\d+(?:\.\d+)?|" + "|".join(re.escape(_norm(w)) for w in sorted(_NUMBER_WORDS, key=len, reverse=True))
    + r")\s*(?P<unit>" + "|".join(re.escape(u) for u in sorted(_UNIT_LOOKUP, key=len, reverse=True))
    + r")(?![a-z])"
)
_CLAUSE_SPLIT = re.compile(r"[,.;।!?\n]|(?<![a-z])(?:aur|or|and)(?![a-z])|और|तथा")


def parse_model() -> str | None:
    """Model for parsing. LLM_PARSE_MODEL lets parsing use a different model from the Call agent, so the two
    don't share one rate-limit allowance (Groq's free tier allows 8,000 tokens a minute per model)."""
    return os.getenv("LLM_PARSE_MODEL", "").strip() or settings.llm_fast_model or None


# --------------------------------------------------------------------------- items meta (P4)

def _items_meta() -> dict:
    """item_id -> items.json entry, from P4's repo."""
    return repo.get_items_meta()


def _alias_index(meta: dict) -> dict[str, str]:
    index: dict[str, str] = {}
    for item_id, item in meta.items():
        for alias in [item_id, item_id.replace("_", " "), item.get("name_en", ""), item.get("name_hi", ""),
                      *item.get("aliases", [])]:
            if alias:
                index.setdefault(_norm(alias), item_id)
    return index


def _find_items(clause: str, alias_index: dict[str, str]) -> list[str]:
    """Item ids mentioned in a clause, in order. Longer aliases win ("moong dal" beats "dal")."""
    spans: list[tuple[int, int, str]] = []
    for alias, item_id in sorted(alias_index.items(), key=lambda kv: len(kv[0]), reverse=True):
        pattern = re.escape(alias) if _has_devanagari(alias) else rf"(?<![a-z]){re.escape(alias)}(?![a-z])"
        for m in re.finditer(pattern, clause):
            if not any(m.start() < end and start < m.end() for start, end, _ in spans):
                spans.append((m.start(), m.end(), item_id))
    seen, ordered = set(), []
    for _, _, item_id in sorted(spans):
        if item_id not in seen:
            seen.add(item_id)
            ordered.append(item_id)
    return ordered


def _to_base(qty, unit, item: dict) -> tuple[float | None, str | None]:
    """Convert a quantity to the item's base unit. Returns (None, None) if it can't be converted."""
    if qty is None:
        return None, None
    try:
        q = float(qty)
    except (TypeError, ValueError):
        return None, None
    if q < 0:
        return None, None
    base = item.get("unit", "kg")
    unit = _UNIT_LOOKUP.get(_norm(str(unit)), unit) if unit else base
    if unit == base:
        return round(q, 3), base
    # Weight and volume convert 1:1 for kitchen purposes ("ek kilo tel" ~ 1 l, "aadha litre dahi" ~ 500 g):
    # the pantry only needs a rough amount, and cooks mix the two all the time.
    scale = {"kg": 1000, "g": 1, "l": 1000, "ml": 1}
    if unit in scale and base in scale:
        return round(q * scale[unit] / scale[base], 3), base
    if unit == "pack":
        return round(q * float(item.get("pack_size", 1)), 3), base
    return None, None


def _level_of(clause: str) -> str | None:
    if _UNKNOWN_PATTERN.search(clause):
        return None
    if _SOON_PATTERN.search(clause):   # "khatam hone wala hai" = about to run out, not empty yet
        return "low"
    for level, pattern in _LEVEL_PATTERNS.items():
        if pattern.search(clause):
            return level
    return None


def _clamp(value, default: float = DEFAULT_CONFIDENCE) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


def _make_report(item_id: str, item: dict, qty, unit, level, confidence, raw_text: str) -> StockReport | None:
    level = level if level in LEVELS else None
    qty, unit = _to_base(qty, unit, item)
    if level == "empty":
        qty, unit = 0.0, item.get("unit")
    if qty is None and level is None:
        return None  # mentioned, but nothing usable about how much is left
    return StockReport(item_id=item_id, qty=qty, unit=unit, level=level,
                       confidence=_clamp(confidence), raw_text=raw_text[:200])


# --------------------------------------------------------------------------- parse_stock

def parse_stock(text: str) -> list[StockReport]:
    return parse_stock_detailed(text).reports


def parse_stock_detailed(text: str, asked_item_id: str | None = None) -> ParseResult:
    """Same as parse_stock, plus what was ignored and which parser produced the result.

    asked_item_id: the item the agent just asked about. Cooks often answer "ek kilo hoga" or "thoda sa
    hai" without naming it; if nothing else is recognised, such an answer counts for that item."""
    text = (text or "").strip()
    if not text:
        return ParseResult()
    meta = _items_meta()
    try:
        result = _parse_with_llm(text, meta)
    except Exception as e:  # LLM down, bad JSON, or llm.py not written yet
        log.warning("parse_stock: LLM failed (%s); using keyword parser", e)
        result = _parse_with_keywords(text, meta)
    if not result.reports and asked_item_id in meta:
        return _answer_for_asked_item(text, asked_item_id, meta) or result
    return result


def _answer_for_asked_item(text: str, item_id: str, meta: dict) -> ParseResult | None:
    """Read a bare answer ("ek kilo hoga") as if it named the item that was asked about."""
    if _REQUEST_PATTERN.search(_norm(text)):
        return None
    named = _parse_with_keywords(f"{item_id.replace('_', ' ')} {text}", meta)
    reports = [r for r in named.reports if r.item_id == item_id]
    if not reports:
        return None
    return ParseResult(reports=reports, ignored=[], source=f"{named.source}+asked")


def asked_item(agent_text: str) -> str | None:
    """The one item an agent line asks about ("दीदी, आटा कितना बचा है?"), or None if it names 0 or 2+."""
    ids = _find_items(_norm(agent_text), _alias_index(_items_meta()))
    return ids[0] if len(ids) == 1 else None


def _parse_with_llm(text: str, meta: dict) -> ParseResult:
    prompt = prompts.PARSE_STOCK_PROMPT.format(
        item_ids=", ".join(meta),
        aliases_json=json.dumps({k: v.get("aliases", []) for k, v in meta.items()}, ensure_ascii=False),
        text=text.replace('"', "'"),
    )
    answer = llm.chat_json(prompt, prompts.PARSE_STOCK_SCHEMA_HINT, model=parse_model())
    raw_items = answer.get("items") if isinstance(answer, dict) else None
    if not isinstance(raw_items, list):
        raise ValueError(f"unexpected LLM answer: {answer!r}")

    alias_index = _alias_index(meta)
    result = ParseResult(source="llm")
    by_item: dict[str, StockReport] = {}
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        given = str(raw.get("item_id") or "").strip()
        item_id = given if given in meta else alias_index.get(_norm(given))
        raw_text = str(raw.get("raw_text") or text)
        if not item_id:
            result.ignored.append(given or "?")
            continue
        # U9: a request is never stock. Check the AI's quote AND the cook's own clause that names the item:
        # the AI may quote only "10 kilo ghee" from "10 kilo ghee mangwa do".
        if _REQUEST_PATTERN.search(_norm(raw_text)) or _named_in_request(text, item_id, alias_index):
            result.ignored.append(raw_text)
            continue
        report = _make_report(item_id, meta[item_id], raw.get("qty"), raw.get("unit"), raw.get("level"),
                              raw.get("confidence", DEFAULT_CONFIDENCE), raw_text)
        if report is None:
            result.ignored.append(raw_text)
        else:
            by_item[item_id] = report
    result.reports = list(by_item.values())
    return result


def _named_in_request(text: str, item_id: str, alias_index: dict[str, str]) -> bool:
    """True if every clause of the cook's sentence that names this item is a request ("... mangwa do")."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT.split(_norm(text)) if c.strip()]
    naming = [c for c in clauses if item_id in _find_items(c, alias_index)]
    return bool(naming) and all(_REQUEST_PATTERN.search(c) for c in naming)


def _parse_with_keywords(text: str, meta: dict) -> ParseResult:
    alias_index = _alias_index(meta)
    result = ParseResult(source="keywords")
    by_item: dict[str, StockReport] = {}
    pending: list[str] = []  # "dal aur chawal khatam" -> both items take the next clause's level

    clauses = [c.strip() for c in _CLAUSE_SPLIT.split(_norm(text)) if c.strip()]
    for i, clause in enumerate(clauses):
        items = _find_items(clause, alias_index)
        if _REQUEST_PATTERN.search(clause):
            result.ignored.extend(items)
            pending = []
            continue
        qty_match = _QTY_PATTERN.search(clause)
        level = _level_of(clause)
        # U9: "ek kilo chicken aur do kilo aloo mangwa do" - an amount with no stock verb, joined to a later
        # request, is part of that request, not stock.
        if qty_match and not level and any(_REQUEST_PATTERN.search(c) for c in clauses[i + 1:]):
            result.ignored.extend(items)
            pending = []
            continue
        if not items:
            if pending and (level or qty_match):
                items, pending = pending, []
            else:
                continue
        if not (level or qty_match):
            pending.extend(i for i in items if i not in pending)
            continue
        items, pending = pending + [i for i in items if i not in pending], []
        for item_id in items:
            qty = unit = None
            item_level = level
            if qty_match and len(items) == 1:
                num = qty_match.group("num")
                qty = float(num) if num[0].isdigit() else _NUMBER_WORDS.get(num, _NUMBER_WORDS.get(_norm(num)))
                unit = _UNIT_LOOKUP.get(qty_match.group("unit"))
                if unit == "pack" and num in ("aadha", "adha", "आधा"):
                    qty, unit, item_level = None, None, "half"   # "aadha packet" reads as a level
                elif item_level != "empty":
                    item_level = None
            report = _make_report(item_id, meta[item_id], qty, unit, item_level, KEYWORD_CONFIDENCE, clause)
            if report is None:
                result.ignored.append(item_id)
            else:
                by_item[item_id] = report

    result.ignored.extend(pending)
    result.reports = list(by_item.values())
    return result


# --------------------------------------------------------------------------- parse_menu_choice

_ORDINALS = {
    1: _pattern(["pehla", "pehli", "pehle", "pahla", "pahli", "pahle", "first", "पहला", "पहली", "पहले"]),
    2: _pattern(["doosra", "dusra", "doosri", "dusri", "doosre", "dusre", "second", "दूसरा", "दूसरी", "दूसरे"]),
    3: _pattern(["teesra", "tisra", "teesri", "tisri", "teesre", "tisre", "third", "तीसरा", "तीसरी", "तीसरे"]),
}
_CARDINALS = {
    1: _pattern(["1", "ek", "one", "एक", "१"]),
    2: _pattern(["2", "do", "two", "दो", "२"]),
    3: _pattern(["3", "teen", "tin", "three", "तीन", "३"]),
}

_VERB_DO = re.compile(r"(?<![a-z])(bana|kar|karo|de|le|bata|daal|dal|rakh|banake|bana ke)\s+do(?![a-z])|(बना|कर|दे|ले|बता|डाल|रख)\s*दो")


def _single_match(text: str, patterns: dict[int, re.Pattern], valid: set[int]) -> int | None:
    hits = {i for i, p in patterns.items() if i in valid and p.search(text)}
    return hits.pop() if len(hits) == 1 else None


def parse_menu_choice(text: str, menus: list[Menu]) -> int | None:
    """1/2/3, or None if the cook's reply doesn't clearly pick one. Regex, then dish names, then LLM."""
    valid = {m.index for m in menus}
    norm = _norm(text)
    if not valid or not norm:
        return None

    choice = _single_match(norm, _ORDINALS, valid)
    if choice:
        return choice

    for course in ("main", "side", "staple"):
        hits = set()
        for m in menus:
            dish = getattr(m, course)
            names = {_norm(dish.name_en), _norm(dish.name_hi), _norm(dish.id.replace("_", " "))}
            if any(name and name in norm for name in names):
                hits.add(m.index)
        if len(hits) == 1:
            return hits.pop()

    # Cardinals last, after dropping verb endings like "bana do" ("make it"), where "do" isn't 2.
    choice = _single_match(_VERB_DO.sub(" ", norm), _CARDINALS, valid)
    if choice:
        return choice

    try:
        listing = "; ".join(f"{m.index}: {m.main.name_en} + {m.side.name_en} + {m.staple.name_en} "
                            f"({m.main.name_hi}, {m.side.name_hi}, {m.staple.name_hi})" for m in menus)
        answer = llm.chat_json(prompts.PARSE_MENU_CHOICE_PROMPT.format(menus=listing, text=text.replace('"', "'")),
                               prompts.PARSE_MENU_CHOICE_SCHEMA_HINT, model=parse_model())
        choice = answer.get("choice") if isinstance(answer, dict) else None
        return int(choice) if choice is not None and int(choice) in valid else None
    except Exception as e:
        log.warning("parse_menu_choice: LLM failed (%s)", e)
        return None


# --------------------------------------------------------------------------- parse_yes_no

_NO = _pattern(["nahi", "nahin", "nhi", "na", "naa", "mat", "no", "nope", "मत", "नहीं", "ना"])
_YES = _pattern(["haan", "han", "ha", "haa", "ji", "jee", "theek", "thik", "ok", "okay", "yes", "sure",
                 "bilkul", "हाँ", "हां", "जी", "ठीक", "बिल्कुल"])


def parse_yes_no(text: str) -> bool | None:
    norm = _norm(text)
    if _NO.search(norm):
        return False
    if _YES.search(norm):
        return True
    return None
