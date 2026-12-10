"""Hindi (Devanagari) reply templates (PRD 16.3.1).

Used for templated greetings, the fallback script, and examples in the prompt.
{s} = salutation ("दीदी" / "भैया"). Ask a native speaker to proofread.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""

SALUTATION_HI = {"didi": "दीदी", "bhaiya": "भैया"}

PHRASES = {
    "greet": "नमस्ते {s}, मैं स्वाद बोल रही हूँ। आज रसोई में क्या ख़त्म हो रहा है?",
    "greet_focus": "नमस्ते {s}, मैं स्वाद बोल रही हूँ। आज {items_hi} कितना बचा है?",
    "ask_item": "{s}, {item_hi} कितना बचा है?",
    "got_it": "ठीक है, नोट कर लिया।",
    "menus": "आज के लिए तीन विकल्प हैं। एक: {m1}। दो: {m2}। तीन: {m3}। कौन सा बनाएँगी?",
    "confirm": "ठीक है, आज {menu} बनेगा। सामान का मैं देख लूँगी। धन्यवाद {s}, नमस्ते।",
    "repeat": "माफ़ कीजिए, एक बार फिर से बोलिए?",
    "default_pick": "कोई बात नहीं, आज पहला विकल्प बना लीजिए: {m1}।",
    "bye": "धन्यवाद {s}, नमस्ते।",
}


def salutation_hi(salutation: str) -> str:
    """'didi' -> 'दीदी'. Unknown values are returned unchanged."""
    return SALUTATION_HI.get((salutation or "").lower(), salutation or "")


def say(key: str, salutation: str = "didi", **values: str) -> str:
    """Fill a template, e.g. say("ask_item", "didi", item_hi="आटा").
    For a male cook (salutation "bhaiya") the verb "बनाएँगी" becomes "बनाएँगे"."""
    text = PHRASES[key].format(s=salutation_hi(salutation), **values)
    if salutation == "bhaiya":
        text = text.replace("बनाएँगी", "बनाएँगे")
    return text


def menu_hi(main_hi: str, side_hi: str, staple_hi: str) -> str:
    """'आलू गोभी, मूंग दाल और रोटी' — how a menu is read out."""
    return f"{main_hi}, {side_hi} और {staple_hi}"
