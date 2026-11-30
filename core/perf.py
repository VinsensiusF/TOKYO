"""Performance tracking: where each answer's time goes.

Every answer writes ONE line to PERF_FILE (secrets/perf.jsonl): its total time,
the time of each stage (calendar, email, web search, prompt, AI, speech...),
and the AI's own numbers from Ollama (tokens read and written, tokens per
second, model load time). Only timings are stored, never what was asked.

Read it:  owner web sidebar "⏱️ Performance", /perf on Telegram, or
          docker compose exec web python -m core.perf [--last 500] [--json]
"""
from __future__ import annotations

import argparse
import contextvars
import json
import logging
import time
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import config
from core.storage import atomic_write, locked

KEEP = 2000  # newest records kept; trimmed once the file doubles
_trace: contextvars.ContextVar[dict | None] = contextvars.ContextVar("perf_trace", default=None)
_tags: contextvars.ContextVar[dict] = contextvars.ContextVar("perf_tags", default={})


# --- recording -----------------------------------------------------------------

@contextmanager
def request(kind: str, **fields):
  """Wrap one answer (kind = "text", "voice", "speak"). Spans inside it, in this
  thread or in threads started with asyncio.to_thread, are added to it."""
  trace = {"kind": kind, "route": None, "spans": {}, "llm": [], **_tags.get(), **fields}
  token = _trace.set(trace)
  start = time.perf_counter()
  try:
    yield trace
  finally:
    trace["total_ms"] = round((time.perf_counter() - start) * 1000)
    _trace.reset(token)
    _write(trace)


@contextmanager
def tags(**fields):
  """Extra fields for every answer recorded inside (the benchmark labels its scenarios)."""
  token = _tags.set({**_tags.get(), **fields})
  try:
    yield
  finally:
    _tags.reset(token)


@contextmanager
def span(name: str):
  """Time a stage. Repeated stages add up (two AI calls = one "ai" total)."""
  start = time.perf_counter()
  try:
    yield
  finally:
    trace = _trace.get()
    if trace is not None:
      ms = (time.perf_counter() - start) * 1000
      trace["spans"][name] = round(trace["spans"].get(name, 0) + ms)


def route(name: str) -> None:
  """Which path answered: schedule, ai, email, search, edit, blocked..."""
  trace = _trace.get()
  if trace is not None:
    trace["route"] = name


def llm_metrics(response: dict, wall_ms: float) -> dict:
  """Ollama's own timing fields (nanoseconds) -> milliseconds + tokens/s."""
  ns = lambda key: response.get(key, 0) / 1e6  # noqa: E731
  read, wrote = response.get("prompt_eval_count", 0), response.get("eval_count", 0)
  prefill_ms, gen_ms = ns("prompt_eval_duration"), ns("eval_duration")
  return {
      "model": response.get("model", config.LLM_MODEL),
      "wall_ms": round(wall_ms),
      "load_ms": round(ns("load_duration")),
      "prompt_tokens": read,
      "prefill_ms": round(prefill_ms),
      "read_tps": round(read / prefill_ms * 1000, 1) if prefill_ms else None,
      "gen_tokens": wrote,
      "gen_ms": round(gen_ms),
      "write_tps": round(wrote / gen_ms * 1000, 1) if gen_ms else None,
  }


def llm(response: dict, wall_ms: float) -> None:
  trace = _trace.get()
  if trace is not None:
    trace["llm"].append(llm_metrics(response, wall_ms))


def _write(trace: dict) -> None:
  """Never raises: measuring must not break answering."""
  trace["t"] = datetime.now(ZoneInfo(config.TZ)).isoformat(timespec="seconds")
  trace.setdefault("model", config.LLM_MODEL)
  try:
    with locked(config.PERF_FILE):  # web + bot write the same file
      with open(config.PERF_FILE, "a") as f:
        f.write(json.dumps(trace, ensure_ascii=False) + "\n")
      with open(config.PERF_FILE) as f:
        lines = f.readlines()
      if len(lines) > 2 * KEEP:
        atomic_write(config.PERF_FILE, "".join(lines[-KEEP:]))
  except OSError as e:
    logging.warning("Performance log unavailable: %s", e)


# --- reading -------------------------------------------------------------------

def recent(n: int = 500, path: str | None = None) -> list[dict]:
  try:
    with open(path or config.PERF_FILE) as f:
      lines = f.readlines()[-n:]
  except FileNotFoundError:
    return []
  out = []
  for line in lines:
    try:
      out.append(json.loads(line))
    except json.JSONDecodeError:
      continue
  return out


