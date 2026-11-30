"""TOKYO on Telegram. Uses long polling, so it needs no domain or open port.

Who may talk to it:
- owner  (chat ID in ALLOWED_CHAT_IDS): everything, and approves family
- family (approved by the owner with a button): the owner's schedule only
- anyone else: nothing; their first message asks the owner for approval
"""
from __future__ import annotations

import asyncio
import functools
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)

import config
from core import activity, assistant, family
from core.voice import wav_to_ogg

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("tokyo.bot")
OWNER = config.OWNER_NAME


def _role(update: Update) -> str | None:
  chat = update.effective_chat
  if chat is None:
    return None
  if chat.id in config.ALLOWED_CHAT_IDS:
    return "owner"
  # Family only in private chats: approving a group would let anyone in it see.
  if chat.type == "private" and family.status(chat.id) == "approved":
    return "family"
  return None


async def _stranger(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
  """Unknown chat: ask the owner (once) whether to let them in."""
  chat, user = update.effective_chat, update.effective_user
  if chat is None or chat.type != "private" or update.effective_message is None:
    return  # never answer in groups or channels
  if not config.ALLOWED_CHAT_IDS:
    await update.effective_message.reply_text(
        f"TOKYO isn't set up yet. Owner: put {chat.id} in ALLOWED_CHAT_IDS in .env.")
    return
  status = family.status(chat.id)
  if status == "denied":
    return  # stay silent: no feedback for people the owner turned down
  if status == "pending":
    await update.effective_message.reply_text(f"⏳ Still waiting for {OWNER} to approve you.")
    return

  name = user.full_name if user else "Someone"
  if user and user.username:
    name += f" (@{user.username})"
  family.set_status(chat.id, "pending", name)
  activity.log("requested", name, "Telegram")
  buttons = InlineKeyboardMarkup([[
      InlineKeyboardButton("✅ Approve", callback_data=f"fam:approve:{chat.id}"),
      InlineKeyboardButton("❌ Deny", callback_data=f"fam:deny:{chat.id}"),
  ]])
  for owner_id in config.ALLOWED_CHAT_IDS:
    try:
      await ctx.bot.send_message(
          owner_id,
          f"🔔 {name} wants to see your schedule on TOKYO.\n"
          f"Telegram ID: {chat.id}\n\n"
          "⚠️ Telegram names can be faked. Only approve if you're expecting this person.",
          reply_markup=buttons)
    except Exception as e:
      log.warning("Could not notify owner %s: %s", owner_id, e)
  await update.effective_message.reply_text(
      f"🔒 This is {OWNER}'s private assistant. I've asked {OWNER} to let you in; "
      "I'll message you here once you're approved.")


def members_only(handler):
  """Runs the handler only for owner/family; strangers go to the approval flow."""
  @functools.wraps(handler)
  async def wrapped(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    role = _role(update)
    if role is None:
      await _stranger(update, ctx)
      return
    await handler(update, ctx, role == "owner")
  return wrapped


def _who(update: Update) -> str:
  """The name the owner approved them under (can't be changed by them later)."""
  saved = family.approved().get(str(update.effective_chat.id))
  user = update.effective_user
  return saved or (user.full_name if user else str(update.effective_chat.id))


def _log_family(update: Update, owner: bool, text: str, reply: assistant.Reply) -> None:
  if not owner:
    activity.log("blocked" if reply.blocked else "asked", _who(update), "Telegram", text)


def owner_only(handler):
  @functools.wraps(handler)
  async def wrapped(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if _role(update) == "owner":
      await handler(update, ctx)
  return wrapped


# --- Chat ---

def _state(ctx: ContextTypes.DEFAULT_TYPE):
  data = ctx.chat_data
  return data.setdefault("history", []), data.get("lang", config.DEFAULT_LANG)


def _remember(ctx, user_text: str, reply: assistant.Reply) -> None:
  history = ctx.chat_data.setdefault("history", [])
  history += [{"role": "user", "content": user_text},
              {"role": "assistant", "content": reply.text}]
  del history[:-12]
  ctx.chat_data["lang"] = reply.lang


async def _send_voice(update: Update, reply: assistant.Reply) -> None:
  await update.effective_chat.send_action(ChatAction.RECORD_VOICE)
  ogg = await asyncio.to_thread(lambda: wav_to_ogg(assistant.speak(reply)))
  await update.effective_message.reply_voice(voice=ogg)


@members_only
async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE, owner: bool):
  text = update.message.text
  history, lang = _state(ctx)
  await update.effective_chat.send_action(ChatAction.TYPING)
  reply = await asyncio.to_thread(assistant.ask_text, text, list(history), lang, owner)
  _log_family(update, owner, text, reply)
  _remember(ctx, text, reply)
  await update.message.reply_text(reply.text)
  if ctx.chat_data.get("voice_always"):
    await _send_voice(update, reply)


@members_only
async def on_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE, owner: bool):
  history, lang = _state(ctx)
  await update.effective_chat.send_action(ChatAction.TYPING)
  file = await (update.message.voice or update.message.audio).get_file()
  audio = bytes(await file.download_as_bytearray())
  reply = await asyncio.to_thread(assistant.ask_voice, audio, list(history), lang, owner)
  _log_family(update, owner, f"🎙️ {reply.heard or '(not heard)'}", reply)
  if reply.heard:
    _remember(ctx, reply.heard, reply)
    await update.message.reply_text(f"🎙️ {reply.heard}\n\n{reply.text}")
  else:
    await update.message.reply_text(reply.text)
  await _send_voice(update, reply)  # talk to it -> it talks back


@members_only
async def cmd_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE, owner: bool):
  ctx.chat_data["voice_always"] = not ctx.chat_data.get("voice_always")
  state = "ON" if ctx.chat_data["voice_always"] else "OFF"
  await update.message.reply_text(f"🔊 Voice replies for text messages: {state}")


