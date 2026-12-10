"""CookPersona (PRD 20.3). Drafted by P2; P3 owns the file."""
from app.call.cook_persona import MAX_TURNS, CookPersona

COOK = {"stock_report": "dal khatam, atta thoda sa", "answers": {"atta": "ek kilo hoga", "oil": "tel nahi hai"},
        "menu_pick": "doosra wala"}


def test_first_turn_is_stock_report_then_item_answers_then_menu_pick():
    p = CookPersona(COOK)
    assert p.reply("नमस्ते दीदी, क्या कम है?", {}) == "dal khatam, atta thoda sa"
    assert p.reply("आटा कितना बचा है?", {}) == "ek kilo hoga"              # Hindi name
    assert p.reply("how much oil is left?", {}) == "tel nahi hai"            # English name
    assert p.reply("ये तीन विकल्प हैं", {"menus_offered": True}) == "doosra wala"
    assert p.reply("धन्यवाद", {"menus_offered": True}) == "haan didi, theek hai"   # menu_pick only once


def test_unclear_first_then_stock_report():
    p = CookPersona({**COOK, "unclear_first": "hmm... haan..."})
    assert p.reply("namaste", {}) == "hmm... haan..."
    assert p.reply("माफ़ कीजिए, एक बार फिर से बोलिए?", {}) == "dal khatam, atta thoda sa"


def test_defaults_and_hangup():
    p = CookPersona({})
    assert p.reply("namaste", {}) == "haan didi, theek hai"
    for _ in range(MAX_TURNS):
        last = p.reply("kuch aur?", {})
    assert last is None


def test_menu_read_out_naming_an_item_gets_the_menu_pick():
    # Menus often contain item names ("मूंग दाल", "दाल तड़का"). Once menus are on offer, the cook picks a
    # menu; she does not answer as if she were asked about dal again.
    p = CookPersona({"stock_report": "atta thoda sa hai", "answers": {"toor_dal": "dal khatam ho gayi"},
                     "menu_pick": "pehla wala"})
    p.reply("नमस्ते दीदी", {})
    menus = "आज के लिए तीन विकल्प हैं। एक: आलू गोभी, मूंग दाल और रोटी। दो: राजमा। तीन: दाल तड़का। कौन सा बनाएँगी?"
    assert p.reply(menus, {"menus_offered": True}) == "pehla wala"
