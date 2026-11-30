"""Keyword intent routing (id/en/es). Code decides; the 3B model only writes."""
from __future__ import annotations

import re

from core.dates import _norm

EMAIL = ("email", "e-mail", "mail", "gmail", "inbox", "surel", "correo")
SEARCH = ("cari", "search", "look up", "find out", "busca",
          "internet", "online", "berita", "news", "noticia")
# "google it" is a search, "google calendar" is not (that's an add/schedule request).
GOOGLE = re.compile(r"\bgoogl\w*\b(?!\s+(calendar|kalender|calendario))")


def _starts(text: str, prefixes: tuple[str, ...]) -> bool:
  """Prefix match on word start: 'email' matches 'emailku', 'cari' matches 'carikan'."""
  return any(re.search(rf"\b{re.escape(p)}", text) for p in prefixes)


def is_email_question(text: str) -> bool:
  return _starts(_norm(text), EMAIL)


def wants_search(text: str) -> bool:
  t = _norm(text)
  return _starts(t, SEARCH) or GOOGLE.search(t) is not None

FILLER = ("tolong", "dong", "please", "can you", "could you", "bisa", "kakak",
          "aku", "saya", "informasi", "info", "mengenai", "tentang")

def strip_intent(text: str) -> str:
  """'Cari jadwal misa di X' -> 'jadwal misa di X': a cleaner fallback query."""
  t = text
  for p in SEARCH + ("google",) + FILLER:
    t = re.sub(rf"\b{re.escape(p)}\w*", " ", t, flags=re.I)
  return re.sub(r"\s+", " ", t).strip(" ?.!¿¡,")

# Requests to change the calendar (owner-only). Whole words only, so
# "dibatalkan"/"cancelled" (asking about a cancelled class) don't count.
CHANGE = ("tambah", "tambahkan", "simpan", "catat", "ubah", "ganti", "hapus",
          "pindah", "pindahkan", "batalkan", "jadwalkan", "buatkan", "bikin",
          "bikinin", "bikinkan", "acara baru", "create", "new event", "rename",
          "crea", "crear", "nuevo evento", "evento nuevo", "renombra",
          "add", "save", "change", "edit", "delete", "remove", "cancel", "move",
          "reschedule", "schedule a",
          "agrega", "anade", "guarda", "apunta", "cambia", "modifica", "borra",
          "elimina", "cancela", "mueve")


def wants_calendar_change(text: str) -> bool:
  t = _norm(text)
  return any(re.search(rf"\b{re.escape(p)}\b", t) for p in CHANGE)
