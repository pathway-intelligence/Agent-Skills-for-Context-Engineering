# Patrick Kanban post-task audit and PR handoff lessons

Use this when Patrick/Patapops finish a coding task and the operator asks what happened, whether browser verification was real, why pushes/deploys failed, or why Patrick still appears busy.

## Reconstruct the truth from task/session artifacts

For a completed Patrick coding flow, inspect all three layers before summarizing:

1. Kanban task(s): implementation card, reviewer card, comments, events, runs, metadata.
2. Git state: worker branch, integration branch, remote refs, PR metadata.
3. Runtime processes/logs: Hermes `processes.json`, `ps`, and agent logs for background dev servers or stale terminal jobs.

A common flow is:
- Patapop implements on a worker branch.
- Reviewer reviews the local branch, not necessarily a GitHub PR.
- Patrick later pushes the worker branch, merges it into an integration branch, runs final validation, pushes the integration branch, and opens one final PR.

Do not collapse those into one vague “reviewed and pushed” statement. Name which branch/commit was reviewed, which branch was pushed, and whether the review was local or GitHub PR-based.

## Browser verification: curl is not a browser

For UI-visible Pathway work, be precise:

- `GET /route` returning HTTP 200 is route/server smoke only.
- Static SSR HTML checks are not client UI verification when the UI is hydrated/client-rendered.
- A reviewer claiming “browser/dev smoke attempted” may have only run terminal HTTP probes.
- Real browser verification requires Playwright/browser tooling, a screenshot, DOM inspection through a browser, or equivalent local browser automation.
- If Playwright/local browser is unavailable, state: “No real browser/UI verification was performed; only HTTP smoke/static-render tests ran.”

For Patrick/Patapop reviewer cards, prefer adding an explicit acceptance line for UI changes:

```text
Use Playwright/local browser if available. If unavailable, explicitly report “no browser verification performed”; curl/urllib HTTP checks do not count as browser verification.
```

## Background terminal/process cleanup

After final validation, check for lingering dev servers or build processes. A stale `next start`, `next dev`, or watcher can make Patrick look like he is still “working in terminal” even after Kanban is idle.

Checklist:

```bash
hermes kanban list
hermes kanban stats
cat /var/data/hermes/processes.json
for p in /var/data/hermes/profiles/patapop-*; do [ -f "$p/processes.json" ] && cat "$p/processes.json"; done
ps -eo pid,ppid,stat,etime,cmd | grep -E 'next|npm|node|hermes|kanban' | grep -v grep
```

If a stale Next server remains from validation, kill it and clear dead entries from `processes.json`. Do not report Kanban as active when only a leftover validation server is running.

## Worktree symlink hygiene

For Patrick/Patapop worktrees, symlink only env files when needed (usually `my-app/.env.local`). Never symlink dependency/build directories such as `node_modules`, `.next`, `.turbo`, caches, or build outputs between worktrees/checkouts; these cause package-manager, native-module, and path issues. If deps are missing, use lightweight validation, install normally in the worktree when disk allows, or validate from a prepared non-worker checkout. During audits, scan and remove only `node_modules` symlinks, not real directories:

```bash
find /workspace -maxdepth 6 -type l -name node_modules -print -exec readlink {} \;
find /workspace -maxdepth 6 -type l -name node_modules -exec unlink {} \;
```

## GitHub App auth inside Hermes terminal sandboxes

Hermes terminal sandboxes can scrub `GH_TOKEN`, `GITHUB_TOKEN`, and GitHub App env vars from passthrough. Manual shell tests that source `/var/data/hermes/.env` may pass while Patrick’s own terminal tool still cannot push.

Robust wrapper pattern:
- Mint a GitHub App installation token at startup whenever App credentials are present.
- Write `GIT_ASKPASS` so it can read the generated token from `/var/data/hermes/.env` directly, not only from environment variables.
- Write `~/.config/gh/hosts.yml` so `gh` works without token env passthrough.
- Verify with token env explicitly removed:

```bash
env -u GH_TOKEN -u GITHUB_TOKEN gh auth status
env -u GH_TOKEN -u GITHUB_TOKEN GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh GIT_TERMINAL_PROMPT=0 git ls-remote https://github.com/pathway-intelligence/pathway-web.git HEAD
env -u GH_TOKEN -u GITHUB_TOKEN GIT_ASKPASS=/var/data/hermes/bin/github-app-askpass.sh GIT_TERMINAL_PROMPT=0 git push --dry-run origin HEAD:refs/heads/patrick-auth-probe
```

## Vercel deploy block from bot commit email

If Vercel blocks a GitHub deployment “because email,” check the commit author/committer before guessing. Patrick worker commits may use:

```text
Patrick <patrick@workwithpathway.com>
```

That can still be blocked if `patrick@workwithpathway.com` is not a Vercel team member / recognized deploy author. Fix options:

1. Invite/create `patrick@workwithpathway.com` as a real Vercel team member/account.
2. Set Patrick’s git author/committer email to a Vercel-approved team member email.
3. Relax Vercel’s author/team-member protection if acceptable.

Do not confuse this with the GitHub App token. GitHub push auth can be correct while Vercel deploy authorization rejects the commit author email.

## Done tasks and boards

Kanban done tasks remain visible until archived. Use boards for separate projects/workstreams and archive done cards after the final PR/report is no longer actively audited.

Useful commands:

```bash
hermes kanban boards list
hermes kanban --board <slug> list
hermes kanban list --assignee patapop-reviewer
hermes kanban list --status done
hermes kanban archive <task_id> ...
hermes kanban list --archived
```