@members_only
async def cmd_reset(update: Update, ctx: ContextTypes.DEFAULT_TYPE, owner: bool):
  ctx.chat_data["history"] = []
  await update.message.reply_text("🧹 Memory cleared.")


@members_only
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE, owner: bool):
  if owner:
    intro = ("⚡ TOKYO online (owner). Type or send a voice note in Indonesian, "
             "English or Spanish. /family manages who can see your schedule, "
             "/activity shows what they asked.")
  else:
    intro = (f"⚡ Hi! I'm TOKYO, {OWNER}'s assistant. Ask me about {OWNER}'s "
             "schedule, e.g. \"what's on tomorrow?\"")
  await update.message.reply_text(
      f"{intro}\n/voice toggles spoken replies for text, /reset clears memory.")


async def cmd_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
  """Anyone may see their own chat ID: the owner needs it for ALLOWED_CHAT_IDS."""
  if update.effective_chat.type == "private":
    await update.message.reply_text(f"Chat ID: {update.effective_chat.id}")


# --- Family management (owner only) ---

async def on_decision(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
  """The owner tapped ✅ Approve or ❌ Deny on an access request."""
  query = update.callback_query
  if _role(update) != "owner":
    await query.answer("Only the owner can do this.")
    return
  _, action, chat_id = query.data.split(":")
  chat_id = int(chat_id)
  approved = action == "approve"
  name = family.set_status(chat_id, "approved" if approved else "denied")
  activity.log("approved" if approved else "denied", name or str(chat_id), "Telegram")
  await query.answer()
  await query.edit_message_text(
      f"{'✅ Approved' if approved else '❌ Denied'}: {name} (ID {chat_id})\n"
      "/family shows everyone who has access.")
  if approved:
    try:
      await ctx.bot.send_message(
          chat_id, f"✅ {OWNER} let you in! Ask me about {OWNER}'s schedule, "
                   "e.g. \"what's on tomorrow?\"\n"
                   f"ℹ️ {OWNER} can see the questions you ask here.")
    except Exception as e:
      log.warning("Could not notify %s: %s", chat_id, e)


@owner_only
async def cmd_family(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
  people = family.approved()
  if not people:
    await update.message.reply_text(
        "Nobody has access yet. When someone messages me, you'll get an Approve button.")
    return
  lines = [f"• {name} — /remove_{cid}" for cid, name in people.items()]
  await update.message.reply_text(
      "👨‍👩‍👧 Can see your schedule:\n" + "\n".join(lines) +
      "\n\nTap a /remove link to take away access. /activity shows what they asked.")


@owner_only
async def cmd_remove(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
  """/remove_123 (tap from /family) or /remove 123."""
  raw = update.message.text.split("@")[0]
  arg = raw.split("_", 1)[1] if "_" in raw else (ctx.args[0] if ctx.args else "")
  if not arg.lstrip("-").isdigit():
    await update.message.reply_text("Use /family and tap a /remove link.")
    return
  name = family.set_status(int(arg), None)  # forgotten: they must ask again
  activity.log("removed", name or arg, "Telegram")
  await update.message.reply_text(f"🚫 Removed {name or arg}. They'd need your approval again.")


@owner_only
async def cmd_activity(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
  """/activity = last 15 entries, /activity 50 = last 50."""
  n = int(ctx.args[0]) if ctx.args and ctx.args[0].isdigit() else 15
  text = "👀 Family activity (newest last):\n\n" + activity.format_recent(min(n, 100))
  for i in range(0, len(text), 4000):  # Telegram's message size limit
    await update.message.reply_text(text[i:i + 4000])


async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE):
  log.exception("Handler error", exc_info=ctx.error)
  if isinstance(update, Update) and update.effective_message and _role(update):
    # Error details can leak internals: show them to the owner only.
    detail = f": {type(ctx.error).__name__}: {ctx.error}" if _role(update) == "owner" else ""
    await update.effective_message.reply_text(f"⚠️ Something went wrong{detail}")


def main():
  if not config.TELEGRAM_TOKEN:
    raise SystemExit("TELEGRAM_TOKEN is missing in .env")
  app = Application.builder().token(config.TELEGRAM_TOKEN).build()
  app.add_handler(CommandHandler("start", cmd_start))
  app.add_handler(CommandHandler("voice", cmd_voice))
  app.add_handler(CommandHandler("reset", cmd_reset))
  app.add_handler(CommandHandler("id", cmd_id))
  app.add_handler(CommandHandler("family", cmd_family))
  app.add_handler(CommandHandler("remove", cmd_remove))
  app.add_handler(CommandHandler("activity", cmd_activity))
  app.add_handler(MessageHandler(filters.Regex(r"^/remove_-?\d+"), cmd_remove))
  app.add_handler(CallbackQueryHandler(on_decision, pattern=r"^fam:"))
  app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
  app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
  app.add_error_handler(on_error)
  app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
  main()
