"""Telegram family list: who the owner approved, denied, or hasn't decided yet.
Stored as JSON in the secrets folder (never committed), so it survives restarts."""
from __future__ import annotations

import json

import config
from core.storage import atomic_write, locked


def _load() -> dict:
  try:
    with open(config.FAMILY_FILE) as f:
      data = json.load(f)
  except (FileNotFoundError, json.JSONDecodeError):
    data = {}
  for key in ("approved", "pending", "denied"):
    data.setdefault(key, {})
  return data


def _save(data: dict) -> None:
  atomic_write(config.FAMILY_FILE, json.dumps(data, indent=2, ensure_ascii=False))


def status(chat_id: int) -> str | None:
  """'approved', 'pending', 'denied' or None (never asked)."""
  data, key = _load(), str(chat_id)
  return next((s for s in ("approved", "pending", "denied") if key in data[s]), None)


def set_status(chat_id: int, new: str | None, name: str = "") -> str:
  """Move a chat to approved/pending/denied (None = forget it). Returns its name."""
  with locked(config.FAMILY_FILE):
    data, key = _load(), str(chat_id)
    for s in ("approved", "pending", "denied"):
      name = data[s].pop(key, None) or name
    if new:
      data[new][key] = name
    _save(data)
  return name


def approved() -> dict[str, str]:
  return _load()["approved"]


def pending_count() -> int:
  return len(_load()["pending"])
