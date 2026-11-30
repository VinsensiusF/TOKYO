#!/usr/bin/env bash
# Benchmark TOKYO with real services, read-only. Options: see scripts/benchmark.py
#   scripts/benchmark.sh --runs 3
#   scripts/benchmark.sh --model qwen2.5:7b --threads 4
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p benchmarks
docker compose build -q web
exec docker compose run --rm -T -v "$PWD/benchmarks:/bench" -e BENCH_DIR=/bench web \
  python scripts/benchmark.py "$@"
