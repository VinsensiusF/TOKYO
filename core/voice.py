"""Local speech: faster-whisper (ears) + Piper (mouth). No cloud calls."""
from __future__ import annotations

import io
import os
import re
import subprocess
import wave
from contextlib import nullcontext
from functools import lru_cache

import config
from core import perf
from core.lang import LANGS

MAX_SPOKEN_CHARS = 1200  # long replies take long to synthesize on CPU
MAX_AUDIO_BYTES = 5_000_000  # ~5 min of Telegram voice; bigger is refused
MAX_AUDIO_SECONDS = 120      # transcribe at most the first 2 minutes
# Words TOKYO hears a lot. Measured: without these Whisper heard "jadwalku" as
# "jatuh aku", "qué tengo" as "qué temo" and "emailku dong" as "email kudung".
HOTWORDS = ("jadwal jadwalku kelas kuliah besok lusa agenda acara emailku hapus "
            "pindahkan horario clase mañana tengo schedule calendar")


@lru_cache(maxsize=1)
def _whisper():
  from faster_whisper import WhisperModel  # lazy: load on first voice message

  return WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")


_loaded: set[str] = set()  # models already in memory ("whisper", voice names)


@lru_cache(maxsize=len(LANGS))
def _piper(voice_name: str):
  from piper import PiperVoice

  return PiperVoice.load(os.path.join(config.VOICES_DIR, f"{voice_name}.onnx"))


def transcribe(audio: bytes) -> tuple[str, str | None]:
  """Any format (Telegram ogg, browser wav). Returns (text, detected_lang)."""
  if not audio or len(audio) > MAX_AUDIO_BYTES:
    return "", None
  # Only a real model load is timed as its own stage (first voice message).
  with perf.span("whisper_load") if "whisper" not in _loaded else nullcontext():
    model = _whisper()
  _loaded.add("whisper")
  with perf.span("speech_to_text"):
    segments, info = model.transcribe(
        io.BytesIO(audio), beam_size=1, vad_filter=True, hotwords=HOTWORDS
    )
    # segments is lazy: stop after MAX_AUDIO_SECONDS instead of decoding it all
    parts = []
    for s in segments:
      if s.start > MAX_AUDIO_SECONDS:
        break
      parts.append(s.text.strip())
  text = " ".join(parts).strip()
  return text, info.language


def clean_for_speech(text: str) -> str:
  text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # [label](url) -> label
  text = re.sub(r"[*_`#>|~]", "", text)
  text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", text)
  return re.sub(r"\s+", " ", text).strip()[:MAX_SPOKEN_CHARS]


def speak_wav(text: str, lang: str) -> bytes:
  name = LANGS[lang][1]
  with perf.span("piper_load") if name not in _loaded else nullcontext():
    voice = _piper(name)
  _loaded.add(name)
  buf = io.BytesIO()
  with perf.span("text_to_speech"), wave.open(buf, "wb") as wf:
    if hasattr(voice, "synthesize_wav"):  # piper-tts >= 1.3
      voice.synthesize_wav(clean_for_speech(text), wf)
    else:  # piper-tts 1.2
      voice.synthesize(clean_for_speech(text), wf)
  return buf.getvalue()


def wav_to_ogg(wav: bytes) -> bytes:
  """Telegram voice notes must be OGG/Opus, otherwise they arrive as files."""
  with perf.span("ogg_convert"):
    return _ffmpeg_ogg(wav)


def _ffmpeg_ogg(wav: bytes) -> bytes:
  return subprocess.run(
      ["ffmpeg", "-loglevel", "error", "-i", "pipe:0",
       "-c:a", "libopus", "-b:a", "32k", "-f", "ogg", "pipe:1"],
      input=wav, capture_output=True, check=True,
  ).stdout
