#!/usr/bin/env bash
# Reproducible one-command research pipeline (path-independent).
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
exec "${PYTHON:-python}" -u src/run_pipeline.py "$@"
