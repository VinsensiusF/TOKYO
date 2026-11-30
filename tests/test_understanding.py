"""Language, dates and intent detection: the code that decides what a message is."""
import datetime as dt

import pytest

from conftest import event
from core.dates import days_asked, is_schedule_question
from core.intents import is_email_question, strip_intent, wants_calendar_change, wants_search
from core.lang import detect_text, normalize
from services.calendar_svc import MADRID, format_agenda, on_day

TODAY = dt.datetime.now(MADRID).date()


@pytest.mark.parametrize("text,expected", [
    ("apa jadwalku besok?", "id"), ("what do I have today", "en"),
    ("qué tengo mañana", "es"), ("ok", "en"), ("👍", "en"),
    ("Cek emailku dong", "id"), ("¿Hay clase el lunes?", "es"),
])
def test_language_detection(text, expected):
  assert detect_text(text, fallback="en") == expected


def test_language_aliases_and_unknown_codes():
  assert normalize("ms", "en") == "id"   # Malay -> Indonesian voice
  assert normalize("ca", "en") == "es"   # Catalan -> Spanish
  assert normalize("fr", "id") == "id"   # unsupported -> fallback
  assert normalize(None, "es") == "es"


@pytest.mark.parametrize("text,offsets", [
    ("jadwal hari ini", [0]), ("besok ada kelas?", [1]), ("lusa?", [2]),
    ("pasado mañana", [2]), ("¿qué tengo mañana?", [1]), ("esta mañana", [0]),
    ("tomorrow and the day after tomorrow", [1, 2]),
])
def test_relative_days(text, offsets):
  assert days_asked(text) == [TODAY + dt.timedelta(days=o) for o in offsets]


def test_weekday_names_point_to_next_occurrence():
  for text in ("jumat", "friday", "viernes"):
    (day,) = days_asked(f"ada apa {text}?")
    assert day.weekday() == 4 and 0 <= (day - TODAY).days < 7


def test_minggu_alone_means_week_not_sunday():
  assert len(days_asked("jadwal minggu ini")) == 7
  assert days_asked("hari minggu")[0].weekday() == 6


@pytest.mark.parametrize("text", ["jadwal minggu depan", "next week?", "la semana que viene",
                                  "la próxima semana"])
def test_next_week_is_monday_to_sunday_of_next_week(text):
  days = days_asked(text)
  assert len(days) == 7 and days[0].weekday() == 0 and days[0] > TODAY
  assert (days[0] - TODAY).days <= 7


def test_no_day_mentioned_gives_the_week():
  assert days_asked("any deadlines?") == [TODAY + dt.timedelta(days=i) for i in range(7)]


@pytest.mark.parametrize("text,expected", [
    ("jadwal besok?", True), ("what classes do I have", True), ("¿qué tengo hoy?", True),
    ("apa jadwalku besok?", True), ("kelasnya jam berapa?", True), ("ada kuliahmu hari ini?", True),
    ("tambah agenda besok", False),   # add -> goes to the AI tool, not a listing
    ("how's the weather", False),
])
def test_schedule_questions(text, expected):
  assert is_schedule_question(text) is expected


@pytest.mark.parametrize("text,expected", [
    ("cek emailku", True), ("any new mail?", True), ("revisa mi correo", True),
    ("what's in my inbox", True), ("jadwal besok", False),
])
def test_email_questions(text, expected):
  assert is_email_question(text) is expected


@pytest.mark.parametrize("text,expected", [
    ("cari jam buka Prado", True), ("google opening hours Prado", True),
    ("search for news", True), ("tambahkan ke google calendar besok", False),
    ("add exam to my Google Calendar", False), ("jadwal besok", False),
])
def test_search_requests(text, expected):
  assert wants_search(text) is expected


@pytest.mark.parametrize("text,expected", [
    ("tambahkan rapat besok", True), ("hapus kelas besok", True),
    ("move friday's meeting to 3pm", True), ("borra la clase del lunes", True),
    ("bikin acara baru hari jumat", True), ("create an event on friday", True),
    ("crea un evento el viernes", True), ("rename the gym session", True),
    # asking ABOUT a change is not a change request
    ("apakah kelasnya dibatalkan?", False), ("is his class cancelled?", False),
    ("what should I put on today?", False), ("jadwal buat besok?", False),
])
def test_calendar_change_requests(text, expected):
  assert wants_calendar_change(text) is expected


def test_strip_intent_keeps_the_subject():
  assert strip_intent("Tolong cari jadwal misa di Almudena?") == "jadwal misa di Almudena"
  assert strip_intent("google jam buka Prado") == "jam buka Prado"


def test_multi_day_events_show_on_every_day_they_cover():
  trip = event("Exam week", days=-1, all_day=True, span=4)      # started yesterday
  assert not on_day(trip, TODAY - dt.timedelta(days=2))
  assert on_day(trip, TODAY) and on_day(trip, TODAY + dt.timedelta(days=2))
  assert not on_day(trip, TODAY + dt.timedelta(days=3))         # end is exclusive
  assert "Exam week" in format_agenda([trip], [TODAY], "en")


def test_timed_event_ending_at_midnight_stays_on_its_day():
  late = event("Party", start="21:00", end="23:00")
  late["end"] = dt.datetime.combine(TODAY + dt.timedelta(days=1), dt.time(), MADRID)
  assert on_day(late, TODAY) and not on_day(late, TODAY + dt.timedelta(days=1))


def test_agenda_format_in_each_language():
  evs = [event("TECH TRENDS", start="16:00", end="17:50")]
  assert "16:00-17:50 TECH TRENDS" in format_agenda(evs, [TODAY], "en")
  assert "(HARI INI)" in format_agenda(evs, [TODAY], "id")
  assert "sin eventos" in format_agenda([], [TODAY], "es")
  assert "NOT CONNECTED" in format_agenda(None, [TODAY], "en")


def test_agenda_refs_only_when_asked_and_mark_read_only():
  evs = [event("Gym", n=1), event("Campus class", writable=False, n=2)]
  plain = format_agenda(evs, [TODAY], "en")
  assert "[#" not in plain and "read-only" not in plain
  refs = format_agenda(evs, [TODAY], "en", refs=True)
  assert "[#1]" in refs and "[#2]" in refs and "Campus class (read-only)" in refs
