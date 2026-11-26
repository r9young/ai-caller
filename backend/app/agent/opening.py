"""Introduce the caller and ask for time before identifying the listing."""

from app.agent.questions import Property

CALLER_NAME = "アキ"


def opening_line(client_name: str) -> str:
    who = client_name or "ご依頼主"
    return (
        f"{CALLER_NAME}と申します。{who}のお部屋探しをお手伝いしております。"
        "今、少しお時間よろしいでしょうか。"
    )


def property_introduction(prop: Property) -> str:
    where = "SUUMOに掲載されている" if prop.listing and prop.listing.source == "suumo" else ""
    return f"{where}{prop.spoken()}について伺いたく、ご連絡しました。"
