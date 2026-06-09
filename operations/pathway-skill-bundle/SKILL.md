---
name: pathway-skill-bundle
description: Use when installing, syncing, troubleshooting, or sharing the Pathway bundled skills repo across Hermes, Claude, and Codex.
version: 1.0.0
author: Pathway skill bundler
license: UNLICENSED
metadata:
  hermes:
    tags: [pathway, skills, installer, hermes, claude, codex, sync]
    related_skills: [hermes-agent-skill-authoring]
---

# Pathway Skill Bundle

## Overview

This repo is the shareable Pathway skill pantry. It bundles Hermes skills, Claude skills, `.agents` skills, Claude commands, Claude agents, project context files, and selected Hermes plugins into one git-tracked repo.

Use this skill when someone asks how to install the pantry, refresh it, connect it to Claude/Codex/Hermes, or fix the daily auto-sync.

## Install

From a fresh clone placed at `pathway/skills` beside the other Pathway repos:

```bash
cd pathway/skills
./install.sh
```

The default org root is the parent of the skills clone (`pathway/`). Future syncs scan every repo inside that folder. If the clone lives elsewhere, run `./install.sh --org-root /path/to/pathway`.

The installer links:

- Hermes categories into `~/.hermes/skills/pathway-*`
- Hermes plugins into `~/.hermes/plugins/pathway-*`
- Claude skills into `~/.claude/skills/pathway-*`
- Claude command files into `~/.claude/commands/pathway-*.md`
- Claude agent files into `~/.claude/agents/pathway-*.md`
- Codex skills into `~/.codex/skills/pathway-*`

Restart Claude/Codex/Hermes after install. In Hermes, `/reload-skills` is usually enough.

## Common Commands

```bash
./install.sh --dry-run
./install.sh --no-schedule
./install.sh --copy
./install.sh --org-root ~/Desktop/pathway
./install.sh --push
python3 scripts/sync_skill_bundles.py --commit
~/.pathway-skill-bundle/sync-and-commit.sh
```

## Daily Sync

The installer writes `~/.pathway-skill-bundle/sync-and-commit.sh` and installs a crontab block marked with:

```text
# BEGIN PATHWAY_SKILL_BUNDLE_SYNC
# END PATHWAY_SKILL_BUNDLE_SYNC
```

The scheduled wrapper:

1. `git pull --ff-only` if the clone has a remote.
2. Runs `scripts/sync_skill_bundles.py --commit`.
3. Re-runs `scripts/install_bundled_skills.py --no-schedule` so newly discovered categories/skills are linked.
4. Optionally pushes if installed with `--push`.

## Weekly Curator

The installer also schedules the Hermes skill curator against this repo every Monday at 04:30 by default:

```text
# BEGIN PATHWAY_SKILL_BUNDLE_CURATOR
# END PATHWAY_SKILL_BUNDLE_CURATOR
```

The wrapper `scripts/curate-skill-bundle.sh` creates a small private Hermes home at `~/.pathway-skill-bundle/curator-hermes-home` and symlinks its `skills/` directory to this repo. That lets `hermes curator run` operate on the bundled skill pantry without requiring the repo to be cloned under `~/.hermes/skills`. Any curator edits are committed as `chore: weekly skill curator (...)`.

Skip this with:

```bash
./install.sh --no-curator
```

## Troubleshooting

- If no remote is configured, auto-commit still works locally but pull/push do nothing.
- If a teammate's org root is not the parent of the skills clone, reinstall with `./install.sh --org-root /path/to/pathway`.
- If symlinks are not allowed, reinstall with `./install.sh --copy`.
- Existing non-symlink files are backed up under `~/.pathway-skill-bundle/backups/` before replacement.
- Do not ingest `.claude/worktrees/**`; those are stale duplicate snapshots.

## Verification Checklist

- [ ] `./install.sh --dry-run` shows Hermes, Claude, and Codex targets.
- [ ] `~/.hermes/skills/pathway-*` exists.
- [ ] `~/.claude/skills/pathway-*` exists.
- [ ] `~/.codex/skills/pathway-*` exists.
- [ ] `crontab -l` contains the Pathway sync marker block unless installed with `--no-schedule`.
- [ ] `git status --short` in the skills repo is clean after sync.
