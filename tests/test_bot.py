"""Telegram bot, driven with fake updates (no network, no real AI)."""
import asyncio
from types import SimpleNamespace as NS
from unittest import mock

import pytest

import bot
from conftest import MOM_ID, OWNER_ID, STRANGER_ID, event
from core import activity, assistant, family


class Chat:
  """Collects everything the bot sends, per chat."""

  def __init__(self):
    self.out = []

  def update(self, chat_id, text="jadwal besok?", ctype="private", name="Mom",
             username=None, edited=False, voice=None):
    async def reply_text(t, **k):
      self.out.append((chat_id, t, k.get("reply_markup")))
    msg = NS(text=text, voice=voice, audio=None, reply_text=reply_text,
             reply_voice=mock.AsyncMock())
    return NS(effective_chat=NS(id=chat_id, type=ctype, send_action=mock.AsyncMock()),
              effective_user=NS(full_name=name, username=username),
              effective_message=msg, message=None if edited else msg, callback_query=None)

  def press(self, chat_id, data):
    q = NS(data=data, answer=mock.AsyncMock(), edit_message_text=mock.AsyncMock(),
           edit_message_reply_markup=mock.AsyncMock())
    return NS(effective_chat=NS(id=chat_id, type="private"), callback_query=q,
              effective_message=None), q

  def to(self, chat_id):
    return [t for c, t, _ in self.out if c == chat_id]


@pytest.fixture
def tg(monkeypatch):
  chat = Chat()

  async def send_message(chat_id, text, reply_markup=None):
    chat.out.append((chat_id, text, reply_markup))
  ctx = NS(bot=NS(send_message=send_message), chat_data={}, args=None)
  calls = []

  def fake_ask(text, history, lang, owner):
    calls.append((text, owner))
    return assistant.Reply(f"answer(owner={owner})", "en", blocked=text.startswith("cek email"))
  monkeypatch.setattr(assistant, "ask_text", fake_ask)
  run = lambda coro: asyncio.run(coro)  # noqa: E731
  return chat, ctx, calls, run


def approve(chat, ctx, run, chat_id=MOM_ID):
  run(bot.on_text(chat.update(chat_id, "halo"), ctx))
  upd, q = chat.press(OWNER_ID, f"fam:approve:{chat_id}")
  run(bot.on_decision(upd, ctx))
  return q


def test_stranger_gets_nothing_until_approved(tg):
  chat, ctx, calls, run = tg
  run(bot.on_text(chat.update(MOM_ID, "jadwal besok?", username="mom"), ctx))
  assert calls == [] and family.status(MOM_ID) == "pending"
  assert "asked" in chat.to(MOM_ID)[0]
  owner_msg = [x for x in chat.out if x[0] == OWNER_ID][0]
  assert "Mom (@mom) wants to see your schedule" in owner_msg[1] and owner_msg[2] is not None
  run(bot.on_text(chat.update(MOM_ID), ctx))
  assert "Still waiting" in chat.to(MOM_ID)[-1] and calls == []


def test_owner_approves_and_family_gets_family_answers(tg):
  chat, ctx, calls, run = tg
  approve(chat, ctx, run)
  assert "let you in" in chat.to(MOM_ID)[-1] and "can see the questions" in chat.to(MOM_ID)[-1]
  run(bot.on_text(chat.update(MOM_ID, "jadwal besok?"), ctx))
  run(bot.on_text(chat.update(OWNER_ID, "jadwal besok?"), ctx))
  assert calls == [("jadwal besok?", False), ("jadwal besok?", True)]


def test_only_owner_can_press_approve(tg):
  chat, ctx, calls, run = tg
  run(bot.on_text(chat.update(MOM_ID), ctx))
  upd, q = chat.press(STRANGER_ID, f"fam:approve:{MOM_ID}")
  run(bot.on_decision(upd, ctx))
  assert family.status(MOM_ID) == "pending"
  q.answer.assert_awaited_with("Only the owner can do this.")


def test_denied_people_get_silence(tg):
  chat, ctx, calls, run = tg
  run(bot.on_text(chat.update(MOM_ID), ctx))
  upd, _ = chat.press(OWNER_ID, f"fam:deny:{MOM_ID}")
  run(bot.on_decision(upd, ctx))
  before = len(chat.to(MOM_ID))
  run(bot.on_text(chat.update(MOM_ID), ctx))
  assert len(chat.to(MOM_ID)) == before and calls == []


