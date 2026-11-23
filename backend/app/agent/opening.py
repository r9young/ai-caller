"""The AI's first words: confident and clear, then straight to question 1.

例: お忙しいところ失礼いたします。橋本様の代理のAIアシスタントです。賃貸物件の件でお電話
いたしました。物件は、SUUMOに掲載されている、パークアクシス新宿百人町の204号室です。
聞き取りにくいところがございましたら、いつでもお気軽におっしゃってください。
こちらの物件は、まだ募集中でしょうか。
"""

from app.agent.booklet_rules import introduction
from app.agent.questions import QUESTIONS, Property
from app.booklet.booklet import Booklet

CLARITY = "聞き取りにくいところがございましたら、いつでもお気軽におっしゃってください。"


def build_opening(prop: Property, booklet: Booklet | None = None) -> str:
    where = "SUUMOに掲載されている、" if prop.listing and prop.listing.source == "suumo" else ""
    return (
        f"お忙しいところ失礼いたします。{introduction(booklet or Booklet())}"
        f"賃貸物件の件でお電話いたしました。物件は、{where}{prop.spoken()}です。"
        f"{CLARITY}{QUESTIONS[0].ja}"
    )
