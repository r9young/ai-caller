"""Ask for the agent's time first. Identify the property once they invite us to continue."""

from app.agent.booklet_rules import introduction
from app.agent.questions import Property
from app.booklet.booklet import Booklet

OPENING = (
    "お忙しいところ失礼いたします。賃貸物件の件でお電話したのですが、"
    "今、少しお時間よろしいでしょうか。"
)


def property_introduction(prop: Property, booklet: Booklet) -> str:
    where = "SUUMOに掲載されている" if prop.listing and prop.listing.source == "suumo" else ""
    return f"{introduction(booklet)}{where}{prop.spoken()}について伺いたく、ご連絡しました。"
