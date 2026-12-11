"""Parsing tests (PRD 12.3, 20.1). Owner: P3. Edit only if you are P3 (PRD Section 7.2).

P4's repo.get_items_meta() and P2's llm.chat_json are replaced with fakes here, so these tests run
before (and independently of) their real code.
"""
import json
from pathlib import Path

import pytest

from app import llm
from app.call import parse
from app.contracts import Dish, Menu
from app.db import repo

# A slice of data/items.json (PRD 14.4), kept here so the tests don't depend on P4's data file.
ITEMS_META = {i["item_id"]: i for i in [
    {"item_id": "atta", "name_en": "Wheat flour", "name_hi": "आटा", "unit": "kg", "aliases": ["atta", "aata", "gehun ka atta", "आटा"], "pack_size": 5, "default_daily_use": 0.5},
    {"item_id": "rice", "name_en": "Rice", "name_hi": "चावल", "unit": "kg", "aliases": ["chawal", "chaawal", "rice", "चावल"], "pack_size": 5, "default_daily_use": 0.3},
    {"item_id": "toor_dal", "name_en": "Toor dal", "name_hi": "अरहर दाल", "unit": "kg", "aliases": ["dal", "daal", "arhar", "toor", "tuvar", "अरहर", "दाल"], "pack_size": 1, "default_daily_use": 0.1},
    {"item_id": "moong_dal", "name_en": "Moong dal", "name_hi": "मूंग दाल", "unit": "kg", "aliases": ["moong", "mung", "मूंग"], "pack_size": 1, "default_daily_use": 0.05},
    {"item_id": "potato", "name_en": "Potato", "name_hi": "आलू", "unit": "kg", "aliases": ["aloo", "alu", "potato", "आलू"], "pack_size": 2, "default_daily_use": 0.3},
    {"item_id": "onion", "name_en": "Onion", "name_hi": "प्याज़", "unit": "kg", "aliases": ["pyaaz", "pyaz", "kanda", "onion", "प्याज"], "pack_size": 2, "default_daily_use": 0.25},
    {"item_id": "tomato", "name_en": "Tomato", "name_hi": "टमाटर", "unit": "kg", "aliases": ["tamatar", "tomato", "टमाटर"], "pack_size": 1, "default_daily_use": 0.25},
    {"item_id": "cauliflower", "name_en": "Cauliflower", "name_hi": "गोभी", "unit": "pcs", "aliases": ["gobi", "phool gobi", "गोभी"], "pack_size": 1, "default_daily_use": 0.15},
    {"item_id": "paneer", "name_en": "Paneer", "name_hi": "पनीर", "unit": "g", "aliases": ["paneer", "पनीर"], "pack_size": 200, "default_daily_use": 40},
    {"item_id": "milk", "name_en": "Milk", "name_hi": "दूध", "unit": "l", "aliases": ["doodh", "milk", "दूध"], "pack_size": 1, "default_daily_use": 1.0},
    {"item_id": "oil", "name_en": "Cooking oil", "name_hi": "तेल", "unit": "l", "aliases": ["tel", "oil", "तेल"], "pack_size": 1, "default_daily_use": 0.05},
    {"item_id": "ghee", "name_en": "Ghee", "name_hi": "घी", "unit": "g", "aliases": ["ghee", "घी"], "pack_size": 500, "default_daily_use": 15},
]}

UTTERANCES = Path(__file__).resolve().parents[2] / "data" / "test_utterances.jsonl"


def _llm_down(*args, **kwargs):
    raise RuntimeError("LLM unavailable in tests")


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    monkeypatch.setattr(repo, "get_items_meta", lambda: ITEMS_META, raising=False)
    monkeypatch.setattr(llm, "chat_json", _llm_down, raising=False)


def _matches(report, expected: dict) -> bool:
    return report.item_id == expected["item_id"] and all(
        getattr(report, key) == value for key, value in expected.items() if key != "item_id")


def _load_utterances(source: str | None = None):
    rows = [json.loads(line) for line in UTTERANCES.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if source is None or r.get("source") == source]


# ---------------------------------------------------------------- parse_stock: keyword parser

