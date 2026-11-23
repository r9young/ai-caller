"""Recognise phone-network announcements and voicemail, so the AI doesn't talk to them.

Seen on a real test: the first thing heard was 「ご利用方法を確認の上おかけ直しください」 (a
carrier recording), and the AI took it for the agent answering.
"""

PHRASES = (
    "おかけになった電話",
    "おかけ直しください",
    "ご利用方法を確認",
    "電波の届かない",
    "電源が入っていない",
    "現在使われておりません",
    "お呼びしましたが",
    "留守番電話",
    "発信音の後",
    "ピーという発信音",
    "ただいま電話に出ることができません",
)


def is_network_message(text: str) -> bool:
    """True if what the 'agent' side said is a recording, not a person."""
    compact = text.replace(" ", "").replace("　", "")
    return any(p in compact for p in PHRASES)
