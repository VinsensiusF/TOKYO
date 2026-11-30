"""Web app passwords. Nobody gets in without one:
- WEB_PASSWORD    -> owner: schedule, email, calendar changes
- FAMILY_PASSWORD -> family: schedule only (empty = no family access on the web)"""
from __future__ import annotations

import hmac
import threading
import time

import config

MAX_FAILS = 5        # wrong passwords allowed...
WINDOW = 600         # ...per 10 minutes, across all visitors, then locked
_fails: list[float] = []
_lock = threading.Lock()


def _matches(password: str, secret: str) -> bool:
  return bool(secret) and hmac.compare_digest(password.encode(), secret.encode())


def check_password(password: str) -> str | bool | None:
  """'owner' or 'family' = role, False = wrong, None = too many wrong tries."""
  with _lock:
    now = time.time()
    _fails[:] = [t for t in _fails if now - t < WINDOW]
    if len(_fails) >= MAX_FAILS:
      return None
    if _matches(password, config.WEB_PASSWORD):
      return "owner"
    if _matches(password, config.FAMILY_PASSWORD):
      return "family"
    _fails.append(now)
  time.sleep(1)  # slows down guessing
  return False
