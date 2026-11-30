"""Performance tracking: what gets recorded, and the summaries built from it."""
import asyncio
import json

import pytest

import config
from conftest import OWNER_ID, event
from core import assistant, perf


def records():
  return perf.recent(1000)


def test_one_record_per_answer_with_route_and_stages(fake_llm, calendar):
  calendar([event("Gym")])
  assistant.ask_text("jadwal hari ini?", [], "id", owner=True)      # code path
  assistant.ask_text("what should I wear?", [], "en", owner=True)   # AI path
  assistant.ask_text("cek email dia", [], "id", owner=False)        # blocked
  r = records()
  assert [(x["kind"], x["route"]) for x in r] == [("text", "schedule"), ("text", "ai"), ("text", "blocked")]
  assert all(x["total_ms"] >= 0 and x["model"] == config.LLM_MODEL for x in r)
  assert r[0]["owner"] is True and r[2]["owner"] is False and r[1]["lang"] == "en"


def test_nothing_anyone_asked_is_stored(fake_llm, calendar):
  calendar([])
  assistant.ask_text("my secret question about Ana", [], "en", owner=True)
  raw = open(config.PERF_FILE).read()
  assert "secret" not in raw and "Ana" not in raw


def test_ollama_numbers_are_converted():
  m = perf.llm_metrics({"model": "qwen2.5:3b", "load_duration": 2_000_000_000,
                        "prompt_eval_count": 600, "prompt_eval_duration": 4_000_000_000,
                        "eval_count": 60, "eval_duration": 1_000_000_000}, 7200.4)
  assert m == {"model": "qwen2.5:3b", "wall_ms": 7200, "load_ms": 2000, "prompt_tokens": 600,
               "prefill_ms": 4000, "read_tps": 150.0, "gen_tokens": 60, "gen_ms": 1000,
               "write_tps": 60.0}
  assert perf.llm_metrics({}, 5)["read_tps"] is None   # cached prompt / missing fields


def test_real_ai_call_records_ollama_metrics(monkeypatch, calendar):
  calendar([])

  class Resp:
    def raise_for_status(self):
      pass

    def json(self):
      return {"model": "qwen2.5:3b", "message": {"content": "Wear a coat."},
              "prompt_eval_count": 500, "prompt_eval_duration": 2_000_000_000,
              "eval_count": 20, "eval_duration": 500_000_000, "load_duration": 0}
  monkeypatch.setattr("core.brain.requests.post", lambda *a, **k: Resp())
  monkeypatch.setattr(config, "OLLAMA_NUM_THREAD", 4)
  sent = []
  real_post = lambda url, json, timeout: sent.append(json) or Resp()  # noqa: E731
  monkeypatch.setattr("core.brain.requests.post", real_post)
  assistant.ask_text("what should I wear?", [], "en", owner=True)
  (r,) = records()
  assert r["llm"][0]["read_tps"] == 250.0 and r["llm"][0]["write_tps"] == 40.0
  assert "ai" in r["spans"] and sent[0]["options"]["num_thread"] == 4


def test_spans_add_up_and_survive_threads():
  """The bot answers inside asyncio.to_thread: its stages must land in the same record."""
  def work_in_thread():
    with perf.span("calendar"):
      pass

  with perf.request("text") as trace:
    with perf.span("ai"):
      pass
    with perf.span("ai"):
      pass
    asyncio.run(asyncio.to_thread(work_in_thread))
  assert set(trace["spans"]) == {"ai", "calendar"}
  assert records()[0]["spans"].keys() == {"ai", "calendar"}


def test_spans_outside_a_request_are_ignored():
  with perf.span("ai"):
    pass
  perf.route("ai")
  perf.llm({}, 1)
  assert records() == []


def test_tool_calls_and_email_and_search_are_timed(fake_llm, calendar, monkeypatch):
  from conftest import tool_call
  calendar([event("Gym", days=1)])
  fake_llm.replies = [tool_call("delete_event", event=1), {"content": "Tap to confirm."}]
  assistant.ask_text("delete the gym tomorrow", [], "en", owner=True)
  monkeypatch.setattr(assistant, "get_recent_emails", lambda: [])
  assistant.ask_text("any emails?", [], "en", owner=True)
  monkeypatch.setattr(assistant, "web_search", lambda q: "SOURCE: x\n10:00")
  fake_llm.replies = [{"content": "prado hours"}, {"content": "10:00"}]
  assistant.ask_text("search prado hours", [], "en", owner=True)
  edit, email, search = records()
  assert edit["route"] == "edit" and "tool:delete_event" in edit["spans"]
  assert email["route"] == "email" and "gmail" in email["spans"]
  assert search["route"] == "search" and "web_search" in search["spans"]


