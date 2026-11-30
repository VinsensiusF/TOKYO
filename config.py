"""Single place for every setting, read from .env so code never holds secrets."""
import os

from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")
# CPU threads for the AI. Empty = Ollama decides. On CPUs with fast + slow cores
# (Apple M-series), using only the fast ones can be faster: measure with scripts/benchmark.sh
OLLAMA_NUM_THREAD = int(os.getenv("OLLAMA_NUM_THREAD") or 0) or None
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")  # tiny|base|small
VOICES_DIR = os.getenv("VOICES_DIR", "voices")
DEFAULT_LANG = os.getenv("DEFAULT_LANG", "en")
if DEFAULT_LANG not in ("id", "en", "es"):  # a typo here must not crash replies
  DEFAULT_LANG = "en"
TZ = os.getenv("TZ_NAME", "Europe/Madrid")

GOOGLE_TOKEN = os.getenv("GOOGLE_TOKEN", "token.json")
GOOGLE_CREDENTIALS = os.getenv("GOOGLE_CREDENTIALS", "credentials.json")

# Family may ask about the schedule; email and calendar changes are owner-only.
OWNER_NAME = os.getenv("OWNER_NAME", "") or "the owner"
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
# Telegram chats that count as the owner (no password needed there). Owners approve family.
ALLOWED_CHAT_IDS = {
    int(x) for x in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if x.strip()
}
# Telegram family: approved by the owner with a button, saved here (never committed).
FAMILY_FILE = os.getenv("FAMILY_FILE", "family.json")
# What family asked + access changes; only the owner can read it.
ACTIVITY_FILE = os.getenv("ACTIVITY_FILE", "activity.jsonl")
# Timings per answer (no message text); read with: python -m core.perf
PERF_FILE = os.getenv("PERF_FILE", "perf.jsonl")
# Web passwords. Nobody gets in without one; empty = that role can't log in on the web.
WEB_PASSWORD = os.getenv("WEB_PASSWORD", "")        # owner: everything
FAMILY_PASSWORD = os.getenv("FAMILY_PASSWORD", "")  # family: schedule only
