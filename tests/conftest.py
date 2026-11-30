"""Shared test setup.

Every test runs isolated: temp family/activity files, test passwords, and NO
access to Google, Gmail or the AI unless the test is marked `e2e`.
Run: scripts/test.sh            (unit + integration, offline)
     scripts/test.sh -m e2e     (real AI + real Google Calendar, creates/deletes a test event)
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402

OWNER_ID, MOM_ID, STRANGER_ID = 111, 222, 333
OWNER_PW, FAMILY_PW = "owner-pw-123", "family-pw-123"


def _forbidden(what: str):
  def fail(*args, **kwargs):
    raise AssertionError(f"Unit test tried to reach {what}; mock it or mark the test e2e")
  return fail


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch, request):
  monkeypatch.setattr(config, "FAMILY_FILE", str(tmp_path / "family.json"))
  monkeypatch.setattr(config, "ACTIVITY_FILE", str(tmp_path / "activity.jsonl"))
  monkeypatch.setattr(config, "PERF_FILE", str(tmp_path / "perf.jsonl"))
  monkeypatch.setattr(config, "WEB_PASSWORD", OWNER_PW)
  monkeypatch.setattr(config, "FAMILY_PASSWORD", FAMILY_PW)
  monkeypatch.setattr(config, "ALLOWED_CHAT_IDS", {OWNER_ID})
  monkeypatch.setattr(config, "OWNER_NAME", "Alex")

  from core import auth, context
  auth.per_visitor.reset()
  auth.everyone.reset()
  context._cache.clear()
  monkeypatch.setattr(auth.time, "sleep", lambda s: None)  # wrong-password delay
  if "bot" in sys.modules:
    for name in ("family_limit", "stranger_limit", "warn_limit"):
      getattr(sys.modules["bot"], name).reset()

  if "e2e" not in request.keywords:
    from services import calendar_svc, gmail_svc, weather_svc
    monkeypatch.setattr(calendar_svc, "get_calendar_service", _forbidden("Google Calendar"))
    monkeypatch.setattr(gmail_svc, "build", _forbidden("Gmail"))
    monkeypatch.setattr("core.brain.requests.post", _forbidden("Ollama (the AI)"))
    monkeypatch.setattr(weather_svc.requests, "get", _forbidden("Open-Meteo"))
    context._cache["weather"] = (time.time(), None)
  yield


# --- helpers -----------------------------------------------------------------

def event(summary: str, days: int = 0, start: str = "10:00", end: str = "11:00",
          all_day: bool = False, writable: bool = True, span: int = 1, n: int = 1) -> dict:
  from services.calendar_svc import MADRID
  day = dt.datetime.now(MADRID).date() + dt.timedelta(days=days)
  if all_day:
    s = dt.datetime.combine(day, dt.time(), MADRID)
    e = s + dt.timedelta(days=span)
  else:
    s = dt.datetime.combine(day, dt.time.fromisoformat(start), MADRID)
    e = dt.datetime.combine(day, dt.time.fromisoformat(end), MADRID)
  return {"id": f"ev{n}", "calendar_id": "primary" if writable else "campus@group",
          "writable": writable, "summary": summary, "start": s, "end": e,
          "all_day": all_day, "location": "", "calendar": "Me" if writable else "Campus"}


@pytest.fixture
def calendar(monkeypatch):
  """Put fake events in TOKYO's calendar cache: calendar([event(...), ...])."""
  from core import context

  def put(events):
    context._cache["agenda"] = (time.time() + 3600, events)  # stays fresh in tests
    return events
  return put


@pytest.fixture
def fake_llm(monkeypatch):
  """Replace Ollama. Script replies with fake_llm.replies = [msg, msg, ...];
  each msg is a dict like {"content": "..."} or {"tool_calls": [...]}.
  Every request is kept in fake_llm.calls."""
  from core.brain import TokyoBrain

  class Fake:
    replies: list = []
    calls: list = []

  def chat(self, messages, use_tools, **options):
    Fake.calls.append({"messages": messages, "use_tools": use_tools,
                       "tools": [t["function"]["name"] for t in self.tools] if use_tools else []})
    return Fake.replies.pop(0) if Fake.replies else {"content": "ok"}

  Fake.replies, Fake.calls = [], []
  monkeypatch.setattr(TokyoBrain, "_chat", chat)
  return Fake


def tool_call(name: str, **arguments) -> dict:
  return {"role": "assistant", "content": "",
          "tool_calls": [{"function": {"name": name, "arguments": arguments}}]}
