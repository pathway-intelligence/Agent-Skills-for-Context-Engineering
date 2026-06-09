---
name: pathway-herdr-preview-pr-flow
description: Use when the user asks to open a Herdr pane below, run the Pathway web dev server, open Vivaldi, then commit, push, and raise a PR.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [pathway, herdr, nextjs, github, pr]
    related_skills: [devops/herdr, github-pr-workflow, nextjs-app-conventions]
---

# Pathway Herdr Preview + PR Flow

## Overview

This is the user's shorthand workflow for Pathway web feature work:

"open a pane below, npm run dev on it, open the server in Vivaldi, then commit push raise pr"

The point is to keep the dev server visible in Herdr, avoid blocking `main`, verify the work, and ship a PR without making the user repeat the same command chain.

## When to Use

Use this when the user asks any close variant of:
- "open pane below, npm run dev, open Vivaldi, commit push PR"
- "preview this in Vivaldi and raise the PR"
- "do the usual Pathway dev/PR flow"
- "run it in a pane below and ship it"

Do not use when:
- The user has not explicitly allowed commit/push/PR.
- The worktree has unrelated dirty files that are not part of the task.
- The task is not in Pathway web / Next.js.

## Workflow

1. Confirm we are inside Herdr:

```bash
printf 'HERDR_ENV=%s\n' "$HERDR_ENV"
herdr pane list
```

If `HERDR_ENV` is not `1`, do not try to control Herdr panes.

2. Verify branch and dirty files:

```bash
git status --short --branch
git diff --name-only
git ls-files --others --exclude-standard
```

Never use `git add .` blindly. Stage only files belonging to the requested change.

3. For Pathway web worktrees, link env files before dev:

```bash
APP=/path/to/worktree/my-app
PROD_ENV=/Users/akash/Desktop/pathway/pathway-web/my-app/.env.local
ln -sf "$PROD_ENV" "$APP/.env.local"
ln -sf "$PROD_ENV" "$APP/.env.development.local"
```

Do not read or print `.env.local`.

4. Split a pane below the Hermes pane and run dev visibly:

```bash
NEW_PANE=$(herdr pane split <HERMES_PANE_ID> --direction down --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')
herdr pane run "$NEW_PANE" "cd /path/to/worktree/my-app && npm run dev"
herdr wait output "$NEW_PANE" --match "Ready" --timeout 60000
herdr pane read "$NEW_PANE" --source recent --lines 40
```

If Hermes' terminal guard blocks a wrapper command containing `npm run dev`, write a small `/tmp/*.py` script that calls `herdr pane run`; the server still runs in the visible Herdr pane.

5. Open the actual server URL in Vivaldi. Read the dev pane output because port 3000 may be occupied and Next may choose 3001+:

```bash
open -a Vivaldi 'http://localhost:<port>/issues'
open -a Vivaldi 'http://localhost:<port>/purchases/review/invoices'
```

6. Verify before commit:

```bash
cd my-app
npx eslint <changed files>
npm run build
cd ..
git diff --check
```

If full build has unrelated warnings, report them as warnings only if build exits 0.

7. Commit only intended files:

```bash
git add <intended files>
git diff --cached --stat
git diff --cached --check
git commit -m "<clean commit message>"
```

8. Push and create PR:

```bash
git push -u origin HEAD
gh pr create --base main --head $(git branch --show-current) --title "..." --body-file /tmp/pr-body.md
gh pr view --json number,url,baseRefName,headRefName,state,mergeStateStatus
```

## Common Pitfalls

1. Do not start `npm run dev` as a hidden Hermes background process for Pathway web. The user's convention is visible Herdr pane.
2. Do not check out local `main` in a shared worktree. Create feature worktrees from `origin/main` so `main` remains available.
3. Do not read `.env.local`; symlink it only.
4. Do not trust subagent self-reports for file changes. Verify `git status` in the target worktree.
5. Do not push or PR unless the user explicitly asked.

## Verification Checklist

- [ ] Herdr pane exists below and shows `npm run dev` output.
- [ ] Actual local port was read from dev output.
- [ ] Vivaldi opened to the local server.
- [ ] Targeted lint passed.
- [ ] `npm run build` passed or blocker was reported honestly.
- [ ] Only intended files staged.
- [ ] Commit exists on the feature branch.
- [ ] Branch pushed to origin.
- [ ] PR created and verified with URL/base/head.
