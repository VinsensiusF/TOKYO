"""AI tool loop, web search, voice helpers, map, weather."""
from types import SimpleNamespace as NS

import pytest

from core import voice
from core.brain import TokyoBrain
from services import map_svc, search_svc, weather_svc


# --- AI tool loop ------------------------------------------------------------------

def test_text_written_tool_calls_are_understood(fake_llm):
  ran = []
  b = TokyoBrain([], {"web_search": lambda query: ran.append(query) or "results"})
  fake_llm.replies = [{"content": 'Web_search({"query": "Prado hours"})'}, {"content": "10-20h"}]
  assert b.generate_response("sys", [], "q") == "10-20h" and ran == ["Prado hours"]


def test_unknown_or_broken_tool_calls_dont_crash(fake_llm):
  b = TokyoBrain([], {"web_search": lambda query: "r"})
  fake_llm.replies = [{"content": 'Hack({"x": 1})'}]
  assert b.generate_response("sys", [], "q") == 'Hack({"x": 1})'   # treated as plain text
  fake_llm.replies = [{"content": "", "tool_calls": [{"function": {"name": "web_search",
                                                                   "arguments": '{"bad": 1}'}}]},
                      {"content": "sorry"}]
  assert b.generate_response("sys", [], "q") == "sorry"


@pytest.mark.parametrize("model_says,expected", [
    ("", "jam buka Prado"), ("   ", "jam buka Prado"), ('""', "jam buka Prado"),
    ("\n\nhorario Prado\nextra line", "horario Prado"), ('"Prado horario"', "Prado horario"),
])
def test_search_query_rewrite_never_crashes(fake_llm, model_says, expected):
  fake_llm.replies = [{"content": model_says}]
  assert TokyoBrain().rewrite_query([], "jam buka Prado") == expected


def test_history_is_limited_to_three_exchanges(fake_llm):
  history = [{"role": "user", "content": str(i)} for i in range(20)]
  TokyoBrain().generate_response("sys", history, "q", use_tools=False)
  assert len(fake_llm.calls[0]["messages"]) == 1 + 6 + 1


# --- web search ----------------------------------------------------------------------

def test_search_keeps_one_source_and_skips_junk(monkeypatch):
  class DDGS:
    def text(self, q, max_results):
      return [{"href": "https://www.tripadvisor.com/x", "title": "t", "body": "b"},
              {"href": "https://parroquia.es/horarios", "title": "Horarios", "body": "misas"},
              {"href": "https://parroquia.es/otra", "title": "dup", "body": "dup"},
              {"href": "https://blog.com/a", "title": "Blog", "body": "nothing"}]
  monkeypatch.setitem(__import__("sys").modules, "ddgs", NS(DDGS=DDGS))
  pages = {"https://parroquia.es/horarios": "Misas: lunes 9:00 y 19:30. Domingo 11:00.",
           "https://blog.com/a": "Una historia larga sin horarios."}
  monkeypatch.setattr(search_svc, "_page_text", lambda url: pages.get(url, ""))
  out = search_svc.web_search("horario misas parroquia")
  assert out.startswith("SOURCE: parroquia.es") and "19:30" in out and "tripadvisor" not in out


def test_search_failure_is_reported(monkeypatch):
  class DDGS:
    def text(self, q, max_results):
      raise RuntimeError("202 Ratelimit")
  monkeypatch.setitem(__import__("sys").modules, "ddgs", NS(DDGS=DDGS))
  assert search_svc.web_search("x").startswith("Search failed")


def test_only_current_season_schedule_is_kept(monkeypatch):
  monkeypatch.setattr(search_svc, "_current_season", lambda: "winter")
  text = "Parroquia X. Horario de verano: 10:00. Horario de invierno: 9:00 y 19:00."
  out = search_svc._keep_current_season(text)
  assert "invierno" in out and "verano" not in out and out.startswith("Parroquia X.")


class FakeResponse:
  def __init__(self, ctype, size):
    self.headers, self.size, self.read = {"Content-Type": ctype}, size, 0

  def __enter__(self):
    return self

  def __exit__(self, *a):
    pass

  def iter_content(self, n):
    while self.read < self.size:
      self.read += n
      yield b"<p>" + b"x" * (n - 3)


def test_huge_pages_are_cut_and_non_html_skipped(monkeypatch):
  big = FakeResponse("text/html", 50_000_000)
  monkeypatch.setattr(search_svc.requests, "get", lambda *a, **k: big)
  search_svc._page_text("https://example.com/huge")
  assert big.read <= search_svc.MAX_PAGE_BYTES + 64_000
  pdf = FakeResponse("application/pdf", 1000)
  monkeypatch.setattr(search_svc.requests, "get", lambda *a, **k: pdf)
  assert search_svc._page_text("https://example.com/a.pdf") == "" and pdf.read == 0
  assert search_svc._page_text("file:///etc/passwd") == ""


# --- voice -----------------------------------------------------------------------------

def test_text_is_cleaned_before_speaking():
  out = voice.clean_for_speech("**Gym** at [V-HUB](https://x.y) 📅 ✅  now")
  assert out == "Gym at V-HUB now"
  assert len(voice.clean_for_speech("a" * 5000)) == voice.MAX_SPOKEN_CHARS


def test_empty_or_huge_audio_is_not_transcribed(monkeypatch):
  monkeypatch.setattr(voice, "_whisper", lambda: pytest.fail("whisper loaded"))
  assert voice.transcribe(b"") == ("", None)
  assert voice.transcribe(b"0" * (voice.MAX_AUDIO_BYTES + 1)) == ("", None)


def test_transcription_stops_after_the_limit(monkeypatch):
  segs = [NS(start=i * 30, text=f"part{i}") for i in range(100)]
  monkeypatch.setattr(voice, "_whisper", lambda: NS(transcribe=lambda *a, **k: (iter(segs), NS(language="en"))))
  text, lang = voice.transcribe(b"audio")
  assert lang == "en" and text.split()[-1] == "part4"   # 0..120 s


# --- map + weather -------------------------------------------------------------------

def test_geocoding_is_cached(monkeypatch):
  calls = []

  class Geo:
    def __init__(self, user_agent):
      pass

    def geocode(self, q, timeout):
      calls.append(q)
      return NS(latitude=40.42, longitude=-3.70, address="Gran Vía")
  map_svc._geocode.cache_clear()
  monkeypatch.setattr(map_svc, "Nominatim", Geo)
  for _ in range(5):
    map_svc.get_madrid_map("Gran Via")
  assert len(calls) == 1


def test_geocoding_failure_falls_back_to_center(monkeypatch):
  map_svc._geocode.cache_clear()
  monkeypatch.setattr(map_svc, "Nominatim", lambda user_agent: NS(geocode=lambda *a, **k: 1 / 0))
  assert map_svc._geocode("Nowhere") == map_svc.CENTER


def test_weather_failure_returns_none_and_text_says_so():
  assert weather_svc.get_madrid_weather() is None   # network is forbidden in unit tests
  assert weather_svc.weather_text(None) == "(weather unavailable)"