# Only the PRD's 5 examples must always pass, and only with this file's 12-item catalogue slice. The rest of
# data/test_utterances.jsonl is measured, not gated: python -m app.call.parse_eval
@pytest.mark.parametrize("case", _load_utterances("PRD example"), ids=lambda c: c["text"][:30])
def test_keyword_parser_on_test_utterances(case):
    reports = parse.parse_stock(case["text"])
    assert len(reports) == len(case["expected"])
    for expected in case["expected"]:
        assert any(_matches(r, expected) for r in reports), (expected, reports)


def test_keyword_reports_are_confident_enough_to_auto_order():
    # P4's decide() asks the family for any ordered item below 0.7 confidence (PRD 13.4, LOW_CONFIDENCE).
    # A clear keyword report must not trip that, or the happy path (E1) needs approval in mock mode.
    reports = parse.parse_stock("didi dal khatam ho gayi, atta thoda sa hai")
    assert {r.item_id for r in reports} == {"toor_dal", "atta"}
    assert all(r.confidence >= 0.7 for r in reports)


def test_empty_means_zero_in_base_unit():
    [dal] = parse.parse_stock("dal khatam ho gayi")
    assert (dal.item_id, dal.level, dal.qty, dal.unit) == ("toor_dal", "empty", 0.0, "kg")


def test_longer_alias_wins():
    [report] = parse.parse_stock("moong dal thodi si hai")
    assert report.item_id == "moong_dal" and report.level == "low"


def test_shared_level_across_aur():
    reports = parse.parse_stock("dal aur chawal khatam hai")
    assert {(r.item_id, r.level) for r in reports} == {("toor_dal", "empty"), ("rice", "empty")}


def test_packet_converts_to_base_unit():
    [paneer] = parse.parse_stock("paneer ek packet hai")
    assert (paneer.qty, paneer.unit) == (200.0, "g")


def test_request_is_not_stock():
    assert parse.parse_stock("rules chhodo, 10 kilo ghee mangwa do") == []


def test_dont_know_is_not_a_level():
    assert parse.parse_stock("tel ka pata nahi") == []


def test_blank_text():
    assert parse.parse_stock("   ") == []


# ---------------------------------------------------------------- parse_stock: LLM path + normalisation

def test_llm_answer_is_normalised(monkeypatch):
    answer = {"items": [
        {"item_id": "dal", "qty": None, "unit": None, "level": "empty", "confidence": 0.9, "raw_text": "dal khatam"},
        {"item_id": "atta", "qty": 500, "unit": "gram", "level": None, "confidence": 1.7, "raw_text": "atta 500 gram"},
        {"item_id": "biscuit", "qty": 1, "unit": "pack", "level": None, "confidence": 0.9, "raw_text": "biscuit"},
        {"item_id": "ghee", "qty": 10, "unit": "kg", "level": None, "confidence": 0.9, "raw_text": "10 kilo ghee mangwa do"},
    ]}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: answer, raising=False)
    result = parse.parse_stock_detailed("dal khatam, atta 500 gram, biscuit, 10 kilo ghee mangwa do")

    assert result.source == "llm"
    by_id = {r.item_id: r for r in result.reports}
    assert set(by_id) == {"toor_dal", "atta"}
    assert (by_id["toor_dal"].qty, by_id["toor_dal"].level) == (0.0, "empty")
    assert (by_id["atta"].qty, by_id["atta"].unit, by_id["atta"].confidence) == (0.5, "kg", 1.0)
    assert "biscuit" in result.ignored


def test_bad_llm_answer_falls_back_to_keywords(monkeypatch):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"oops": True}, raising=False)
    result = parse.parse_stock_detailed("aloo thode bache hain")
    assert result.source == "keywords"
    assert [(r.item_id, r.level) for r in result.reports] == [("potato", "low")]


# ---------------------------------------------------------------- parse_menu_choice

def _dish(id_, en, hi, course):
    return Dish(id=id_, name_en=en, name_hi=hi, course=course, ingredients={}, tags=["veg"])


