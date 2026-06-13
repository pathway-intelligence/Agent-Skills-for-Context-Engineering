---
name: skill-library-symlink-operations
description: Audit and repair shared skill-library symlinks across Hermes, Claude, and Codex when a bundled skills repo is used as the source of truth.
version: 1.0.0
metadata:
  hermes:
    tags: [skills, symlinks, hermes, claude, codex, pathway]
---

# Skill Library Symlink Operations

## When to use

Use when a user asks whether a shared skills repo is correctly linked into Hermes, Claude, Codex, or other agent runtimes, or when skills appear missing/stale after a sync.

## Core workflow

1. Locate the canonical skills repo and installer.
2. Run the installer dry-run first, e.g. `./install.sh --dry-run --org-root <org-root>`, to see expected targets.
3. Audit all runtime skill directories for symlinks whose names belong to the shared bundle.
4. Classify each target:
   - OK: symlink resolves under the canonical skills repo.
   - Broken: symlink target does not exist.
   - Wrong-target: symlink resolves outside the canonical repo.
   - Non-symlink local extra: real local file/directory; report it, do not delete it unless asked.
5. Restore missing tracked repo directories before relinking. If a category is missing from the working tree but exists in git HEAD, restore it with `git restore <category>`.
6. Remove only broken or wrong-target symlinks.
7. Rerun installer without changing schedules unless the user asked for schedule changes, e.g. `./install.sh --no-schedule --org-root <org-root>`.
8. Re-audit and require zero broken/wrong-target symlinks before claiming success.

## Pathway-specific targets

For the Pathway bundled skills repo, audit:

- `~/.hermes/skills/pathway*`
- `~/.hermes/plugins/pathway*`
- `~/.claude/skills/pathway*`
- `~/.claude/commands/pathway*`
- `~/.claude/agents/pathway*`
- `~/.codex/skills/pathway*`

The canonical repo is usually:

```text
~/Desktop/pathway/skills
```

## Common failure pattern

A tracked category directory such as `hermes-user/` can be deleted from the skills repo working tree while symlinks remain in Claude/Codex/Hermes. This produces hundreds of broken links even though the installer itself still exists.

Fix:

```bash
cd ~/Desktop/pathway/skills
git cat-file -e HEAD:hermes-user && git restore hermes-user
# remove stale symlinks that point to missing/non-repo paths
./install.sh --no-schedule --org-root ~/Desktop/pathway
```

## Reporting standard

Report counts by runtime:

```text
Hermes skills: ok=<n> broken=0 wrong=0 non_symlink=<n>
Hermes plugins: ok=<n> broken=0 wrong=0 non_symlink=<n>
Claude skills: ok=<n> broken=0 wrong=0
Claude commands: ok=<n> broken=0 wrong=0
Claude agents: ok=<n> broken=0 wrong=0
Codex skills: ok=<n> broken=0 wrong=0
```

Also report whether sync/curator cron markers are installed, but do not install schedules during repair unless requested.

## Pitfalls

- Do not delete real non-symlink local extras; they may be hand-authored skills/plugins.
- Do not treat a dirty skills repo as failure by itself. Symlink health and repo cleanliness are separate facts.
- Do not reinstall with schedule changes unless the user asked for schedules.
- Do not create a second duplicate skills repo to fix broken links; repair the canonical repo/links first.
