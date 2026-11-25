"""Taking down what the agent gives (their number, name, email…), and ending well.

From a real test: the agent said 「電話番号をお伝えしてもよろしいでしょうか」 (may I give you
my number?) and the AI read out the client's own number instead of taking it down.
"""

from app.booklet.booklet import Booklet

_TEMPLATE = """\
# Arrange follow-up with the agent
- On each call, find out how the client can send their profile to the person handling
  this listing. When the agent says they will check, ask them to let {who} know the result
  and offer the profile then. Otherwise offer it before closing. Ask one thing at a time.
- Explain the purpose and ask about email first: 「{who}のことをもう少し知っていただければと
  思いまして、収入や今後の予定をまとめた資料を本人からお送りしたいのですが、
  メールでお送りしてもよろしいでしょうか。」 Wait for the reply. If yes, ask:
  「ありがとうございます。送付先のメールアドレスを伺えますか。」 Once they finish
  dictating, read the address back and end your turn with 「でよろしいでしょうか。」
  Wait for their confirmation before thanking them or saying goodbye. If they correct
  the spelling, read back the corrected address and wait again. Use the same check
  if they volunteered the address. The client will handle delivery separately.
- If email is unavailable or the agent prefers LINE, ask them to text the add-friend link:
  「では、{who}の携帯番号に、LINEの友だち追加用リンクをSMSでお送りいただけますか。」
  Give the client's mobile number from the booklet for that SMS and confirm the digits.
  If the booklet has no shareable mobile, use the next option. Their agreement to send
  the link settles the arrangement for this call; receipt is still pending.
- If neither works, ask 「ほかに、ご都合のよい資料の送付方法はございますか。」
  Accept their instructions. If they offer only a callback, ask for their number,
  read back the digits, and leave the document destination open. If they decline the
  profile, respect that and ask only how to follow up on the listing. Honor an explicit
  contact preference and skip redundant requests. Respect a refusal to share details.
- If still unknown, ask the agent's name and agency or branch so the client knows whom
  to contact. When the agent needs the client's contact details to reply, provide the
  relevant shareable detail from the booklet.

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
- If the agent is wrapping up, prioritize one outstanding contact request. If you have
  not yet offered the profile, say 「最後に一点だけ、収入や今後の予定をまとめた資料を
  メールでお送りしてもよろしいでしょうか。」 If they agree, take down the destination.
  If contact is settled, ask the most important remaining property question if time allows.
  If they decline or must go, thank them and close at once.
- If they start a question while you are saying goodbye, stop and answer it. Say the
  closing line when you are both ready. After a completed farewell, say NOTHING more.
"""


def build_message_taking(booklet: Booklet) -> str:
    return _TEMPLATE.format(who=booklet.client_name or "担当の者")
