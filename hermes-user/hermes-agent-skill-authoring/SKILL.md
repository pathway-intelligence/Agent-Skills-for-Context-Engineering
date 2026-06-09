---
name: hermes-agent-skill-authoring
description: "Author in-repo SKILL.md: frontmatter, validator, structure."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [skills, authoring, hermes-agent, conventions, skill-md]
    related_skills: [writing-plans, requesting-code-review]
---

# Authoring Hermes-Agent Skills (in-repo)

## Overview

There are two places a SKILL.md can live:

1. **User-local:** `~/.hermes/skills/<maybe-category>/<name>/SKILL.md` — personal, not shared. Created via `skill_manage(action='create')`.
2. **In-repo (this skill is about this case):** `/home/bb/hermes-agent/skills/<category>/<name>/SKILL.md` — committed, shipped with the package. Use `write_file` + `git add`. `skill_manage(action='create')` does NOT target this tree.

## When to Use

- User asks you to add a skill "in this branch / repo / commit"
- You're committing a reusable workflow that should ship with hermes-agent
- You're editing an existing skill under `/home/bb/hermes-agent/skills/` (use `patch` for small edits, `write_file` for rewrites; `skill_manage` still works for patch on in-repo skills, but not for `create`)

## Required Frontmatter

Source of truth: `tools/skill_manager_tool.py::_validate_frontmatter`. Hard requirements:

- Starts with `---` as the first bytes (no leading blank line).
- Closes with `\n---\n` before the body.
- Parses as a YAML mapping.
- `name` field present.
- `description` field present, ≤ **1024 chars** (`MAX_DESCRIPTION_LENGTH`).
- Non-empty body after the closing `---`.

Peer-matched shape used by every skill under `skills/software-development/`:

```yaml
---
name: my-skill-name               # lowercase, hyphens, ≤64 chars (MAX_NAME_LENGTH)
description: Use when <trigger>. <one-line behavior>.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [short, descriptive, tags]
    related_skills: [other-skill, another-skill]
---
```

`version` / `author` / `license` / `metadata` are NOT enforced by the validator, but every peer has them — omit and your skill sticks out.

## Size Limits

- Description: ≤ 1024 chars (enforced).
- Full SKILL.md: ≤ 100,000 chars (enforced as `MAX_SKILL_CONTENT_CHARS`, ~36k tokens).
- Peer skills in `software-development/` sit at **8-14k chars**. Aim for that range. If you're pushing past 20k, split into `references/*.md` and reference them from SKILL.md.

## Peer-Matched Structure

Every in-repo skill follows roughly:

```
# <Title>

## Overview
One or two paragraphs: what and why.

## When to Use
- Bulleted triggers
- "Don't use for:" counter-triggers

## <Topic sections specific to the skill>
- Quick-reference tables are common
- Code blocks with exact commands
- Hermes-specific recipes (tests via scripts/run_tests.sh, ui-tui paths, etc.)

## Common Pitfalls
Numbered list of mistakes and their fixes.

## Verification Checklist
- [ ] Checkbox list of post-action verifications

## One-Shot Recipes (optional)
Named scenarios → concrete command sequences.
```

Not every section is mandatory, but `Overview` + `When to Use` + actionable body + pitfalls are the minimum for the skill to feel like a peer.

## Directory Placement

```
skills/<category>/<skill-name>/SKILL.md
```

Categories currently in repo (confirm with `ls skills/`): `autonomous-ai-agents`, `creative`, `data-science`, `devops`, `dogfood`, `email`, `gaming`, `github`, `leisure`, `mcp`, `media`, `mlops/*`, `note-taking`, `productivity`, `red-teaming`, `research`, `smart-home`, `social-media`, `software-development`.

Pick the closest existing category. Don't invent new top-level categories casually.

## Workflow

1. **Survey peers** in the target category:
   ```
   ls skills/<category>/
   ```
   Read 2-3 peer SKILL.md files to match tone and structure.
