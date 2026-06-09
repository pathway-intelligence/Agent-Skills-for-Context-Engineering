#!/usr/bin/env bash
set -euo pipefail

ROOT="/Users/akash/Desktop/pathway/skills"
LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/sync-$(date +%Y%m%d).log"

{
  echo "[$(date -Is)] starting Pathway skill bundle sync"
  /usr/bin/env python3 "$ROOT/scripts/sync_skill_bundles.py" --commit --message "chore: sync bundled skills ($(date +%Y-%m-%d))"
  echo "[$(date -Is)] done"
} >> "$LOG" 2>&1
