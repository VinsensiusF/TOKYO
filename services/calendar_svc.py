"""Google Calendar: read all calendars (incl. subscribed campus ones) + add items.
Also owns the shared Google login (get_creds) used by Gmail."""
from __future__ import annotations

import datetime as dt
import os
import re
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import config
from core.storage import atomic_write, locked

# One token for all Google services. Changing this list requires a new login.
SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.readonly",  # read only: can't send/delete
]
MADRID = ZoneInfo(config.TZ)
IGNORE = ("last update",)  # sync markers from subscribed calendars, not real events

DAY_NAMES = {
    "id": ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
}
TAGS = {"id": ("HARI INI", "BESOK"), "en": ("TODAY", "TOMORROW"), "es": ("HOY", "MAÑANA")}
NO_EVENTS = {"id": "tidak ada acara", "en": "no events", "es": "sin eventos"}


# --- Google login (shared by Calendar + Gmail) ---

def get_creds() -> Credentials:
  creds = None
  if os.path.exists(config.GOOGLE_TOKEN):
    creds = Credentials.from_authorized_user_file(config.GOOGLE_TOKEN, SCOPES)

  if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
      # Web and bot may refresh at the same moment: lock, and write atomically,
      # so token.json can never end up half-written (= logged out).
      with locked(config.GOOGLE_TOKEN):
        creds.refresh(Request())
        atomic_write(config.GOOGLE_TOKEN, creds.to_json())
    else:
      # No browser inside Docker: fail clearly instead of trying to open one.
      raise RuntimeError(
          f"{config.GOOGLE_TOKEN} missing or invalid. Run: "
          "docker compose run --rm -p 8765:8765 web python google_login.py")
  return creds


def get_calendar_service():
  return build("calendar", "v3", credentials=get_creds(), cache_discovery=False)


# --- Write ---

def add_deadline(title: str, due_date: str) -> str:
  try:
    day = dt.date.fromisoformat(due_date)  # rejects bad dates from the LLM
    event = {
        "summary": title,
        "description": "Added by TOKYO",
        "start": {"date": day.isoformat()},
        # All-day end date is exclusive: end == start makes Google reject it.
        "end": {"date": (day + dt.timedelta(days=1)).isoformat()},
    }
    get_calendar_service().events().insert(calendarId="primary", body=event).execute()
    return f"Added '{title}' on {day.isoformat()}."
  except Exception as e:
    return f"Failed to add agenda: {e}"


def _hhmm(text: str) -> dt.time:
  try:
    h, m = text.strip().replace(".", ":").split(":")
    return dt.time(int(h), int(m))
  except Exception:
    raise ValueError(f"time must be HH:MM, got {text!r}") from None


def plan_times(start: dt.datetime, end: dt.datetime, all_day: bool,
               date: str | None = None, new_start: str | None = None,
               new_end: str | None = None) -> tuple[dt.datetime, dt.datetime, bool]:
  """New (start, end, all_day) for an edit. Moving only the date or the start
  keeps the duration; an all-day event given a time becomes a 1-hour event."""
  day = dt.date.fromisoformat(date) if date else start.date()
  if all_day and not new_start and not new_end:
    span = max(end.date() - start.date(), dt.timedelta(days=1))
    s = dt.datetime.combine(day, dt.time(), MADRID)
    return s, s + span, True
  duration = dt.timedelta(hours=1) if all_day else end - start
  s_time = _hhmm(new_start) if new_start else (dt.time(9) if all_day else start.time())
  s = dt.datetime.combine(day, s_time, MADRID)
  e = dt.datetime.combine(day, _hhmm(new_end), MADRID) if new_end else s + duration
  if e <= s:
    raise ValueError("the end time must be after the start time")
  return s, e, False


def update_event(calendar_id: str, event_id: str, title: str | None = None,
                 date: str | None = None, start: str | None = None,
                 end: str | None = None) -> None:
  """Rename and/or move one event (one occurrence, if it repeats)."""
  svc = get_calendar_service()
  ev = svc.events().get(calendarId=calendar_id, eventId=event_id).execute()
  if title:
    ev["summary"] = title
  if date or start or end:
    s0, all_day = _parse(ev["start"])
    e0, _ = _parse(ev["end"])
    s, e, all_day = plan_times(s0, e0, all_day, date, start, end)
    if all_day:
      ev["start"], ev["end"] = {"date": s.date().isoformat()}, {"date": e.date().isoformat()}
    else:
      ev["start"] = {"dateTime": s.isoformat(), "timeZone": config.TZ}
      ev["end"] = {"dateTime": e.isoformat(), "timeZone": config.TZ}
  svc.events().update(calendarId=calendar_id, eventId=event_id, body=ev).execute()