def test_groups_are_ignored_even_if_approved(tg):
  chat, ctx, calls, run = tg
  family.set_status(-100, "approved", "Family group")
  run(bot.on_text(chat.update(-100, ctype="group"), ctx))
  assert chat.out == [] and calls == []


def test_name_in_log_is_the_approved_one(tg):
  chat, ctx, calls, run = tg
  approve(chat, ctx, run)
  run(bot.on_text(chat.update(MOM_ID, "jadwal?", name="Totally The Owner"), ctx))
  assert activity.recent(1)[0]["who"] == "Mom"


def test_family_activity_is_logged_owner_is_not(tg):
  chat, ctx, calls, run = tg
  approve(chat, ctx, run)
  run(bot.on_text(chat.update(MOM_ID, "cek email dia"), ctx))
  run(bot.on_text(chat.update(OWNER_ID, "my own question"), ctx))
  events = [e["event"] for e in activity.recent(10)]
  assert events == ["requested", "approved", "blocked"]


def test_activity_and_family_commands_are_owner_only(tg):
  chat, ctx, calls, run = tg
  approve(chat, ctx, run)
  n = len(chat.out)
  run(bot.cmd_activity(chat.update(MOM_ID, "/activity"), ctx))
  run(bot.cmd_family(chat.update(MOM_ID, "/family"), ctx))
  assert len(chat.out) == n
  run(bot.cmd_family(chat.update(OWNER_ID, "/family"), ctx))
  assert f"/remove_{MOM_ID}" in chat.to(OWNER_ID)[-1]
  run(bot.cmd_remove(chat.update(OWNER_ID, f"/remove_{MOM_ID}@TokyoBot"), ctx))
  assert family.status(MOM_ID) is None


def test_access_request_flood_is_capped(tg, monkeypatch):
  chat, ctx, calls, run = tg
  monkeypatch.setattr(bot, "MAX_PENDING", 3)
  for i in range(10):
    run(bot.on_text(chat.update(1000 + i, name=f"bot{i}"), ctx))
  assert len([x for x in chat.out if x[0] == OWNER_ID]) == 3


def test_stranger_spam_gets_silence(tg):
  chat, ctx, calls, run = tg
  for _ in range(10):
    run(bot.on_text(chat.update(STRANGER_ID), ctx))
  assert len(chat.to(STRANGER_ID)) == 3


def test_family_rate_limit_warns_once(tg):
  chat, ctx, calls, run = tg
  approve(chat, ctx, run)
  for _ in range(30):
    run(bot.on_text(chat.update(MOM_ID, "jadwal?"), ctx))
  assert len(calls) == 20
  assert sum("Too many messages" in t for t in chat.to(MOM_ID)) == 1


def test_owner_is_never_rate_limited(tg):
  chat, ctx, calls, run = tg
  for _ in range(40):
    run(bot.on_text(chat.update(OWNER_ID, "hi"), ctx))
  assert len(calls) == 40


def test_edited_messages_work(tg):
  chat, ctx, calls, run = tg
  run(bot.on_text(chat.update(OWNER_ID, "jadwal besok?", edited=True), ctx))
  assert calls == [("jadwal besok?", True)]


def test_long_replies_are_split(tg, monkeypatch):
  chat, ctx, calls, run = tg
  monkeypatch.setattr(assistant, "ask_text", lambda *a: assistant.Reply("x" * 9000, "en"))
  run(bot.on_text(chat.update(OWNER_ID), ctx))
  sizes = [len(t) for t in chat.to(OWNER_ID)]
  assert sizes == [4000, 4000, 1000]


def test_too_long_voice_note_is_refused_without_download(tg):
  chat, ctx, calls, run = tg
  voice = NS(file_size=50_000_000, get_file=mock.AsyncMock())
  run(bot.on_voice(chat.update(OWNER_ID, voice=voice), ctx))
  voice.get_file.assert_not_awaited()
  assert "too long" in chat.to(OWNER_ID)[-1]


