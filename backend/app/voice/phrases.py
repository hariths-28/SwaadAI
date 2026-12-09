"""Hindi reply templates (PRD 13.1.1). Owner: Person 1.
{s} = salutation ("दीदी" / "भैया"). Ask a native speaker to proofread.
For a male cook change "बनाएँगी" -> "बनाएँगे".
"""

SALUTATION = {"didi": "दीदी", "bhaiya": "भैया"}

PHRASES = {
    "greet": "नमस्ते {s}, मैं स्वाद बोल रही हूँ। आज रसोई में क्या ख़त्म हो रहा है?",
    "ask_item": "{s}, {item_hi} कितना बचा है?",
    "got_it": "ठीक है, नोट कर लिया।",
    "menus": "आज के लिए तीन विकल्प हैं। एक: {m1}। दो: {m2}। तीन: {m3}। कौन सा बनाएँगी?",
    "confirm_auto": "ठीक है, आज {menu} बनेगा। {items} मैंने मँगवा दिया है, कल तक आ जाएगा।",
    "confirm_ask": "ठीक है, आज {menu} बनेगा। {items} के लिए मैं घर वालों से पूछ लेती हूँ।",
    "confirm_none": "ठीक है, आज {menu} बनेगा। सामान पूरा है।",
    "repeat": "माफ़ कीजिए, एक बार फिर से बोलिए?",
    "default_pick": "कोई बात नहीं, आज पहला विकल्प बना लीजिए: {m1}।",
    "bye": "धन्यवाद {s}, नमस्ते।",
}


def say(key: str, salutation: str = "didi", **kwargs: str) -> str:
    return PHRASES[key].format(s=SALUTATION.get(salutation, salutation), **kwargs)