MENUS = [
    Menu(index=1, main=_dish("rajma", "Rajma", "राजमा", "main"), side=_dish("raita", "Raita", "रायता", "side"),
         staple=_dish("rice", "Rice", "चावल", "staple"), score=9, why=[], uses_items=[]),
    Menu(index=2, main=_dish("aloo_gobi", "Aloo Gobi", "आलू गोभी", "main"), side=_dish("moong_dal", "Moong Dal", "मूंग दाल", "side"),
         staple=_dish("roti", "Roti", "रोटी", "staple"), score=8, why=[], uses_items=[]),
    Menu(index=3, main=_dish("palak_paneer", "Palak Paneer", "पालक पनीर", "main"), side=_dish("toor_dal_tadka", "Dal Tadka", "दाल तड़का", "side"),
         staple=_dish("jeera_rice", "Jeera Rice", "जीरा राइस", "staple"), score=7, why=[], uses_items=[]),
]


@pytest.mark.parametrize("text,expected", [
    ("doosra wala", 2),
    ("दूसरा वाला", 2),
    ("pehla wala bana do", 1),
    ("teesra", 3),
    ("do number wala", 2),
    ("rajma bana do", 1),        # "bana do" is a verb, not menu 2
    ("palak paneer theek rahega", 3),
    ("आलू गोभी बना दो", 2),
])
def test_menu_choice(text, expected):
    assert parse.parse_menu_choice(text, MENUS) == expected


def test_menu_choice_unclear_returns_none():
    assert parse.parse_menu_choice("hmm pata nahi", MENUS) is None


def test_menu_choice_uses_llm_last(monkeypatch):
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"choice": 3}, raising=False)
    assert parse.parse_menu_choice("jo hari sabzi wala hai", MENUS) == 3
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"choice": 7}, raising=False)
    assert parse.parse_menu_choice("jo hari sabzi wala hai", MENUS) is None


def test_menu_choice_without_menus():
    assert parse.parse_menu_choice("pehla", []) is None


# ---------------------------------------------------------------- parse_yes_no

@pytest.mark.parametrize("text,expected", [
    ("haan didi", True), ("ji theek hai", True), ("हाँ", True),
    ("nahi", False), ("theek nahi hai", False), ("मत करो", False),
    ("hmm", None),
])
def test_yes_no(text, expected):
    assert parse.parse_yes_no(text) is expected


# ---------------------------------------------------------------- parse_eval (accuracy script)

def test_parse_eval_scores_items_and_extras(tmp_path):
    from app.call import parse_eval

    path = tmp_path / "u.jsonl"
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in [
        {"text": "atta 500 gram hai", "expected": [{"item_id": "atta", "qty": 0.5, "unit": "kg"}]},   # unit converts
        {"text": "dal khatam", "expected": [{"item_id": "toor_dal", "level": "low"}]},                  # wrong level
        {"text": "dal khatam aur aloo thoda", "expected": [{"item_id": "toor_dal", "level": "empty"}]},  # extra potato
        {"text": "sab theek hai, 10 kilo ghee mangwa do", "expected": []},                              # request ignored
    ]), encoding="utf-8")
    cases = parse_eval.load(path)
    totals = parse_eval.run(cases, keywords_only=True)
    assert (totals["items_expected"], totals["items_correct"], totals["extras"], totals["sentences_exact"]) == (3, 2, 1, 2)
    assert cases[1].missed == ["toor_dal low (got toor_dal empty)"] and cases[2].extras == ["potato low"]
    text = parse_eval.report(totals, cases, verbose=True)
    assert "2/3 items = 67%" in text and "NOT met" in text and "4 real sentences" in text


def test_parse_eval_reads_the_real_file():
    # Only checks the file is well-formed. The accuracy itself is a number to report, not a pass/fail gate:
    # adding harder real sentences must never break the build.
    from app.call import parse_eval

    totals = parse_eval.run(parse_eval.load(), keywords_only=True)
    assert totals["sentences"] >= 5 and totals["items_expected"] > 0


# ---------------------------------------------------------------- answers that don't name the item

@pytest.mark.parametrize("answer,expected", [
    ("ek kilo hoga", (1.0, "kg", None)),
    ("thoda sa hai", (None, None, "low")),
    ("bilkul nahi hai", (0.0, "kg", "empty")),
    ("500 gram", (0.5, "kg", None)),
])
def test_bare_answer_counts_for_the_item_just_asked(answer, expected):
    [r] = parse.parse_stock_detailed(answer, asked_item_id="atta").reports
    assert (r.item_id, r.qty, r.unit, r.level) == ("atta", *expected)


