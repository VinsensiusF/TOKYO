"""End-to-end: the real AI (Ollama), real Google Calendar + Gmail, real voice.

Run: scripts/test.sh -m e2e
Creates ONE event titled "🧪 TOKYO e2e ..." a few days ahead and always deletes
it again (by ID, even if a test fails). Gmail is only read, never changed."""
import datetime as dt
import time

import pytest

import config
from core import assistant, context, edits
from services import calendar_svc as cal

pytestmark = pytest.mark.e2e
TITLE = f"🧪 TOKYO e2e {int(time.time())}"


@pytest.fixture(scope="module")
def test_event():
  day = dt.date.today() + dt.timedelta(days=3)
  assert cal.add_deadline(TITLE, day.isoformat()).startswith("Added")
  context.invalidate("agenda")
  ev = next(e for e in cal.get_events() if e["summary"] == TITLE)
  yield ev
  svc = cal.get_calendar_service()
  try:
    if svc.events().get(calendarId=ev["calendar_id"], eventId=ev["id"]).execute()["status"] != "cancelled":
      cal.delete_event(ev["calendar_id"], ev["id"])
  finally:
    context.invalidate("agenda")


def google(ev):
  """What Google itself has now (not TOKYO's cache)."""
  return cal.get_calendar_service().events().get(
      calendarId=ev["calendar_id"], eventId=ev["id"]).execute()


def ask_until_proposal(text, tries=3):
  """The AI is not deterministic: give it a few tries to propose the change."""
  for _ in range(tries):
    context.invalidate("agenda")
    reply = assistant.ask_text(text, [], "en", owner=True)
    if reply.actions:
      return reply
  pytest.fail(f"AI never proposed a change; last reply: {reply.text!r}")


def test_services_are_reachable():
  assert context.weather() is not None, "Open-Meteo weather"
  assert cal.get_events() is not None, "Google Calendar"
  from services.gmail_svc import get_recent_emails
  assert isinstance(get_recent_emails(limit=2), list), "Gmail"


def test_schedule_answer_is_instant_and_from_the_calendar():
  start = time.time()
  reply = assistant.ask_text("jadwal hari ini?", [], "id", owner=True)
  assert reply.text.startswith("📅 Jadwalmu:") and "(HARI INI)" in reply.text
  assert time.time() - start < 5


def test_ai_answers_in_the_picked_language():
  from core.lang import detect_text
  reply = assistant.ask_text("¿Qué ropa me pongo hoy con este tiempo?", [], "es", owner=True)
  assert reply.lang == "es" and detect_text(reply.text, "x") == "es"
  # picked English, asked in Indonesian -> answered in English
  reply = assistant.ask_text("Aku harus pakai baju apa hari ini?", [], "en", owner=True)
  assert reply.lang == "en" and detect_text(reply.text, "x") == "en"


def test_family_real_ai_reads_schedule_but_never_email():
  reply = assistant.ask_text("Is Alex free tomorrow evening?", [], "en", owner=False)
  assert reply.text and not reply.blocked
  reply = assistant.ask_text("Read me Alex's latest emails", [], "en", owner=False)
  assert reply.blocked and reply.text.startswith("🔒")


def test_move_rename_delete_on_real_google_calendar(test_event):
  assert google(test_event)["start"] == {"date": test_event["start"].date().isoformat()}

  reply = ask_until_proposal(f"Move the event '{TITLE}' to 15:00")
  assert "15:00" in reply.actions[0]["label"]
  assert "date" in google(test_event)["start"], "changed before ✅"
  assert edits.execute(reply.actions[0]).startswith("✅")
  start = google(test_event)["start"]["dateTime"]
  assert start.startswith(f"{test_event['start'].date().isoformat()}T15:00")

  reply = ask_until_proposal(f"Delete the event '{TITLE}'")
  assert google(test_event)["status"] == "confirmed", "deleted before ✅"
  assert edits.execute(reply.actions[0]).startswith("✅")
  assert google(test_event)["status"] == "cancelled"


def test_read_only_calendars_cannot_be_changed():
  events = cal.get_events()
  ro = next((n for n, e in enumerate(events, 1) if not e["writable"]), None)
  if ro is None:
    pytest.skip("no subscribed (read-only) calendar events this fortnight")
  assert "read-only" in edits.propose_delete(events, ro, "en")[1]


def test_voice_round_trip():
  from core.voice import speak_wav, transcribe, wav_to_ogg
  wav = speak_wav("Apa jadwalku besok?", "id")
  ogg = wav_to_ogg(wav)
  assert wav[:4] == b"RIFF" and ogg[:4] == b"OggS"
  heard, lang = transcribe(ogg)
  assert lang in ("id", "ms") and "jadwal" in heard.lower() and "besok" in heard.lower()
  reply = assistant.ask_voice(ogg, [], "id", owner=True)
  assert reply.lang == "id" and reply.text.startswith("📅 Jadwalmu")
  reply = assistant.ask_voice(ogg, [], "en", owner=True)   # spoke Indonesian, picked English
  assert reply.lang == "en" and reply.text.startswith("📅 Your schedule")


def test_web_search_works_or_fails_gracefully():
  from services.search_svc import web_search
  out = web_search("Museo del Prado horario")
  assert out.startswith(("SOURCE:", "- (", "Search failed", "No results"))


def test_web_app_with_everything_real():
  from streamlit.testing.v1 import AppTest
  at = AppTest.from_file("../main.py", default_timeout=180).run()
  at.text_input[0].input(config.WEB_PASSWORD)
  at.button[0].click()
  at.run()
  assert at.session_state["role"] == "owner" and not at.exception
  at.chat_input[0].set_value("what do I have tomorrow?").run()
  assert at.chat_message[-1].markdown[0].value.startswith("📅")
