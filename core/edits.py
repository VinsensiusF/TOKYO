"""Owner-only edit/delete of calendar events, always confirmed with a button.

The LLM can only *propose* a change (delete_event / edit_event tools). The
proposal shows exactly which event and what changes; nothing happens to the
calendar until the owner taps ✅. A wrong guess by the model is then harmless."""
from __future__ import annotations

import time
import uuid

from core import context
from services import calendar_svc as cal

TTL = 600  # a proposal expires after 10 minutes

WORDS = {
    "id": {"delete": "🗑️ Hapus", "edit": "✏️ Ubah", "yes": "✅ Ya, lakukan",
           "no": "❌ Batal", "deleted": "✅ Dihapus", "edited": "✅ Diubah",
           "cancelled": "Dibatalkan, jadwal tidak diubah.", "all_day": "seharian",
           "rename": "Nama baru",
           "expired": "⌛ Permintaan ini sudah kedaluwarsa. Minta lagi ya.",
           "failed": "⚠️ Gagal"},
    "en": {"delete": "🗑️ Delete", "edit": "✏️ Change", "yes": "✅ Yes, do it",
           "no": "❌ Cancel", "deleted": "✅ Deleted", "edited": "✅ Changed",
           "cancelled": "Cancelled, nothing was changed.", "all_day": "all day",
           "rename": "New name",
           "expired": "⌛ This request expired. Please ask again.",
           "failed": "⚠️ Failed"},
    "es": {"delete": "🗑️ Borrar", "edit": "✏️ Cambiar", "yes": "✅ Sí, hazlo",
           "no": "❌ Cancelar", "deleted": "✅ Borrado", "edited": "✅ Cambiado",
           "cancelled": "Cancelado, no se cambió nada.", "all_day": "todo el día",
           "rename": "Nuevo nombre",
           "expired": "⌛ Esta solicitud caducó. Pídelo otra vez.",
           "failed": "⚠️ Error"},
}


def words(lang: str) -> dict:
  return WORDS.get(lang, WORDS["en"])


def _when(start, end, all_day: bool, lang: str) -> str:
  days = cal.DAY_NAMES.get(lang, cal.DAY_NAMES["en"])
  day = f"{days[start.weekday()]} {start:%d/%m}"
  return f"{day} ({words(lang)['all_day']})" if all_day else f"{day} {start:%H:%M}–{end:%H:%M}"


def _pick(events: list[dict] | None, number) -> tuple[dict | None, str | None]:
  if events is None:
    return None, "The calendar is not connected."
  try:
    n = int(str(number).lstrip("#"))
  except ValueError:
    return None, f"'{number}' is not an event number. Use n from [#n] in CALENDAR."
  if not 1 <= n <= len(events):
    return None, f"There is no event #{n}. Use a number from [#n] in CALENDAR."
  ev = events[n - 1]
  if not ev.get("writable"):
    return None, (f"'{ev['summary']}' is in the read-only calendar '{ev['calendar']}' "
                  "(subscribed), so it can't be changed. Tell the user.")
  return ev, None


def _action(kind: str, ev: dict, lang: str, label: str, changes: dict | None = None) -> dict:
  return {"id": uuid.uuid4().hex[:12], "kind": kind, "calendar_id": ev["calendar_id"],
          "event_id": ev["id"], "summary": ev["summary"], "lang": lang, "label": label,
          "changes": changes or {}, "created": time.time()}


def propose_delete(events, event, lang: str) -> tuple[dict | None, str | None]:
  ev, err = _pick(events, event)
  if err:
    return None, err
  label = (f"{words(lang)['delete']}: {ev['summary']}\n"
           f"📅 {_when(ev['start'], ev['end'], ev['all_day'], lang)}")
  return _action("delete", ev, lang, label), None


def propose_edit(events, event, lang: str, new_title: str | None = None,
                 new_date: str | None = None, new_start: str | None = None,
                 new_end: str | None = None) -> tuple[dict | None, str | None]:
  ev, err = _pick(events, event)
  if err:
    return None, err
  new_title, new_date, new_start, new_end = (
      (v or "").strip() or None for v in (new_title, new_date, new_start, new_end))
  if not any((new_title, new_date, new_start, new_end)):
    return None, "Nothing to change: give new_title, new_date, new_start or new_end."
  try:
    s, e, all_day = cal.plan_times(ev["start"], ev["end"], ev["all_day"],
                                   new_date, new_start, new_end)
  except ValueError as x:
    return None, f"Invalid change: {x}. Dates are YYYY-MM-DD, times HH:MM."
  old = _when(ev["start"], ev["end"], ev["all_day"], lang)
  new = _when(s, e, all_day, lang)
  lines = [f"{words(lang)['edit']}: {ev['summary']}", f"📅 {old}"]
  if new != old:
    lines.append(f"➡️ {new}")
  if new_title and new_title != ev["summary"]:
    lines.append(f"📝 {words(lang)['rename']}: {new_title}")
  label = "\n".join(lines)
  changes = {"title": new_title, "date": new_date, "start": new_start, "end": new_end}
  return _action("edit", ev, lang, label, changes), None


def execute(action: dict) -> str:
  """Apply a confirmed proposal. Callers must only call this for the owner."""
  w = words(action["lang"])
  if time.time() - action["created"] > TTL:
    return w["expired"]
  try:
    if action["kind"] == "delete":
      cal.delete_event(action["calendar_id"], action["event_id"])
      result = f"{w['deleted']}: {action['summary']}"
    else:
      cal.update_event(action["calendar_id"], action["event_id"], **action["changes"])
      result = f"{w['edited']}:\n" + "\n".join(action["label"].splitlines()[2:])
  except Exception as e:  # deleted meanwhile, no permission, network...
    return f"{w['failed']}: {e}"
  finally:
    context.invalidate("agenda")  # next answer sees the change
  return result
