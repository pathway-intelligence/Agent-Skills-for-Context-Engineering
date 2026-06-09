---
name: escalate-to-worktree
description: "Escalate the current Hermes session into a fresh git worktree + its own herdr workspace, resume THIS session there with a 'continue' nudge, then wind down in the original pane. Use when work needs to move off the main checkout into an isolated branch/worktree (e.g. building a PR) while running inside herdr (HERDR_ENV=1)."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [herdr, worktree, git, session, escalate]
    related_skills: [herdr, github-pr-workflow]
---

# Escalate to worktree

Move the current session's work into an isolated git worktree running in its own herdr workspace, hand the live Hermes session over to a fresh pane there, and stop work in the original pane. Use when the task should not run on the main checkout (building a PR, risky edits, parallel branch).

PRECONDITIONS:
- `HERDR_ENV=1` (else this skill does not apply — say so and stop). See the `herdr` skill for the pane/workspace API.
- You're in a git repo. Know the branch name and a short slug for the worktree.

## Steps

1. **Get your current session id** (you'll resume THIS session, not start a blank one):
   ```bash
   hermes sessions list | head -3   # top row is the current session; copy its ID column
   ```
   The ID looks like `20260603_094648_dcb344`. Capture it as SESSION_ID.

2. **Create the worktree** off origin/main (or the intended base) on a new branch:
   ```bash
   REPO=$(git rev-parse --show-toplevel); NAME=$(basename "$REPO")
   SLUG=my-feature                      # short kebab slug for this work
   BRANCH=fix/my-feature
   WT="$HOME/.herdr/worktrees/$NAME/$SLUG"
   git -C "$REPO" fetch origin --quiet
   git -C "$REPO" worktree add -b "$BRANCH" "$WT" origin/main
   ```

3. **Create a herdr workspace pointed at the worktree** (no-focus so you don't yank the user):
   ```bash
   WS=$(herdr workspace create --cwd "$WT" --label "$SLUG" --no-focus \
     | python3 -c 'import sys,json;print(json.load(sys.stdin)["result"]["workspace"]["workspace_id"])')
   ROOT=$(herdr pane list | python3 -c 'import sys,json
r=json.load(sys.stdin)["result"]; ps=r["panes"] if isinstance(r,dict) else r
import os
print(next(p["pane_id"] for p in ps if p.get("workspace_id")=="'"$WS"'"))')
   ```
   NOTE: `pane list` `result` may be a dict (`result.panes`) or a list — handle both (see herdr skill). Workspace create returns `result.workspace`, `result.tab`, `result.root_pane`.

4. **Resume THIS session in the new pane**, with a continue nudge so it picks up where you left off, in the worktree cwd:
   ```bash
   herdr pane run "$ROOT" "cd $WT && hermes --resume $SESSION_ID --pass-session-id -z 'continue — you are now in the worktree at $WT on branch $BRANCH. Pick up the task from here.'"
   # confirm it came up
   herdr wait output "$ROOT" --match "continue" --timeout 30000 || true
   herdr pane read "$ROOT" --source recent --lines 20
   ```
   `--resume <id>` reloads the full session history; `-z` injects the first prompt; `--pass-session-id` lets the resumed agent know its own id.

5. **Wind down in the original pane.** Tell the user the work has moved (give the workspace label, worktree path, branch, and that the session is now live in the new pane). Do NOT keep doing the task here — the resumed pane owns it now. Stop after the handoff message.

## Pitfalls
- Resume the CURRENT session id, not a new one — otherwise the new pane has no context. Get it from `hermes sessions list` (top row).
- Always `--no-focus` on workspace/pane create; the user decides when to switch.
- herdr can't physically move an existing pane between workspaces — you spawn a fresh pane in the new workspace and resume into it. Any throwaway pane (e.g. a bug-view) in the old workspace should be closed with `herdr pane close <id>`.
- Worktree path convention here: `~/.herdr/worktrees/<repo>/<slug>` (matches existing herdr worktrees on this machine).
- If `git worktree add` fails because the branch exists, either reuse it (drop `-b`) or pick a new slug.
- Verify the resume actually launched (`pane read`) before declaring the handoff done — don't assume.
- Fresh worktrees have NO node_modules / installed deps. Before running `eslint`/`vitest`/`next build` in a JS worktree, run `npm install` first or the linters fail with missing-plugin errors. Python worktrees similarly may lack the venv — `py_compile` works without deps but imports may not resolve in LSP (harmless).
- Pathway web worktrees must use the prod DB env for dev servers unless explicitly told otherwise. For `pathway-web`, symlink BOTH `<worktree>/my-app/.env.local` and `<worktree>/my-app/.env.development.local` to `/Users/akash/Desktop/pathway/pathway-web/my-app/.env.local` before `npm run dev`; `.env.development.local` overrides `.env.local` in `next dev`, so do not point it at the development env by accident. Restart the dev server after changing env symlinks. Verify the pane log says `Environments: .env.development.local, .env.local`.
- When the work spans TWO repos (e.g. a backend predicate in one repo + the UI that consumes it in another), make ONE worktree+PR per repo and say so explicitly in each PR body ("pairs with <other PR>"). Don't pretend a single PR covers both — call out the split honestly.
- GREEN UNIT TESTS ≠ WORKING CODE. A test that constructs its own inputs can pass while the production path never produces those inputs. This session: a freshness predicate was unit-tested by injecting `details` directly, but the API route's SELECT didn't fetch the `details` column, so in prod that branch was dead code — passing tests gave false confidence. Before trusting tests, verify the REAL call path supplies the data the unit under test reads (check the actual DB query's selected columns, the actual request shape). When feasible, validate the core logic against PROD data (read-only psql), not just synthetic fixtures.
- FILTER/AGGREGATE BEFORE PAGINATION, never after. If you post-filter rows the DB already paginated (`.range()`/`.limit()` + offset), you only filter the current page → wrong totals, short/empty pages, counts that drift per page. Fetch the full matching set (capped), filter/transform, THEN slice the page in memory; compute `total` from the filtered set length, not the DB count. Applies to any read endpoint that hides/derives rows after the query.
- INNER CATCH-ALL MAKES YOUR OUTER HANDLER DEAD CODE. Before wrapping a call in `try/except` to handle a specific error (e.g. skip on FK 23503), check whether the callee ALREADY catches that exception internally and swallows it (logs + continues / returns "success"). If it does, your outer handler never fires AND the operation silently looks successful with corrupt/partial state (this session: `process_dish` caught the recipe_costs upsert FK violation, logged it, returned — so the worker marked the dish succeeded with a missing child cost and enqueued parents on bad data). The fix is to RE-RAISE the specific error at the inner catch (`if "23503" in str(e): raise`) so it propagates to where you actually handle it; keep the log-and-continue for everything else. Trace the exception's real path before assuming an outer guard works — automated review bots reliably flag this as "dead code".
- EXPECT AND WELCOME AUTOMATED PR REVIEW. These repos run Codex/Devin/Claude review bots on every PR. They catch real P1s (the two above were both bot-flagged, both genuine). When a bot comment lands: triage honestly — fix the real ones immediately, reply on the thread explaining the fix commit, and clearly mark anything genuinely out-of-scope or pre-existing rather than silently ignoring it.
- DISTINGUISH YOUR FAILURES FROM INHERITED ONES. When CI `test` is red, pull `gh run view <id> --log-failed`, strip ANSI, and find the actual `❯ ... N failed` lines (passing tests log expected errors — that's noise, not failure). If the failing suites are unrelated to your change and spread across the codebase, reproduce one locally on your branch: if it fails without touching your files, it's pre-existing from the base branch. Say so on the PR so a reviewer doesn't bounce your green change for inherited red.

## Reference
See `references/pathway-data-bug-pr-workflow.md` for the end-to-end pattern used on the Pathway repos: diagnose a data/loop bug from Render logs → confirm root cause against the live Postgres (psql via PATTY_DATABASE_URL) → build the fix in a worktree → write a unit test → verify the fix logic against prod data BEFORE committing → open the PR.