2. **Check validator constraints** in `tools/skill_manager_tool.py` if unsure.
3. **Draft** with `write_file` to `skills/<category>/<name>/SKILL.md`.
4. **Validate locally**:
   ```python
   import yaml, re, pathlib
   content = pathlib.Path("skills/<category>/<name>/SKILL.md").read_text()
   assert content.startswith("---")
   m = re.search(r'\n---\s*\n', content[3:])
   fm = yaml.safe_load(content[3:m.start()+3])
   assert "name" in fm and "description" in fm
   assert len(fm["description"]) <= 1024
   assert len(content) <= 100_000
   ```
5. **Git add + commit** on the active branch.
6. **Note:** the CURRENT session's skill loader is cached — `skill_view` / `skills_list` will not see the new skill until a new session. This is expected, not a bug.

## Cross-Referencing Other Skills

`metadata.hermes.related_skills` unions both trees (`skills/` in-repo and `~/.hermes/skills/`) at load time. You CAN reference a user-local skill from an in-repo skill, but it won't resolve for other users who clone the repo fresh. Prefer referencing only in-repo skills from in-repo skills. If a frequently-referenced skill lives only in `~/.hermes/skills/`, consider promoting it to the repo.

## Answering Skill Provenance Questions

When the user asks whether `/some-name` is "native", "where is this skill from", or "who authored it", do not infer from the slash form. Load the skill with `skill_view(name="some-name")` and answer from the frontmatter and returned path:

- Report `author`, `version`, `license`, `path` / `skill_dir`, and any provenance tags such as `imported` or `claude`.
- Distinguish core Hermes slash commands from slash-style skill invocation. Core commands are runtime features (`/help`, `/model`, `/tools`, `/reload-mcp`). A name that resolves through `skill_view` is an installed skill/playbook, even if the user invokes it as `/name`.
- Avoid saying "not Hermes native" without qualification. Better: "not a core runtime slash command; it is an installed Hermes skill from <author/source>."
- If the author is `Hermes Agent`, it may be bundled/catalog-provided rather than personally authored by the user. If the author is `Claude import` or the tags include `imported, claude`, describe it as imported Claude skill content.

## Importing or Symlinking Claude Skills into Hermes

When the user asks to import or symlink Claude skills, check both global and repo-local Claude skill directories:

- Global: `~/.claude/skills`
- Repo root: `<repo>/.claude/skills`
- App/package local, when working in a subdirectory: `<repo>/<app>/.claude/skills`

Keep each source in a separate Hermes category so provenance stays legible and duplicate names do not overwrite each other:

- `imported-claude-global`
- `imported-claude-repo-root`
- `imported-claude-repo`

For a true import/copy, use the helper:

```bash
python ~/.hermes/skills/software-development/hermes-agent-skill-authoring/scripts/import_claude_skills.py \
  --source ~/.claude/skills \
  --category imported-claude-global
python ~/.hermes/skills/software-development/hermes-agent-skill-authoring/scripts/import_claude_skills.py \
  --source .claude/skills \
  --category imported-claude-repo-root
python ~/.hermes/skills/software-development/hermes-agent-skill-authoring/scripts/import_claude_skills.py \
  --source my-app/.claude/skills \
  --category imported-claude-repo
```

If the user explicitly says "symlink them", do not copy or normalize. Replace existing imported copies with symlinks to the Claude source directories, but preserve any replaced directories in a backup outside `~/.hermes/skills` so Hermes does not scan duplicate backup copies:

```python
from pathlib import Path
from datetime import datetime
import os, shutil

home = Path.home()
hermes = Path(os.environ.get("HERMES_HOME", home / ".hermes"))
skills = hermes / "skills"
backup = hermes / "backups" / "claude-skill-symlink-backups" / datetime.now().strftime("%Y%m%d-%H%M%S")
roots = [
    (home / ".claude" / "skills", skills / "imported-claude-global"),
    (Path.cwd() / ".claude" / "skills", skills / "imported-claude-repo-root"),
    (Path.cwd() / "my-app" / ".claude" / "skills", skills / "imported-claude-repo"),
]
for source_root, dest_root in roots:
    if not source_root.exists():
        continue
    dest_root.mkdir(parents=True, exist_ok=True)
    for source in sorted(p for p in source_root.iterdir() if p.is_dir() or p.is_symlink()):
        dest = dest_root / source.name
        target = source.resolve() if source.is_symlink() else source
        if dest.is_symlink() and dest.resolve() == target.resolve():
            continue
        if dest.exists() or dest.is_symlink():
            saved = backup / dest.relative_to(skills)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dest), str(saved))
        os.symlink(str(target), str(dest))
```

