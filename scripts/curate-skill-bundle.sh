#!/usr/bin/env bash
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE_DIR="${PATHWAY_SKILL_CURATOR_HOME:-$HOME/.pathway-skill-bundle/curator-hermes-home}"
LOG_DIR="$REPO/logs"
LOG="$LOG_DIR/curator-$(date +%Y%m%d).log"

mkdir -p "$STATE_DIR" "$LOG_DIR"

# Hermes curator operates on $HERMES_HOME/skills. Point that at this repo without
# moving the repo or requiring users to clone into ~/.hermes.
if [ -e "$STATE_DIR/skills" ] || [ -L "$STATE_DIR/skills" ]; then
  current="$(readlink "$STATE_DIR/skills" 2>/dev/null || true)"
  if [ "$current" != "$REPO" ]; then
    rm -rf "$STATE_DIR/skills"
    ln -s "$REPO" "$STATE_DIR/skills"
  fi
else
  ln -s "$REPO" "$STATE_DIR/skills"
fi

{
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] starting Pathway skill bundle curator"
  echo "repo=$REPO"
  echo "state_dir=$STATE_DIR"
  if command -v hermes >/dev/null 2>&1; then
    HERMES_HOME="$STATE_DIR" hermes curator run
  else
    echo "ERROR: hermes command not found; install Hermes before running curator" >&2
    exit 127
  fi
  cd "$REPO"
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git add .
    if ! git diff --cached --quiet; then
      git commit -m "chore: weekly skill curator ($(date +%Y-%m-%d))"
    else
      echo "no curator changes to commit"
    fi
  fi
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] done"
} >> "$LOG" 2>&1
