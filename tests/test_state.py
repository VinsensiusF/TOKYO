"""Passwords, rate limits, and the files shared by the web app and the bot."""
import json
import multiprocessing as mp
import os

import pytest

import config
from conftest import FAMILY_PW, OWNER_PW
from core import activity, auth, family
from core.ratelimit import RateLimiter
from core.storage import atomic_write


# --- passwords -----------------------------------------------------------------

def test_passwords_give_roles():
  assert auth.check_password(OWNER_PW, "1.1.1.1") == "owner"
  assert auth.check_password(FAMILY_PW, "1.1.1.1") == "family"
  assert auth.check_password("nope", "1.1.1.1") is False
  assert auth.check_password("", "1.1.1.1") is False


def test_empty_passwords_never_match(monkeypatch):
  monkeypatch.setattr(config, "FAMILY_PASSWORD", "")
  monkeypatch.setattr(config, "WEB_PASSWORD", "")
  assert auth.check_password("", "x") is False


def test_attacker_cannot_lock_the_owner_out():
  for _ in range(5):
    auth.check_password("guess", "6.6.6.6")
  assert auth.check_password(OWNER_PW, "6.6.6.6") is None     # attacker IP locked
  assert auth.check_password(OWNER_PW, "1.1.1.1") == "owner"  # owner elsewhere: fine


def test_many_attackers_trigger_the_global_lock():
  for i in range(30):
    auth.check_password("guess", f"10.0.0.{i}")
  assert auth.check_password(OWNER_PW, "1.1.1.1") is None


def test_password_comparison_handles_unicode():
  assert auth.check_password("pässwörd🔑", "x") is False


def test_rate_limiter_window(monkeypatch):
  clock = [1000.0]
  monkeypatch.setattr("core.ratelimit.time.monotonic", lambda: clock[0])
  rl = RateLimiter(2, 60)
  assert rl.hit("a") and rl.hit("a") and not rl.hit("a")
  assert rl.hit("b")                    # keys are independent
  clock[0] += 61
  assert rl.hit("a")                    # window slid


# --- family list -----------------------------------------------------------------

def test_family_lifecycle():
  assert family.status(222) is None
  family.set_status(222, "pending", "Mom (@mom)")
  assert family.status(222) == "pending" and family.pending_count() == 1
  assert family.set_status(222, "approved") == "Mom (@mom)"   # name kept
  assert family.approved() == {"222": "Mom (@mom)"}
  family.set_status(222, None)
  assert family.status(222) is None and family.approved() == {}


def test_family_file_never_has_a_chat_in_two_states():
  family.set_status(5, "pending", "X")
  family.set_status(5, "denied")
  family.set_status(5, "approved")
  data = json.load(open(config.FAMILY_FILE))
  assert sum("5" in data[s] for s in ("approved", "pending", "denied")) == 1


def _approve_many(path, start):
  config.FAMILY_FILE = path
  for i in range(start, start + 25):
    family.set_status(i, "approved", f"p{i}")


def test_family_survives_two_processes_writing_at_once():
  procs = [mp.Process(target=_approve_many, args=(config.FAMILY_FILE, s)) for s in (0, 100)]
  [p.start() for p in procs]
  [p.join() for p in procs]
  assert len(family.approved()) == 50   # no lost updates, valid JSON


def test_atomic_write_leaves_no_temp_files(tmp_path):
  path = str(tmp_path / "x.json")
  atomic_write(path, "1")
  atomic_write(path, "2")
  assert open(path).read() == "2" and os.listdir(tmp_path) == ["x.json"]


# --- activity log --------------------------------------------------------------

def test_activity_records_and_formats():
  activity.log("asked", "Mom", "Telegram", "jadwal   besok?\n")
  activity.log("blocked", "Mom", "Telegram", "cek email")
  out = activity.format_recent()
  assert '💬' in out and 'Mom (Telegram) asked: "jadwal besok?"' in out
  assert '🔒' in out and "tried (blocked)" in out


def test_activity_text_is_capped():
  activity.log("asked", "Mom", "web", "x" * 5000)
  assert len(activity.recent(1)[0]["text"]) == 200


def test_activity_is_trimmed(monkeypatch):
  monkeypatch.setattr(activity, "KEEP", 10)
  for i in range(25):
    activity.log("asked", "Mom", "web", str(i))
  lines = open(config.ACTIVITY_FILE).read().splitlines()
  assert len(lines) <= 20 and json.loads(lines[-1])["text"] == "24"


def test_activity_skips_corrupt_lines_and_never_raises(monkeypatch):
  with open(config.ACTIVITY_FILE, "w") as f:
    f.write('{"broken\n')
  activity.log("asked", "Mom", "web", "ok")
  assert [e["text"] for e in activity.recent()] == ["ok"]
  monkeypatch.setattr(config, "ACTIVITY_FILE", "/nonexistent/dir/a.jsonl")
  activity.log("asked", "Mom", "web", "disk gone")   # must not raise
  assert activity.format_recent() == "No family activity yet."


def _log_many(path, who):
  config.ACTIVITY_FILE = path
  for i in range(50):
    activity.log("asked", who, "web", str(i))


def test_activity_from_web_and_bot_at_once():
  procs = [mp.Process(target=_log_many, args=(config.ACTIVITY_FILE, w)) for w in ("web", "bot")]
  [p.start() for p in procs]
  [p.join() for p in procs]
  entries = activity.recent(1000)
  assert len(entries) == 100 and {e["who"] for e in entries} == {"web", "bot"}


@pytest.mark.parametrize("bad", ["", "{}", '{"approved": {}}', "not json"])
def test_family_file_tolerates_missing_or_partial_content(bad):
  with open(config.FAMILY_FILE, "w") as f:
    f.write(bad)
  assert family.status(1) is None and family.approved() == {}