Avoid bulk-importing or symlinking stale nested `.claude/worktrees/...` copies unless the user explicitly asks; they are usually archived worktree duplicates and pollute the library.

After import/symlink, verify all three levels:

1. Source count equals Hermes symlink/import count.
2. `ls -la ~/.hermes/skills/imported-claude-*` shows the expected targets and no broken symlinks.
3. `hermes skills list` shows representative skills under the intended imported categories, not under a backup directory.

### Claude commands are not skills

If the user names something like `get_context` and it is missing from Hermes, check `<repo>/.claude/commands/*.md` as well as `.claude/skills`. Claude commands are plain markdown command files, not skill directories, so Hermes will not load them unless you create a wrapper skill.

Use a separate category:

- `~/.hermes/skills/imported-claude-repo-commands/<command>/SKILL.md`
- `~/.hermes/skills/imported-claude-repo-commands/<command>/CLAUDE_COMMAND.md -> <repo>/.claude/commands/<command>.md`

The wrapper `SKILL.md` must have valid Hermes frontmatter and a short body telling the agent to follow the linked `CLAUDE_COMMAND.md` when the user invokes `/<command>` or asks for that workflow. Keep the original command file symlinked so repo edits stay live.

Important: a root-level `CLAUDE_COMMAND.md` will not show up in `skill_view`'s `linked_files`; only `references/`, `templates/`, `scripts/`, and `assets/` are advertised. When executing an imported command wrapper, explicitly read `<skill_dir>/CLAUDE_COMMAND.md`, or put the symlink under `references/CLAUDE_COMMAND.md` if you want discovery.

Do not recursively import `.claude/worktrees/...` command copies unless explicitly requested; they are usually stale duplicates.

For a detailed recipe and wrapper template, see `references/claude-skill-command-imports.md`.

In an active Hermes TUI, run `/reload-skills` or start a fresh session.

## Org-Wide Skill Bundling and Daily Sync

Use this when the user asks to consolidate skills across multiple repos, agent frameworks, or generated skill folders into one maintained library. Treat this as a class-level bundling job, not a one-off copy operation.

Recommended pattern:

1. **Choose a bundle repo/root** such as `<org>/skills` and make it a git repo if it is not one already.
2. **Write a deterministic sync script** instead of hand-copying. It should:
   - scan org roots plus `~/.hermes/skills` when requested;
   - discover Hermes/Claude/agent skills via `SKILL.md`;
   - discover `.claude/commands/*.md` and `.claude/agents/*.md` and wrap them as valid Hermes skills;
   - discover `CLAUDE.md` / `AGENTS.md` as context-wrapper skills;
   - write a manifest with source path, kind, category, destination, and source hash;
   - add a `SOURCE.md` or equivalent provenance file to copied skill dirs.
3. **Skip rotten duplicates and generated trash** by default: `.git`, `node_modules`, build/cache dirs, virtualenvs, and especially `.claude/worktrees/**`. Claude worktrees are usually stale snapshots; importing them pollutes the library with duplicates.
4. **Route by domain before generic categories.** If paths or names mention a product/domain such as Patty, Patrick, invoices, purchases, SKUs, sales, restaurants, etc., place them into that domain bundle rather than a generic imported folder. Commands/agents can stay in `claude-commands` / `claude-agents` because the wrapper name and manifest preserve source provenance.
5. **Normalize invalid source skills only in the bundle copy.** If a discovered `SKILL.md` lacks Hermes frontmatter, prepend synthetic frontmatter in the bundled copy with `author: Pathway skill bundler` (or equivalent), `source_path`, and `tags: [imported, bundled, normalized]`. Do not silently mutate the source repo unless the user asked.
6. **Automate sync + commit with Hermes cron when launchd/system schedulers are fussy.** Put a shell wrapper under `~/.hermes/scripts/`, then create a `cronjob` with `no_agent=True`, `script=<wrapper>`, `deliver=local`, and a cron schedule. The wrapper should run the sync script, `git add`, commit if changed, and log to the bundle repo. Use launchd only when you actually need macOS-native scheduling; background automation from Hermes is simpler and avoids macOS Full Disk Access surprises.
7. **Verify the pantry is cooked:** run the sync once, validate every bundled `SKILL.md` starts with frontmatter and has `name` + `description`, inspect manifest counts, check `git status --short`, and confirm the cron job is scheduled.

