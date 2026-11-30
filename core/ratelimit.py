"""Sliding-window rate limits (in memory, per process).

One CPU runs the AI, so a single chatty or hostile user could make TOKYO
unusable for everyone; limits keep the owner's assistant responsive."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:

  def __init__(self, limit: int, window: float):
    self.limit, self.window = limit, window
    self._hits: dict[str, deque] = defaultdict(deque)
    self._lock = threading.Lock()

  def _prune(self, key: str, now: float) -> deque:
    hits = self._hits[key]
    while hits and now - hits[0] >= self.window:
      hits.popleft()
    return hits

  def blocked(self, key: str) -> bool:
    """True if `key` already used up its limit (doesn't count a hit)."""
    with self._lock:
      return len(self._prune(key, time.monotonic())) >= self.limit

  def hit(self, key: str) -> bool:
    """Count one hit. False (and not counted) if over the limit."""
    with self._lock:
      now = time.monotonic()
      hits = self._prune(key, now)
      if len(hits) >= self.limit:
        return False
      hits.append(now)
      return True

  def reset(self) -> None:
    with self._lock:
      self._hits.clear()