def pct(values: list[float], p: float) -> float:
  """Percentile with linear interpolation (p50 = median, p95 = 'slow days')."""
  values = sorted(values)
  if not values:
    return 0.0
  k = (len(values) - 1) * p / 100
  lo, hi = int(k), min(int(k) + 1, len(values) - 1)
  return values[lo] + (values[hi] - values[lo]) * (k - lo)


def summarize(records: list[dict]) -> dict:
  """Numbers per route, per stage, and for the AI calls."""
  routes: dict[str, list[dict]] = {}
  for r in records:
    routes.setdefault(f"{r['kind']}:{r.get('route') or '-'}", []).append(r)
  out = {"count": len(records), "routes": {}, "stages": {}, "ai": {}}
  for name, rs in sorted(routes.items(), key=lambda kv: -len(kv[1])):
    totals = [r["total_ms"] for r in rs]
    out["routes"][name] = {"count": len(rs), "p50_ms": round(pct(totals, 50)),
                           "p95_ms": round(pct(totals, 95)), "max_ms": max(totals)}
  stages: dict[str, list[float]] = {}
  for r in records:
    for s, ms in r["spans"].items():
      stages.setdefault(s, []).append(ms)
  grand = sum(sum(v) for v in stages.values()) or 1
  for s, v in sorted(stages.items(), key=lambda kv: -sum(kv[1])):
    out["stages"][s] = {"count": len(v), "p50_ms": round(pct(v, 50)), "p95_ms": round(pct(v, 95)),
                        "share": round(sum(v) / grand * 100, 1)}
  calls = [c for r in records for c in r["llm"]]
  if calls:
    num = lambda key: [c[key] for c in calls if c.get(key)]  # noqa: E731
    out["ai"] = {
        "calls": len(calls),
        "models": sorted({c["model"] for c in calls}),
        "prompt_tokens_p50": round(pct(num("prompt_tokens"), 50)),
        "read_tps_p50": round(pct(num("read_tps"), 50), 1),
        "gen_tokens_p50": round(pct(num("gen_tokens"), 50)),
        "write_tps_p50": round(pct(num("write_tps"), 50), 1),
        "cold_loads": sum(1 for c in calls if c["load_ms"] > 1000),
        "prefill_share": round(sum(num("prefill_ms")) /
                               ((sum(num("prefill_ms")) + sum(num("gen_ms"))) or 1) * 100, 1),
    }
  out["slowest"] = [{k: r.get(k) for k in ("t", "kind", "route", "total_ms")}
                    for r in sorted(records, key=lambda r: -r["total_ms"])[:5]]
  return out


def _s(ms: float) -> str:
  return f"{ms / 1000:.1f}s" if ms >= 1000 else f"{round(ms)}ms"


def format_summary(records: list[dict]) -> str:
  if not records:
    return "No performance data yet. Ask TOKYO something first."
  s = summarize(records)
  lines = [f"Last {s['count']} answers", "", "ANSWER TIME BY ROUTE   count   typical   slow(p95)   worst"]
  for name, r in s["routes"].items():
    lines.append(f"  {name:20} {r['count']:>5}   {_s(r['p50_ms']):>7}   {_s(r['p95_ms']):>9}   {_s(r['max_ms']):>5}")
  lines += ["", "WHERE THE TIME GOES     share   typical   slow(p95)"]
  for name, r in s["stages"].items():
    lines.append(f"  {name:20} {r['share']:>5}%   {_s(r['p50_ms']):>7}   {_s(r['p95_ms']):>9}")
  if s["ai"]:
    a = s["ai"]
    lines += ["", f"AI ({', '.join(a['models'])}, {a['calls']} calls)",
              f"  reads  {a['prompt_tokens_p50']} tokens at {a['read_tps_p50']} tokens/s (typical)",
              f"  writes {a['gen_tokens_p50']} tokens at {a['write_tps_p50']} tokens/s (typical)",
              f"  reading the prompt = {a['prefill_share']}% of AI time; cold model loads: {a['cold_loads']}"]
  lines += ["", "SLOWEST"] + [f"  {_s(r['total_ms']):>6}  {r['kind']}:{r['route']}  {r['t']}" for r in s["slowest"]]
  return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
  ap = argparse.ArgumentParser(description="TOKYO performance summary")
  ap.add_argument("--last", type=int, default=500, help="how many recent answers")
  ap.add_argument("--file", help="read another perf file (e.g. a benchmark)")
  ap.add_argument("--json", action="store_true", help="machine-readable output")
  args = ap.parse_args(argv)
  records = recent(args.last, args.file)
  print(json.dumps(summarize(records), indent=1) if args.json else format_summary(records))


if __name__ == "__main__":
  main()
