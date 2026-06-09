# Claude Skill and Command Imports into Hermes

## Session Learning

A user may say they "can't find a Claude skill" when the artifact is actually a Claude command under `.claude/commands/*.md`, not a directory under `.claude/skills/`. Hermes only loads skills that have a `SKILL.md`, so raw Claude command markdown files need a small Hermes wrapper skill.

## Source Locations to Check

- User-level skills: `~/.claude/skills`
- Repo-level skills: `<repo>/.claude/skills`
- App/package-level skills: `<repo>/<app>/.claude/skills`
- Repo-level commands: `<repo>/.claude/commands/*.md`

Avoid recursively importing nested `.claude/worktrees/...` copies unless explicitly requested; they are usually stale duplicates from old worktrees.

## Symlink Pattern for Skills

Keep provenance in separate Hermes categories:

- `~/.hermes/skills/imported-claude-global/<name>` -> user-level Claude skill target
- `~/.hermes/skills/imported-claude-repo-root/<name>` -> repo-root Claude skill target
- `~/.hermes/skills/imported-claude-repo/<name>` -> app/package Claude skill target

If replacing copied imports with symlinks, move replaced directories to `~/.hermes/backups/...`, not anywhere under `~/.hermes/skills`, because Hermes scans backup directories under `skills/` and shows duplicate/stale skills.

## Wrapper Pattern for Commands

For each `<repo>/.claude/commands/<command>.md`, create:

```text
~/.hermes/skills/imported-claude-repo-commands/<command>/SKILL.md
~/.hermes/skills/imported-claude-repo-commands/<command>/CLAUDE_COMMAND.md -> <repo>/.claude/commands/<command>.md
```

`SKILL.md` should contain valid Hermes frontmatter and point to `CLAUDE_COMMAND.md`. The original command file remains symlinked so edits in `.claude/commands` stay visible.

Important pitfall: `skill_view` only advertises support files under `references/`, `templates/`, `scripts/`, and `assets/`. A root-level `CLAUDE_COMMAND.md` symlink will not appear in `linked_files`. When using one of these command wrappers, explicitly read `<skill_dir>/CLAUDE_COMMAND.md` before executing the command workflow. If you want automatic linked-file discovery, put the symlink under `references/CLAUDE_COMMAND.md` instead and update the wrapper body accordingly.

Minimal wrapper:

```markdown
---
name: get_context
description: "Imported Claude repo command /get_context: Deeply analyze and understand a code file referenced by the user, including its key dependencies."
---

# get_context

This is an imported Claude repo-level command from:
`/path/to/repo/.claude/commands/get_context.md`

Follow the linked command instructions exactly when the user invokes `/get_context` or asks for this workflow.

See `CLAUDE_COMMAND.md` in this skill directory.
```

## Verification

- Count source directories/files and imported symlinks/wrappers.
- Check for broken symlinks.
- Run `hermes skills list` and confirm representative entries show under the intended imported category, not under a backup path.
- Use `skill_view("get_context")` for a command wrapper smoke test.
- Tell the active TUI user to run `/reload-skills`; otherwise start a fresh Hermes session.
