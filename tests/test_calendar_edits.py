"""Edit/delete: time planning, proposals, confirmation, and what reaches Google."""
import datetime as dt
import time

import pytest

from conftest import event, tool_call
from core import assistant, edits
from services import calendar_svc as cal
from services.calendar_svc import MADRID, plan_times

D = dt.date(2026, 12, 4)
S = dt.datetime.combine(D, dt.time(16), MADRID)
E = dt.datetime.combine(D, dt.time(17, 50), MADRID)


def hm(*xs):
  return [x.strftime("%m-%d %H:%M") for x in xs[:2]]


def test_move_date_keeps_time_and_length():
  assert hm(*plan_times(S, E, False, "2026-12-07")) == ["12-07 16:00", "12-07 17:50"]


def test_new_start_keeps_length_new_end_sets_end():
  assert hm(*plan_times(S, E, False, None, "15:00")) == ["12-04 15:00", "12-04 16:50"]
  assert hm(*plan_times(S, E, False, None, None, "18:30")) == ["12-04 16:00", "12-04 18:30"]
  assert hm(*plan_times(S, E, False, None, "9.30", "10:15")) == ["12-04 09:30", "12-04 10:15"]


def test_all_day_events():
  s0 = dt.datetime.combine(D, dt.time(), MADRID)
  s, e, all_day = plan_times(s0, s0 + dt.timedelta(days=2), True, "2026-12-10")
  assert all_day and (s.date(), (e - s).days) == (dt.date(2026, 12, 10), 2)  # span kept
  s, e, all_day = plan_times(s0, s0 + dt.timedelta(days=1), True, None, "10:00")
  assert not all_day and hm(s, e) == ["12-04 10:00", "12-04 11:00"]


@pytest.mark.parametrize("args", [("2026-13-01",), ("tomorrow",), (None, "25:99"),
                                  (None, "noon"), (None, "18:00", "17:00")])
def test_bad_dates_and_times_are_rejected(args):
  with pytest.raises(ValueError):
    plan_times(S, E, False, *args)


# --- proposals -------------------------------------------------------------------

EVS = [event("Gym", days=1, start="18:00", end="19:00", n=1),
       event("TECH TRENDS", days=1, writable=False, n=2)]


@pytest.mark.parametrize("number,error", [
    (0, "no event #0"), (99, "no event #99"), ("abc", "not an event number"),
    (2, "read-only calendar"), (None, "not an event number"),
])
def test_proposals_validate_the_event(number, error):
  action, err = edits.propose_delete(EVS, number, "en")
  assert action is None and error in err


def test_proposal_text_shows_exactly_what_changes():
  action, _ = edits.propose_edit(EVS, "#1", "en", new_start="20:00")
  assert action["label"].splitlines() == [
      "✏️ Change: Gym", f"📅 {EVS[0]['start']:%A %d/%m} 18:00–19:00",
      f"➡️ {EVS[0]['start']:%A %d/%m} 20:00–21:00"]
  action, _ = edits.propose_edit(EVS, 1, "id", new_title="Gym 🏋️")
  assert "📝 Nama baru: Gym 🏋️" in action["label"] and "➡️" not in action["label"]
  assert edits.propose_edit(EVS, 1, "en")[1].startswith("Nothing to change")
  assert "Invalid change" in edits.propose_edit(EVS, 1, "en", new_date="31/12")[1]


def test_proposal_does_not_touch_google():
  edits.propose_delete(EVS, 1, "en")   # get_calendar_service is forbidden in unit tests
  edits.propose_edit(EVS, 1, "en", new_date="2026-12-10")


def test_execute_calls_google_and_expires(monkeypatch):
  done = []
  monkeypatch.setattr(cal, "delete_event", lambda c, e: done.append(("delete", c, e)))
  monkeypatch.setattr(cal, "update_event", lambda c, e, **ch: done.append(("edit", c, e, ch)))
  action, _ = edits.propose_delete(EVS, 1, "en")
  assert edits.execute(action) == "✅ Deleted: Gym" and done[-1] == ("delete", "primary", "ev1")
  action, _ = edits.propose_edit(EVS, 1, "en", new_start="20:00")
  assert edits.execute(action).startswith("✅ Changed:")
  assert done[-1][3] == {"title": None, "date": None, "start": "20:00", "end": None}
  action, _ = edits.propose_delete(EVS, 1, "en")
  action["created"] = time.time() - edits.TTL - 1
  assert edits.execute(action).startswith("⌛") and len(done) == 2


