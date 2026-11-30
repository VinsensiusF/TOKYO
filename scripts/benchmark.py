"""TOKYO benchmark: the same real questions, timed stage by stage.

Run with scripts/benchmark.sh (inside Docker). Uses the real AI, your real
calendar, Gmail and weather, READ-ONLY: calendar writes are blocked, and the
edit scenario only *proposes* a change (it is never confirmed).

  scripts/benchmark.sh                       3 runs of every scenario
  scripts/benchmark.sh --runs 5 --cold       also measure loading the AI from scratch
  scripts/benchmark.sh --model qwen2.5:7b    compare another model (must be pulled)
  scripts/benchmark.sh --threads 4           compare AI CPU thread counts
  scripts/benchmark.sh --skip search,email   leave out scenarios

Results: benchmarks/<date>-<model>-<threads>.json (system info + summary + every
record) and the same summary printed here.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # noqa: E402

import config  # noqa: E402
from core import assistant, context, perf  # noqa: E402
from services import calendar_svc  # noqa: E402

OUT_DIR = os.getenv("BENCH_DIR", "benchmarks")


def system_info() -> dict:
  info = {"python": platform.python_version(), "machine": platform.machine(),
          "cpus_visible": os.cpu_count(), "model": config.LLM_MODEL,
          "num_thread": config.OLLAMA_NUM_THREAD or "auto", "num_ctx": 4096,
          "whisper": config.WHISPER_MODEL}
  try:
    with open("/proc/meminfo") as f:
      info["ram_gb"] = round(int(f.readline().split()[1]) / 1024 / 1024, 1)
  except OSError:
    pass
  try:
    show = requests.post(f"{config.OLLAMA_URL}/api/show", json={"model": config.LLM_MODEL}, timeout=30).json()
    info["model_details"] = show.get("details", {})
    ps = requests.get(f"{config.OLLAMA_URL}/api/ps", timeout=10).json().get("models", [])
    for m in ps:
      if m.get("name") == config.LLM_MODEL:
        vram, size = m.get("size_vram", 0), m.get("size", 1)
        info["model_on"] = "GPU" if vram >= size else ("CPU" if vram == 0 else f"{round(vram / size * 100)}% GPU")
        info["model_ram_gb"] = round(size / 1e9, 1)
  except requests.RequestException as e:
    info["ollama_error"] = str(e)
  return info


def unload_model() -> None:
  requests.post(f"{config.OLLAMA_URL}/api/generate", json={"model": config.LLM_MODEL, "keep_alive": 0}, timeout=60)


def block_writes() -> None:
  def refuse(*a, **k):
    raise RuntimeError("benchmark is read-only")
  for name in ("update_event", "delete_event", "add_deadline"):
    setattr(calendar_svc, name, refuse)
  assistant.add_deadline = refuse
  assistant.brain.handlers["add_deadline"] = lambda **k: "Not added (benchmark is read-only)."


def scenarios(skip: set[str]) -> list[tuple[str, callable]]:
  context.invalidate("agenda")
  events = context.events() or []
  writable = next((e for e in events if e.get("writable")), None)
  voice_question = assistant.speak(assistant.Reply("What do I have tomorrow?", "en"))

  out = [
      ("schedule", lambda: assistant.ask_text("What do I have tomorrow?", [], "en", owner=True)),
      ("ai_chat", lambda: assistant.ask_text("What should I wear today?", [], "en", owner=True)),
      ("ai_followup", lambda: assistant.ask_text("And if it rains later?", [
          {"role": "user", "content": "What should I wear today?"},
          {"role": "assistant", "content": "A light jacket."}], "en", owner=True)),
      ("family_ai", lambda: assistant.ask_text("Is Alex busy tomorrow evening?", [], "en", owner=False)),
      ("email", lambda: assistant.ask_text("Any important emails?", [], "en", owner=True)),
      ("search", lambda: assistant.ask_text("Search Museo del Prado opening hours", [], "en", owner=True)),
      ("voice_in", lambda: assistant.ask_voice(voice_question, [], "en", owner=True)),
      ("voice_out", lambda: assistant.speak(assistant.Reply(
          "Tomorrow you have two classes, at ten and at four. Take an umbrella.", "en"), "ogg")),
  ]
  if writable:
    out.insert(4, ("edit_proposal", lambda: assistant.ask_text(
        f"Move the event '{writable['summary']}' to 15:00", [], "en", owner=True)))
  return [(n, f) for n, f in out if n not in skip]


def main() -> None:
  ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  ap.add_argument("--runs", type=int, default=3)
  ap.add_argument("--model")
  ap.add_argument("--threads", type=int)
  ap.add_argument("--cold", action="store_true", help="unload the AI first: measures a cold start")
  ap.add_argument("--skip", default="", help="comma list: schedule,ai_chat,email,search,voice_in,...")
  args = ap.parse_args()
  if args.model:
    config.LLM_MODEL = args.model
  if args.threads:
    config.OLLAMA_NUM_THREAD = args.threads

  stamp = datetime.now().strftime("%Y%m%d-%H%M")
  name = f"{stamp}-{config.LLM_MODEL.replace(':', '_')}-t{config.OLLAMA_NUM_THREAD or 'auto'}"
  os.makedirs(OUT_DIR, exist_ok=True)
  config.PERF_FILE = os.path.join(OUT_DIR, f"{name}.jsonl")  # keep the live log clean
  block_writes()

  print(f"TOKYO benchmark · model {config.LLM_MODEL} · threads {config.OLLAMA_NUM_THREAD or 'auto'} · {args.runs} runs")
  if args.cold:
    unload_model()
    with perf.tags(scenario="cold_start"):
      assistant.ask_text("Hi", [], "en", owner=True)
  else:  # warm up: load the AI and voices so run 1 isn't a load
    with perf.tags(scenario="warmup"):
      assistant.ask_text("Hi", [], "en", owner=True)
  plan = scenarios({s for s in args.skip.split(",") if s})
  for run in range(1, args.runs + 1):
    for scenario, fn in plan:
      context._cache.pop("weather", None)  # real fetch each run, like a fresh answer
      start = time.perf_counter()
      try:
        with perf.tags(scenario=scenario, run=run):
          fn()
        status = "ok"
      except Exception as e:  # noqa: BLE001
        status = f"error: {e}"
      print(f"  run {run}  {scenario:14} {time.perf_counter() - start:6.1f}s  {status}", flush=True)

  records = [r for r in perf.recent(100_000) if r.get("scenario") not in (None, "warmup")]
  by_scenario = {}
  for r in records:
    by_scenario.setdefault(r["scenario"], []).append(r["total_ms"])
  table = {s: {"runs": len(v), "p50_ms": round(perf.pct(v, 50)), "max_ms": max(v)}
           for s, v in by_scenario.items()}
  report = {"name": name, "system": system_info(), "scenarios": table,
            "summary": perf.summarize(records), "records": records}
  path = os.path.join(OUT_DIR, f"{name}.json")
  with open(path, "w") as f:
    json.dump(report, f, indent=1, ensure_ascii=False)

  print("\nSYSTEM", json.dumps(report["system"]))
  print("\nSCENARIO          typical    worst")
  for s, v in table.items():
    print(f"  {s:15} {v['p50_ms'] / 1000:7.1f}s {v['max_ms'] / 1000:7.1f}s")
  print("\n" + perf.format_summary(records))
  print(f"\nSaved: {path}")


if __name__ == "__main__":
  main()
