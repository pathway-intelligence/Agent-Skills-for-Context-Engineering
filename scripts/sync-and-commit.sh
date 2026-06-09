#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/sync-$(date +%Y%m%d).log"

{
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] starting Pathway skill bundle sync"
  /usr/bin/env python3 "$ROOT/scripts/sync_skill_bundles.py" --commit --message "chore: sync bundled skills ($(date +%Y-%m-%d))"
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] done"
} >> "$LOG" 2>&1