def test_voice_and_speech_are_timed(monkeypatch, calendar):
  from types import SimpleNamespace as NS
  from core import voice
  calendar([])
  monkeypatch.setattr(voice, "_loaded", set())
  monkeypatch.setattr(voice, "_whisper", lambda: NS(transcribe=lambda *a, **k: (
      iter([NS(start=0, text="jadwal besok")]), NS(language="id"))))
  assistant.ask_voice(b"audio", [], "id", owner=True)
  assistant.ask_voice(b"audio", [], "id", owner=True)
  first, second = records()
  assert first["kind"] == "voice" and first["route"] == "schedule"
  assert "whisper_load" in first["spans"] and "whisper_load" not in second["spans"]
  assert "speech_to_text" in second["spans"]
  monkeypatch.setattr(voice, "_ffmpeg_ogg", lambda wav: b"OggS")
  monkeypatch.setattr(voice, "speak_wav", lambda text, lang: b"RIFF")
  monkeypatch.setattr(assistant, "speak_wav", lambda text, lang: b"RIFF")
  assert assistant.speak(assistant.Reply("hi", "en"), "ogg") == b"OggS"
  speak = records()[-1]
  assert (speak["kind"], speak["route"]) == ("speak", "ogg") and "ogg_convert" in speak["spans"]


def test_percentiles():
  assert perf.pct([], 50) == 0
  assert perf.pct([5], 95) == 5
  assert perf.pct([1, 2, 3, 4], 50) == 2.5
  assert perf.pct(list(range(1, 101)), 95) == pytest.approx(95.05)


def _fake(route, total, spans=None, llm=()):
  return {"kind": "text", "route": route, "total_ms": total, "spans": spans or {}, "llm": list(llm),
          "t": "2026-11-30T20:00:00+01:00", "model": "qwen2.5:3b"}


def test_summary_numbers():
  call = perf.llm_metrics({"prompt_eval_count": 600, "prompt_eval_duration": 3e9,
                           "eval_count": 50, "eval_duration": 1e9, "load_duration": 4e9}, 8000)
  rs = [_fake("schedule", 50, {"calendar": 40}) for _ in range(9)] + \
       [_fake("ai", 8000, {"ai": 7900, "weather": 100}, [call])]
  s = perf.summarize(rs)
  assert s["routes"]["text:schedule"] == {"count": 9, "p50_ms": 50, "p95_ms": 50, "max_ms": 50}
  assert s["stages"]["ai"]["share"] > 90 and list(s["stages"])[0] == "ai"   # biggest first
  assert s["ai"]["read_tps_p50"] == 200.0 and s["ai"]["write_tps_p50"] == 50.0
  assert s["ai"]["cold_loads"] == 1 and s["ai"]["prefill_share"] == 75.0
  assert s["slowest"][0]["total_ms"] == 8000
  text = perf.format_summary(rs)
  assert "text:schedule" in text and "200.0 tokens/s" in text and "8.0s" in text
  assert perf.format_summary([]).startswith("No performance data")


def test_log_is_trimmed_and_never_breaks_answers(monkeypatch, fake_llm, calendar):
  calendar([])
  monkeypatch.setattr(perf, "KEEP", 5)
  for _ in range(12):
    assistant.ask_text("jadwal?", [], "id", owner=True)
  assert len(open(config.PERF_FILE).readlines()) <= 10
  monkeypatch.setattr(config, "PERF_FILE", "/nonexistent/dir/perf.jsonl")
  assert assistant.ask_text("jadwal?", [], "id", owner=True).text   # still answers


def test_command_line_summary(capsys, fake_llm, calendar):
  calendar([])
  assistant.ask_text("jadwal?", [], "id", owner=True)
  perf.main(["--json"])
  assert json.loads(capsys.readouterr().out)["count"] == 1


def test_benchmark_tags_its_scenarios(fake_llm, calendar):
  calendar([])
  with perf.tags(scenario="ai_chat", run=2):
    assistant.ask_text("hi", [], "en", owner=True)
  assert records()[-1]["scenario"] == "ai_chat" and records()[-1]["run"] == 2


def test_perf_dashboards_are_owner_only(monkeypatch):
  import bot
  from types import SimpleNamespace as NS
  from unittest import mock
  out = []

  def upd(chat_id):
    msg = NS(text="/perf", reply_text=mock.AsyncMock(side_effect=lambda t, **k: out.append((chat_id, t))))
    return NS(effective_chat=NS(id=chat_id, type="private"), effective_message=msg, message=msg)
  ctx = NS(chat_data={}, args=None)
  asyncio.run(bot.cmd_perf(upd(999), ctx))
  assert out == []
  asyncio.run(bot.cmd_perf(upd(OWNER_ID), ctx))
  assert out[0][1].startswith("⏱️ Performance")
