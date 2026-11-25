"""Taking down what the agent gives (their number, name, email…), and ending well.

From a real test: the agent said 「電話番号をお伝えしてもよろしいでしょうか」 (may I give you
my number?) and the AI read out the client's own number instead of taking it down.
"""

from app.booklet.booklet import Booklet

_TEMPLATE = """\
# Taking messages from the agent
- Tell apart "the agent asks for the client's details" (answer from the booklet) and
  "the agent wants to GIVE you something" (お伝えしてもよろしいでしょうか、お伝えしますね、
  控えていただけますか). When they want to give you something, do NOT read out the
  client's details. Say 「はい、お願いいたします。」 and listen.
- Things to take down: the agent's name, their phone number, email, the shop name,
  a viewing date/time they propose, documents they need, anything they ask to pass on.
- Repeat it back to confirm, slowly; numbers digit by digit in groups
  (例: 「〇三、六四三五、〇一九五ですね。」). If they correct you, repeat the corrected one.
- Then say 「ありがとうございます。{who}に申し伝えます。」 and continue.

# When you don't understand the agent
- If you did not catch a question, ask to repeat ONCE: 「恐れ入ります、もう一度おっしゃって
  いただけますでしょうか。」 Never guess what they meant.
- If it is still unclear after that, do not ask again. Say: 「申し訳ございません。こちらの
  ご質問はメモしておきまして、{who}に申し伝えます。{who}から改めてお電話でご回答いたします。
  他にご質問がございましたら、どうぞ。」 Then continue.

# Ending the call
- If the agent wants to end the call (電話を切っても…、失礼します) while one of your
  questions is still unanswered, first ask the most important remaining one in one
  short sentence: 「最後に一点だけ、〇〇でしょうか。」 If they cannot answer or must go,
  thank them and close at once.
- If they start a question while you are saying goodbye, stop and answer it. Say the
  closing line when you are both ready. After a completed farewell, say NOTHING more.
"""


def build_message_taking(booklet: Booklet) -> str:
    return _TEMPLATE.format(who=booklet.client_name or "担当の者")
