# Disk-efficient Node validation for multi-worker coding agents

Use this when a deployed Hermes coding agent runs multiple repo checkouts/worktrees and Node/Next.js validation.

## Problem pattern

A small UI/text change can fill a small VM if a worker creates a separate worktree and then runs full dependency installs inside it:

1. Worker edits a small file in an isolated worktree.
2. `npm test` fails because `node_modules` or dev deps are absent.
3. Worker runs `npm ci`.
4. `NODE_ENV=production` may omit dev deps, so the worker runs `npm ci --include=dev`.
5. A large per-worktree `node_modules` plus Docker build/cache usage fills the shared VM root disk.
6. At 0 bytes free, logging, Kanban DB writes, git commits, and validation fail; cleanup commands may need approval because they match destructive delete patterns.

This is not necessarily a Docker container quota. In common compose deployments, `/workspace`, `$HERMES_HOME`, and `/var/lib/docker` share the VM root disk.

## Better default behavior for workers

Before any dependency install:

```bash
df -h / /workspace "$HERMES_HOME" 2>/dev/null || true
du -sh /workspace/* "$HERMES_HOME"/* 2>/dev/null | sort -h | tail -30 || true
```

Rules of thumb:

- Do not run `npm ci` automatically in every isolated worktree.
- If `node_modules` is absent, start with lightweight validation:
  - `git diff --check`
  - targeted syntax/static inspection
  - relevant existing test inspection
  - browser/static evidence only if already runnable
- Ask/block before installing dependencies when disk free is low (for example <5GB) or when a change is small enough that full install is disproportionate.
- Prefer an existing canonical checkout with dependencies, a shared package-manager store, or a pre-baked validation image over per-worktree dependency installs.
- For raw cleanup, delete only generated/rebuildable directories after approval: `node_modules`, package-manager caches, build outputs. Never delete `.git`, source checkouts, `$HERMES_HOME/state.db`, sessions, memories, or profile directories.

## Safe cleanup examples

```bash
rm -rf /workspace/<worker-worktree>/my-app/node_modules
rm -rf "$HERMES_HOME/profiles/<worker>/home/.npm/_cacache"
docker builder prune -af
docker image prune -af
docker volume prune -f
```

Avoid broad `docker system prune -af --volumes` unless persistent data is confirmed bind-mounted outside Docker volumes.

## When to increase disk anyway

Even with efficient validation, production coding agents that build Docker images, keep multiple repo checkouts, create worktrees, and validate Next.js/Node apps should have more than a 25GB root disk. Prefer 50GB minimum; 80-100GB is more comfortable for parallel workers.