def test_execute_reports_google_errors(monkeypatch):
  monkeypatch.setattr(cal, "delete_event", lambda c, e: (_ for _ in ()).throw(RuntimeError("410 Gone")))
  action, _ = edits.propose_delete(EVS, 1, "es")
  assert edits.execute(action) == "⚠️ Error: 410 Gone"


class FakeEvents:
  def __init__(self, ev):
    self.ev, self.sent = ev, None

  def get(self, calendarId, eventId):
    return type("R", (), {"execute": lambda s: dict(self.ev)})()

  def update(self, calendarId, eventId, body):
    self.sent = body
    return type("R", (), {"execute": lambda s: body})()


def test_update_event_body_sent_to_google(monkeypatch):
  fake = FakeEvents({"summary": "Gym", "start": {"date": "2026-12-04"}, "end": {"date": "2026-12-05"}})
  monkeypatch.setattr(cal, "get_calendar_service", lambda: type("S", (), {"events": lambda s: fake})())
  cal.update_event("primary", "ev1", title="Gym!", start="10:00")
  assert fake.sent["summary"] == "Gym!"
  assert fake.sent["start"] == {"dateTime": "2026-12-04T10:00:00+01:00", "timeZone": "Europe/Madrid"}
  assert fake.sent["end"]["dateTime"] == "2026-12-04T11:00:00+01:00"
  assert "date" not in fake.sent["start"]   # all-day -> timed cleanly


# --- through the AI ---------------------------------------------------------------

def test_owner_ai_proposes_and_nothing_changes(fake_llm, calendar, monkeypatch):
  calendar(EVS)
  monkeypatch.setattr(cal, "update_event", lambda *a, **k: pytest.fail("changed before ✅"))
  fake_llm.replies = [tool_call("edit_event", event=1, new_start="20:00"),
                      {"content": "I'll move Gym to 20:00, tap to confirm."}]
  reply = assistant.ask_text("pindahkan gym besok ke jam 20:00", [], "id", owner=True)
  assert len(reply.actions) == 1 and "20:00–21:00" in reply.actions[0]["label"]
  prompt = fake_llm.calls[0]["messages"][0]["content"]
  assert "[#1]" in prompt and "(read-only)" in prompt and "10. To delete" in prompt
  assert set(fake_llm.calls[0]["tools"]) >= {"edit_event", "delete_event", "add_deadline"}


def test_shortened_title_is_not_treated_as_rename(fake_llm, calendar):
  calendar([event("🧪 Team sync (weekly)", days=1)])
  fake_llm.replies = [tool_call("edit_event", event=1, new_title="🧪 Team sync", new_start="15:00"),
                      {"content": "ok"}]
  reply = assistant.ask_text("move the team sync to 15:00", [], "en", owner=True)
  assert "📝" not in reply.actions[0]["label"]
  assert reply.actions[0]["changes"]["title"] is None


def test_ai_errors_go_back_to_the_ai_not_the_calendar(fake_llm, calendar):
  calendar(EVS)
  fake_llm.replies = [tool_call("delete_event", event=2), {"content": "That one is read-only."}]
  reply = assistant.ask_text("delete tech trends tomorrow", [], "en", owner=True)
  assert reply.actions == [] and "read-only" in fake_llm.calls[1]["messages"][-1]["content"]


def test_ai_bad_arguments_dont_crash(fake_llm, calendar):
  calendar(EVS)
  fake_llm.replies = [tool_call("edit_event", wrong="x"), {"content": "Which event?"}]
  reply = assistant.ask_text("change it", [], "en", owner=True)
  assert reply.text == "Which event?" and "Tool error" in fake_llm.calls[1]["messages"][-1]["content"]