Pitfalls:

- Do not recursively ingest the generated bundle repo into itself.
- Do not assume auto-commit means auto-push; report clearly when no git remote is configured.
- BSD/macOS `date` may not support GNU flags like `date -Is`; use `date '+%Y-%m-%dT%H:%M:%S%z'` in portable shell wrappers.
- If a scheduler fails due to local macOS permission state, capture the working automation route, not a permanent claim that the scheduler/tool is broken.

## Editing Existing In-Repo Skills

- **Small fix (typo, added pitfall, tightened trigger):** `skill_manage(action='patch', name=..., old_string=..., new_string=...)` works fine on in-repo skills.
- **Major rewrite:** `write_file` the whole SKILL.md. `skill_manage(action='edit')` also works but requires supplying the full new content.
- **Adding supporting files:** `write_file` to `skills/<category>/<name>/references/<file>.md`, `templates/<file>`, or `scripts/<file>`. `skill_manage(action='write_file')` also works and enforces the references/templates/scripts/assets subdir allowlist.
- **Always commit** the edit — in-repo skills are source, not runtime state.

## Common Pitfalls

1. **Using `skill_manage(action='create')` for an in-repo skill.** It writes to `~/.hermes/skills/`, not the repo tree. Use `write_file` for in-repo creation.

2. **Leading whitespace before `---`.** The validator checks `content.startswith("---")`; any leading blank line or BOM fails validation.

3. **Description too generic.** Peer descriptions start with "Use when ..." and describe the *trigger class*, not the one task. "Use when debugging X" > "Debug X".

4. **Forgetting the author/license/metadata block.** Not validator-enforced, but every peer has it; omitting makes the skill look half-finished.

5. **Writing a skill that duplicates a peer or existing docs rule.** Before creating, `ls skills/<category>/` and open 2-3 peers. Also search docs/plans/existing skills for the concept name and operating rule, not just exact skill directories. If the procedure already exists conceptually (for example in an orchestrator/worker skill or ADR), patch that umbrella instead of adding a duplicate sibling skill. Prefer extending an existing skill to creating a narrow sibling.

6. **Forgetting to clean related-skill pointers after pruning a duplicate.** If you remove a duplicate skill, also remove it from `metadata.hermes.related_skills` and verify no committed skill still references it.

6. **Writing a skill that duplicates an existing documented procedure.** Search the repo's docs and existing skills for the concept before adding a new skill, not just exact skill names. If docs/ADRs/worker skills already encode the procedure (for example a bounded mini-grill with a 10-question ideal max / 15-question emergency max), do not add a second "grill" skill. Fold missing instructions into the existing umbrella skill, add a reference file if session detail matters, and remove stale `related_skills` entries when deleting the duplicate.

7. **Expecting the current session to see the new skill.** It won't. The skill loader is initialized at session start. Verify in a fresh session or via `skill_view` using the exact path.

7. **Linking to skills that don't exist in-repo.** `related_skills: [some-user-local-skill]` works for you but breaks for other clones. Prefer only in-repo links.

## Verification Checklist

- [ ] File is at `skills/<category>/<name>/SKILL.md` (not in `~/.hermes/skills/`)
- [ ] Frontmatter starts at byte 0 with `---`, closes with `\n---\n`
- [ ] `name`, `description`, `version`, `author`, `license`, `metadata.hermes.{tags, related_skills}` all present
- [ ] Name ≤ 64 chars, lowercase + hyphens
- [ ] Description ≤ 1024 chars and starts with "Use when ..."
- [ ] Total file ≤ 100,000 chars (aim for 8-15k)
- [ ] Structure: `# Title` → `## Overview` → `## When to Use` → body → `## Common Pitfalls` → `## Verification Checklist`
- [ ] `related_skills` references resolve in-repo (or are explicitly OK to be user-local)
- [ ] `git add skills/<category>/<name>/ && git commit` completed on the intended branch