def delete_event(calendar_id: str, event_id: str) -> None:
  """Deletes one event (one occurrence, if it repeats)."""
  get_calendar_service().events().delete(calendarId=calendar_id, eventId=event_id).execute()


# --- Read ---

def _parse(t: dict) -> tuple[dt.datetime, bool]:
  """Google gives 'date' for all-day events, 'dateTime' for timed ones."""
  raw = t.get("dateTime", t.get("date"))
  if "T" not in raw:
    return dt.datetime.fromisoformat(raw).replace(tzinfo=MADRID), True
  return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(MADRID), False


def get_events(days_ahead: int = 14, limit: int = 80) -> list[dict]:
  """Events from every calendar, from the start of today, sorted, in Madrid time."""
  service = get_calendar_service()
  start_of_today = dt.datetime.now(MADRID).replace(hour=0, minute=0, second=0, microsecond=0)
  until = start_of_today + dt.timedelta(days=days_ahead)
  events = []
  for cal in service.calendarList().list().execute().get("items", []):
    try:
      items = service.events().list(
          calendarId=cal["id"], timeMin=start_of_today.isoformat(),
          timeMax=until.isoformat(), maxResults=limit,
          singleEvents=True, orderBy="startTime",
      ).execute().get("items", [])
    except Exception:
      continue
    for it in items:
      title = re.sub(r"\s+", " ", it.get("summary", "(no title)")).strip("* ")
      if any(word in title.lower() for word in IGNORE):
        continue
      start, all_day = _parse(it["start"])
      end, _ = _parse(it["end"])
      events.append({
          "id": it["id"],
          "calendar_id": cal["id"],
          # Subscribed calendars (e.g. campus timetables) are read-only.
          "writable": cal.get("accessRole") in ("owner", "writer"),
          "summary": title,
          "start": start,
          "end": end,
          "all_day": all_day,
          "location": it.get("location", ""),
          "calendar": cal.get("summary", ""),
      })
  events.sort(key=lambda e: e["start"])
  return events[:limit]


# --- Format ---

def on_day(e: dict, day: dt.date) -> bool:
  """Multi-day events (exam week, a trip) show on every day they cover,
  including ones that started before today. All-day ends are exclusive."""
  start = e["start"].date()
  if e["all_day"]:
    return start <= day < max(e["end"].date(), start + dt.timedelta(days=1))
  last = (e["end"] - dt.timedelta(microseconds=1)).date() if e["end"] > e["start"] else start
  return start <= day <= last


def format_agenda(events: list[dict] | None, days: list[dt.date], lang: str,
                  refs: bool = False) -> str:
  """Only the requested days, with headers already in the reply language,
  so the model copies instead of translating (where it mislabeled days).
  refs=True numbers each event [#n] so the model can name one to edit/delete."""
  if events is None:
    return ("CALENDAR NOT CONNECTED. If asked about schedule, say the calendar "
            "connection failed. Never claim the user has no events.")
  lang = lang if lang in DAY_NAMES else "en"
  today = dt.datetime.now(MADRID).date()
  tags = {today: TAGS[lang][0], today + dt.timedelta(days=1): TAGS[lang][1]}
  lines = []
  for day in days:
    tag = f" ({tags[day]})" if day in tags else ""
    lines.append(f"{DAY_NAMES[lang][day.weekday()]} {day:%d/%m}{tag}:")
    todays = [(n, e) for n, e in enumerate(events, 1) if on_day(e, day)]
    if not todays:
      lines.append(f"  - {NO_EVENTS[lang]}")
    for n, e in todays:
      when = "all day" if e["all_day"] else f"{e['start']:%H:%M}-{e['end']:%H:%M}"
      # Campus titles often already contain the room: don't repeat it.
      where = f" @ {e['location']}" if e["location"] and e["location"] not in e["summary"] else ""
      ref = f"[#{n}] " if refs else ""
      locked = " (read-only)" if refs and not e.get("writable") else ""
      lines.append(f"  - {ref}{when} {e['summary']}{where}{locked}")
  return "\n".join(lines)


def get_deadlines_list(events: list[dict], lang: str = "en") -> str:
  """Markdown for the web sidebar, day names in the chosen language."""
  from core.i18n import t
  if not events:
    return t("no_upcoming", lang)
  days = DAY_NAMES.get(lang, DAY_NAMES["en"])

  def when(e):
    day = f"{days[e['start'].weekday()][:3]} {e['start']:%d/%m}"
    return day if e["all_day"] else f"{day}, {e['start']:%H:%M}"
  return "\n".join(f"- **{e['summary']}**  \n  🕒 {when(e)}" for e in events[:6])