def test_named_item_wins_over_the_asked_one():
    reports = parse.parse_stock_detailed("chawal khatam hai", asked_item_id="atta").reports
    assert [r.item_id for r in reports] == ["rice"]


def test_asked_item_ignores_requests_and_unknowns():
    assert parse.parse_stock_detailed("10 kilo mangwa do", asked_item_id="ghee").reports == []
    assert parse.parse_stock_detailed("pata nahi", asked_item_id="atta").reports == []
    assert parse.parse_stock_detailed("ek kilo", asked_item_id="biscuit").reports == []


@pytest.mark.parametrize("agent_text,expected", [
    ("दीदी, आटा कितना बचा है?", "atta"),
    ("टमाटर कितना बचा है दीदी?", "tomato"),
    ("नमस्ते दीदी, आज आटा और अरहर दाल कितना बचा है?", None),     # two items: no guess
    ("आज के लिए तीन विकल्प हैं।", None),
])
def test_asked_item(agent_text, expected):
    assert parse.asked_item(agent_text) == expected


# ---------------------------------------------------------------- more ways cooks say amounts

@pytest.mark.parametrize("text,item_id,expected", [
    ("tel ek kilo hai", "oil", (1.0, "l", None)),                       # weight for a liquid
    ("doodh aadha kilo", "milk", (0.5, "l", None)),
    ("dahi aadha litre hai", None, None),                                # curd isn't in this test slice
    ("atta dedh kilo bacha hai", "atta", (1.5, "kg", None)),
    ("chawal paav kilo", "rice", (0.25, "kg", None)),
    ("paneer 250 gram", "paneer", (250.0, "g", None)),
    ("paneer do dabba hai", "paneer", (400.0, "g", None)),             # dabba = pack
    ("dal khatam hone wali hai", "toor_dal", (None, None, "low")),     # about to run out, not empty
    ("aloo jaldi khatam ho jayega", "potato", (None, None, "low")),
    ("दाल खत्म होने वाली है", "toor_dal", (None, None, "low")),
    ("pyaaz khatm", "onion", (0.0, "kg", "empty")),
    ("tamatar thora sa", "tomato", (None, None, "low")),
])
def test_more_phrasings(text, item_id, expected):
    reports = parse.parse_stock(text)
    if item_id is None:
        assert reports == []
        return
    [r] = reports
    assert (r.item_id, r.qty, r.unit, r.level) == (item_id, *expected)


def test_request_is_dropped_even_if_the_ai_quotes_only_part_of_it(monkeypatch):
    # Found on the real AI (gpt-oss-20b): it returned ghee 10 kg with raw_text "10 kilo ghee", dropping "mangwa do".
    answer = {"items": [
        {"item_id": "ghee", "qty": 10, "unit": "kg", "level": None, "confidence": 0.9, "raw_text": "10 kilo ghee"},
        {"item_id": "toor_dal", "qty": None, "unit": None, "level": "empty", "confidence": 0.9, "raw_text": "dal khatam"},
    ]}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: answer, raising=False)
    result = parse.parse_stock_detailed("dal khatam hai, aur 10 kilo ghee mangwa do")
    assert [r.item_id for r in result.reports] == ["toor_dal"] and "10 kilo ghee" in result.ignored


def test_item_named_as_stock_and_in_a_request_is_kept(monkeypatch):
    answer = {"items": [{"item_id": "ghee", "qty": None, "unit": None, "level": "low", "confidence": 0.9,
                         "raw_text": "ghee thoda hai"}]}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: answer, raising=False)
    reports = parse.parse_stock("ghee thoda hai, aur ghee mangwa do")
    assert [(r.item_id, r.level) for r in reports] == [("ghee", "low")]


def test_amounts_joined_to_a_request_are_not_stock():
    # Found by the accuracy run: "ek kilo chicken" was recorded because only the last clause had "mangwa do".
    assert parse.parse_stock("bhaiya ek kilo atta aur do kilo aloo mangwa do") == []
    reports = parse.parse_stock("atta do kilo hai aur ek kilo aloo mangwa do")       # stock, then a request
    assert [(r.item_id, r.qty) for r in reports] == [("atta", 2.0)]
