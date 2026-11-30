"""Web app passwords. Nobody gets in without one:
- WEB_PASSWORD    -> owner: schedule, email, calendar changes
- FAMILY_PASSWORD -> family: schedule only (empty = no family access on the web)

Wrong guesses are limited per visitor (IP) AND in total. The per-visitor limit
stops one attacker early; the total limit stops many attackers, at the cost of
locking everyone out for a while (the owner still has Telegram)."""
from __future__ import annotations

import hmac
import time

import config
from core.ratelimit import RateLimiter

WINDOW = 600                              # 10 minutes
per_visitor = RateLimiter(5, WINDOW)      # wrong tries per IP
everyone = RateLimiter(30, WINDOW)        # wrong tries from all IPs together


def _matches(password: str, secret: str) -> bool:
  return bool(secret) and hmac.compare_digest(password.encode(), secret.encode())


def check_password(password: str, visitor: str = "unknown") -> str | bool | None:
  """'owner' or 'family' = role, False = wrong, None = too many wrong tries."""
  if per_visitor.blocked(visitor) or everyone.blocked("all"):
    return None
  if _matches(password, config.WEB_PASSWORD):
    return "owner"
  if _matches(password, config.FAMILY_PASSWORD):
    return "family"
  per_visitor.hit(visitor)
  everyone.hit("all")
  time.sleep(1)  # slows down guessing
  return False
