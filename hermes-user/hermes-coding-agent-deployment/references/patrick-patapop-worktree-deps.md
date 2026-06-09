# Patrick / Patapop worktree dependency policy

Session lesson from deploying Hermes Patrick with fixed Patapop workers on a small exe.dev VM.

## Symptom

A single worker task on `pathway-web` filled a 25GB root disk after creating a correct git worktree and running dependency installs for validation. The failure looked like:

- Kanban task blocked with `ENOSPC` / `No space left on device`.
- `df -h /workspace` at 100%.
- Worker tried to delete `node_modules` / npm cache and triggered approval because deletion commands are rightly guarded.

The git workflow was not the problem. `git worktree list` showed the worker worktree was linked to the base repo correctly. The bloat came from `npm ci` creating a full `node_modules` inside the worker worktree.

## Durable rule

For multi-worker coding agents, only env files may be symlinked into worker worktrees. Never symlink dependency directories such as `node_modules`, `.next`, `.turbo`, caches, or build outputs between orchestrator/base/shared checkouts and worker worktrees. `node_modules` symlinks cause package-manager, native-module, and absolute-path issues.

For Node/Next repos:

1. Create a normal git worktree per branch/task.
2. If the worktree needs production/dev env, symlink only the appropriate env file, usually `my-app/.env.local`, from the canonical repo/env location. Remove/avoid `.env.development.local` unless explicitly required, because it overrides `.env.local`.
3. Do not run `npm ci` automatically inside each worker worktree.
4. Check disk first: `df -h . /workspace`.
5. If dependencies are required and disk is healthy, run the repo's normal install command in that worktree. Do not create or reuse dependency symlinks.
6. If free disk is low (under ~5GB) or the task is copy/UI-only, prefer lightweight validation (`git diff --check`, targeted static inspection, existing tests only if deps already exist) and block/comment before installing deps.

## Safe cleanup targets

Usually safe/rebuildable:

- Worker worktree `my-app/node_modules` when it is a real directory and not the only shared copy.
- npm caches such as `/var/data/hermes/profiles/<worker>/home/.npm/_cacache`.
- Docker build cache: `docker builder prune -af`.

Do not blindly remove:

- repo checkouts or `.git`
- `$HERMES_HOME/state.db`, `sessions`, `profiles`, `kanban.db`
- source files or worker diffs

## Important nuance

`npm ci` may delete/recreate `node_modules`, and dependency trees can embed absolute paths/native artifacts. That is why `node_modules` must remain local to the checkout that installed it. Do not use symlinks as a disk-saving shortcut; use lightweight validation, request more disk, or run validation from a prepared non-worker checkout instead.
