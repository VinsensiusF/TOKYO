"""Family activity log: who asked what, and every access change. Only the owner
can read it (/activity on Telegram, sidebar on the web). Stored as JSON lines in
the secrets folder (never committed) and trimmed to the newest entries."""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime
from zoneinfo import ZoneInfo

import config

KEEP = 500  # newest entries kept; the file is trimmed once it doubles

EVENTS = {  # event -> (icon, wording)
    "asked": ("💬", "asked"),
    "blocked": ("🔒", "tried (blocked)"),
    "requested": ("🔔", "asked for access"),
    "approved": ("✅", "was approved"),
    "denied": ("❌", "was denied"),
    "removed": ("🚫", "was removed"),
    "login": ("🔑", "logged in"),
    "owner_login": ("👤", "logged in as owner"),
    "login_failed": ("⚠️", "used a wrong password"),
}
_lock = threading.Lock()


def log(event: str, who: str, via: str, text: str = "") -> None:
  """Never raises: a full disk must not stop TOKYO from answering."""
  entry = {"t": datetime.now(ZoneInfo(config.TZ)).isoformat(timespec="seconds"),
           "event": event, "who": who, "via": via}
  if text:
    entry["text"] = " ".join(text.split())[:200]
  try:
    with _lock:
      with open(config.ACTIVITY_FILE, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
      _trim()
  except OSError as e:
    logging.warning("Activity log unavailable: %s", e)


def _trim() -> None:
  with open(config.ACTIVITY_FILE) as f:
    lines = f.readlines()
  if len(lines) <= 2 * KEEP:
    return
  tmp = f"{config.ACTIVITY_FILE}.tmp"
  with open(tmp, "w") as f:
    f.writelines(lines[-KEEP:])
  os.replace(tmp, config.ACTIVITY_FILE)


def recent(n: int = 15) -> list[dict]:
  try:
    with open(config.ACTIVITY_FILE) as f:
      lines = f.readlines()[-n:]
  except FileNotFoundError:
    return []
  entries = []
  for line in lines:
    try:
      entries.append(json.loads(line))
    except json.JSONDecodeError:
      continue  # a half-written line after a crash: skip it
  return entries


def format_recent(n: int = 15) -> str:
  entries = recent(n)
  if not entries:
    return "No family activity yet."
  lines = []
  for e in entries:
    icon, wording = EVENTS.get(e.get("event"), ("•", e.get("event", "")))
    when = datetime.fromisoformat(e["t"]).strftime("%a %d/%m %H:%M")
    text = f': "{e["text"]}"' if e.get("text") else ""
    lines.append(f"{icon} {when} · {e.get('who', '?')} ({e.get('via', '?')}) {wording}{text}")
  return "\n".join(lines)
