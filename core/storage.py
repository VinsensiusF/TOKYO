"""Safe file writes. The web app and the bot are separate processes sharing the
secrets folder, so two of them may write the same file at the same moment."""
from __future__ import annotations

import fcntl
import os
from contextlib import contextmanager


def atomic_write(path: str, text: str) -> None:
  """Readers see the old file or the new one, never half of it."""
  tmp = f"{path}.{os.getpid()}.tmp"  # unique per process: no shared temp file
  with open(tmp, "w") as f:
    f.write(text)
    f.flush()
    os.fsync(f.fileno())
  os.replace(tmp, path)


@contextmanager
def locked(path: str):
  """Cross-process lock for read-modify-write of `path` (uses `path`.lock)."""
  with open(f"{path}.lock", "a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
      yield
    finally:
      fcntl.flock(lock, fcntl.LOCK_UN)