def test_edit_buttons_only_work_for_owner_and_once(tg, monkeypatch, calendar):
  chat, ctx, calls, run = tg
  from core import edits
  done = []
  monkeypatch.setattr(edits, "execute", lambda a: done.append(a) or "✅ Deleted: Gym")
  action, _ = edits.propose_delete([event("Gym")], 1, "en")
  monkeypatch.setattr(assistant, "ask_text",
                      lambda *a: assistant.Reply("Delete Gym?", "en", actions=[action]))
  run(bot.on_text(chat.update(OWNER_ID, "delete gym"), ctx))
  assert chat.out[-1][2] is not None   # buttons sent
  upd, q = chat.press(MOM_ID, f"ev:yes:{action['id']}")
  run(bot.on_event_confirm(upd, ctx))
  assert done == []
  upd, q = chat.press(OWNER_ID, f"ev:yes:{action['id']}")
  run(bot.on_event_confirm(upd, ctx))
  assert len(done) == 1 and "✅ Deleted: Gym" in q.edit_message_text.await_args.args[0]
  upd, q = chat.press(OWNER_ID, f"ev:yes:{action['id']}")
  run(bot.on_event_confirm(upd, ctx))
  assert len(done) == 1 and q.answer.await_args.args == ("Expired",)


def test_cancel_button_changes_nothing(tg, monkeypatch):
  chat, ctx, calls, run = tg
  from core import edits
  monkeypatch.setattr(edits, "execute", lambda a: pytest.fail("executed"))
  action, _ = edits.propose_delete([event("Gym")], 1, "en")
  ctx.chat_data["actions"] = {action["id"]: action}
  upd, q = chat.press(OWNER_ID, f"ev:no:{action['id']}")
  run(bot.on_event_confirm(upd, ctx))
  assert "Cancelled" in q.edit_message_text.await_args.args[0]


@pytest.mark.parametrize("data", ["fam:approve:notanumber", "fam:approve", "ev:yes", "ev:a:b:c"])
def test_malformed_buttons_are_rejected(tg, data):
  chat, ctx, calls, run = tg
  upd, q = chat.press(OWNER_ID, data)
  handler = bot.on_decision if data.startswith("fam") else bot.on_event_confirm
  run(handler(upd, ctx))
  q.answer.assert_awaited_with("Invalid button.")


def test_errors_show_details_to_owner_only(tg, monkeypatch):
  chat, ctx, calls, run = tg
  monkeypatch.setattr(bot, "Update", NS)   # our fake updates count as real ones
  approve(chat, ctx, run)
  ctx.error = RuntimeError("secret internal path /secrets/token.json")
  run(bot.on_error(chat.update(MOM_ID), ctx))
  run(bot.on_error(chat.update(OWNER_ID), ctx))
  run(bot.on_error(chat.update(STRANGER_ID), ctx))
  assert chat.to(MOM_ID)[-1] == "⚠️ Something went wrong"
  assert "token.json" in chat.to(OWNER_ID)[-1]
  assert chat.to(STRANGER_ID) == []


def test_bot_token_is_not_logged():
  import logging
  assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING


def test_real_bot_app_builds_with_all_handlers():
  app = bot.build_app("123456:TEST-TOKEN-not-real")
  handlers = [h for group in app.handlers.values() for h in group]
  commands = {c for h in handlers for c in getattr(h, "commands", ())}
  assert {"start", "voice", "reset", "id", "family", "remove", "activity"} <= commands
  patterns = [h.pattern.pattern for h in handlers if hasattr(h, "pattern") and h.pattern]
  assert "^fam:" in patterns and "^ev:" in patterns


# --- language --------------------------------------------------------------------

def test_language_command_switches_answers_and_messages(tg):
  chat, ctx, calls, run = tg
  seen = []
  bot.assistant.ask_text = lambda text, history, lang, owner: seen.append(lang) or assistant.Reply("ok", lang)
  run(bot.on_text(chat.update(OWNER_ID, "hi"), ctx))
  run(bot.cmd_language(chat.update(OWNER_ID, "/language"), ctx))
  assert chat.out[-1][2] is not None   # three buttons
  upd, q = chat.press(OWNER_ID, "lang:es")
  run(bot.on_language(upd, ctx))
  assert "español" in q.edit_message_text.await_args.args[0]
  run(bot.on_text(chat.update(OWNER_ID, "what's on tomorrow?"), ctx))
  run(bot.cmd_reset(chat.update(OWNER_ID, "/reset"), ctx))
  assert seen == ["en", "es"] and chat.to(OWNER_ID)[-1] == "🧹 Memoria borrada."


def test_strangers_cannot_set_a_language_and_bad_codes_are_refused(tg):
  chat, ctx, calls, run = tg
  upd, q = chat.press(STRANGER_ID, "lang:id")
  run(bot.on_language(upd, ctx))
  assert "lang" not in ctx.chat_data
  upd, q = chat.press(OWNER_ID, "lang:fr")
  run(bot.on_language(upd, ctx))
  q.answer.assert_awaited_with("Invalid button.") and "lang" not in ctx.chat_data
