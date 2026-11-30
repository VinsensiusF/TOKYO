"""The one kitchen both serving windows (web + Telegram) order from."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import config
from core import context, edits, perf
from core.brain import TokyoBrain
from core.dates import days_asked, is_schedule_question
from core.intents import (is_email_question, strip_intent, wants_calendar_change,
                          wants_search)
from core.i18n import valid
from core.voice import speak_wav, transcribe, wav_to_ogg
from services.calendar_svc import add_deadline, format_agenda
from services.gmail_svc import format_emails, get_recent_emails
from services.search_svc import web_search

MAX_INPUT = 1000  # characters; longer messages are cut (huge prompts stall the CPU)

NOT_HEARD = {
    "id": "Maaf, suaramu nggak kedengeran. Coba lagi?",
    "en": "Sorry, I couldn't hear that. Try again?",
    "es": "Perdona, no te he oído bien. ¿Otra vez?",
}
SCHEDULE_INTRO = {"id": "📅 Jadwalmu:", "en": "📅 Your schedule:", "es": "📅 Tu horario:"}
GUEST_SCHEDULE_INTRO = {"id": "📅 Jadwal {}:", "en": "📅 {}'s schedule:",
                        "es": "📅 Horario de {}:"}
LOCKED = {
    "id": "🔒 Maaf, hanya {} yang bisa membuka email atau mengubah jadwal. "
          "Tapi aku bisa kasih tahu jadwalnya!",
    "en": "🔒 Sorry, only {} can read email or change the schedule. "
          "But I can tell you what's on the schedule!",
    "es": "🔒 Lo siento, solo {} puede leer el correo o cambiar la agenda. "
          "¡Pero puedo decirte qué tiene en su horario!",
}

TOOLS = [
    {"type": "function", "function": {
        "name": "add_deadline",
        "description": "Add an all-day agenda item or deadline to the user's Google Calendar.",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string"},
            "due_date": {"type": "string", "description": "YYYY-MM-DD"}},
            "required": ["title", "due_date"]}}},
    {"type": "function", "function": {
        "name": "delete_event",
        "description": ("Prepare deleting ONE existing event. The user must confirm "
                        "with a button before anything is deleted."),
        "parameters": {"type": "object", "properties": {
            "event": {"type": "integer", "description": "n from [#n] in CALENDAR"}},
            "required": ["event"]}}},
    {"type": "function", "function": {
        "name": "edit_event",
        "description": ("Prepare changing ONE existing event: rename it or move it to "
                        "another date/time. Fill only what changes. The user must "
                        "confirm with a button before anything changes."),
        "parameters": {"type": "object", "properties": {
            "event": {"type": "integer", "description": "n from [#n] in CALENDAR"},
            "new_title": {"type": "string",
                          "description": "ONLY if the user asks to rename; else leave out"},
            "new_date": {"type": "string", "description": "YYYY-MM-DD"},
            "new_start": {"type": "string", "description": "HH:MM, 24h"},
            "new_end": {"type": "string", "description": "HH:MM, 24h"}},
            "required": ["event"]}}},
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Search the internet for facts you don't know: places, opening hours, news, prices.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Short search query"}},
            "required": ["query"]}}},
]


def _add_deadline(title: str, due_date: str) -> str:
  result = add_deadline(title, due_date)
  context.invalidate("agenda")  # next answer sees the new event
  return result


brain = TokyoBrain(TOOLS, {"add_deadline": _add_deadline, "web_search": web_search})
# Guests get a brain that physically cannot write the calendar: no tool, no handler.
guest_brain = TokyoBrain([t for t in TOOLS if t["function"]["name"] == "web_search"],
                         {"web_search": web_search})


@dataclass
class Reply:
  text: str
  lang: str
  heard: str | None = None  # transcript, for voice input
  blocked: bool = False     # family asked for email or a calendar change
  actions: list = field(default_factory=list)  # owner: edits waiting for ✅


def _owner_handlers(lang: str, actions: list) -> dict:
  """Edit/delete tools only *propose*; proposals go to `actions` for the ✅ button."""
  def offer(result) -> str:
    action, error = result
    if error:
      return error
    actions.append(action)
    return (f"PREPARED, NOT DONE YET:\n{action['label']}\n"
            "Briefly tell the user what will change and to tap the confirm button below.")

  def delete_event(event, **_):
    return offer(edits.propose_delete(context.events(), event, lang))

  def edit_event(event, new_title=None, new_date=None, new_start=None, new_end=None, **_):
    # Small models often "rename" while moving by copying a shortened title:
    # ignore a new title that is just (part of) the old one.
    events = context.events() or []
    try:
      old = events[int(str(event).lstrip("#")) - 1]["summary"].casefold()
    except (ValueError, IndexError):
      old = ""
    if new_title and old and new_title.strip().casefold() in old:
      new_title = None
    return offer(edits.propose_edit(context.events(), event, lang,
                                    new_title, new_date, new_start, new_end))

  return {**brain.handlers, "delete_event": delete_event, "edit_event": edit_event}


def _llm(text: str, history: list, lang: str, owner: bool, extra: str = "",
         tools: bool = True, refs: bool = False, actions: list | None = None) -> str:
  prompt = context.build_system_prompt(lang, text, extra, owner, refs)
  if not owner:
    return guest_brain.generate_response(prompt, history, text, use_tools=tools)
  handlers = _owner_handlers(lang, actions if actions is not None else [])
  return brain.generate_response(prompt, history, text, use_tools=tools, handlers=handlers)


def _search(text: str, history: list) -> tuple[str, str]:
  """LLM writes the query; if that finds nothing, retry with a code-cleaned query."""
  query = brain.rewrite_query(history, text)
  with perf.span("web_search"):
    results = web_search(query)
  if results.startswith(("Search failed", "No results")):
    time.sleep(1)  # DDG dislikes rapid repeats
    query = strip_intent(text)
    with perf.span("web_search"):
      results = web_search(query)
  logging.info("Web search: %s", query)
  return query, results


def _locked(text: str, owner: bool) -> bool:
  return not owner and (is_email_question(text) or wants_calendar_change(text))


def _answer(text: str, history: list, lang: str, owner: bool, actions: list) -> str:
  """Code routes by intent; the LLM only writes the final answer.
  Order matters: explicit 'search' beats 'jadwal' ("cari jadwal misa...").
  Guests are stopped in code, before the LLM, so no prompt can talk past it."""
  if _locked(text, owner):
    perf.route("blocked")
    return LOCKED[lang].format(config.OWNER_NAME)

  if is_email_question(text):
    perf.route("email")
    try:
      with perf.span("gmail"):
        emails = format_emails(get_recent_emails())
    except Exception as e:  # no Gmail permission yet, token expired...
      logging.warning("Gmail unavailable: %s", e)
      emails = "GMAIL NOT CONNECTED. Tell the user the Gmail connection failed."
    return _llm(text, history, lang, owner, f"\nEMAILS (last 2 days):\n{emails}\n",
                tools=False)

  if owner and wants_calendar_change(text):  # add / edit / delete: tools + [#n] refs
    perf.route("edit")
    return _llm(text, history, lang, owner, refs=True, actions=actions)

  if wants_search(text):
    perf.route("search")
    query, results = _search(text, history)
    return _llm(text, history, lang, owner,
                f"\nWEB RESULTS for '{query}':\n{results}\n", tools=False)

  events = context.events()
  if events is not None and is_schedule_question(text):
    perf.route("schedule")
    intro = (SCHEDULE_INTRO[lang] if owner
             else GUEST_SCHEDULE_INTRO[lang].format(config.OWNER_NAME))
    return f"{intro}\n{format_agenda(events, days_asked(text), lang)}"

  perf.route("ai")
  return _llm(text, history, lang, owner, actions=actions)


def ask_text(text: str, history: list, lang: str, owner: bool = False) -> Reply:
  """`lang` = the language the user picked: TOKYO answers in it, whatever
  language the message is written in (all three are understood)."""
  text = text.strip()[:MAX_INPUT]
  lang = valid(lang, config.DEFAULT_LANG)
  actions: list = []
  with perf.request("text", lang=lang, owner=owner):
    answer = _answer(text, history, lang, owner, actions)
  return Reply(answer, lang, blocked=_locked(text, owner), actions=actions)


def ask_voice(audio: bytes, history: list, lang: str, owner: bool = False) -> Reply:
  lang = valid(lang, config.DEFAULT_LANG)
  actions: list = []
  with perf.request("voice", lang=lang, owner=owner):
    heard, _spoken = transcribe(audio)  # Whisper still hears any of the languages
    heard = heard[:MAX_INPUT]
    if not heard:
      perf.route("not_heard")
      return Reply(NOT_HEARD[lang], lang, "")
    answer = _answer(heard, history, lang, owner, actions)
  return Reply(answer, lang, heard, _locked(heard, owner), actions)


def speak(reply: Reply, fmt: str = "wav") -> bytes:
  """Spoken reply: "wav" for the browser, "ogg" for Telegram voice notes."""
  with perf.request("speak", lang=reply.lang):
    perf.route(fmt)
    wav = speak_wav(reply.text, reply.lang)
    return wav_to_ogg(wav) if fmt == "ogg" else wav