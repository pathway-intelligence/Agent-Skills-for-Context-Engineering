# Coding orchestrator PR policy

Use this reference when a Slack-facing/front-door agent is only allowed to orchestrate coding work, not edit application code itself.

## Roles

- Orchestrator profile: decomposes, assigns Kanban cards, creates branches, performs clean git merges/cherry-picks, runs final checks, opens PRs, and reports status.
- Coding workers: concrete cloned profiles that edit code in isolated worktrees/branches.
- Reviewer worker: reviews the final integration PR or integration branch and reports blocking issues.

The orchestrator must not edit source files, resolve code conflicts by hand, or “quick fix” tests. If code must change, create a worker card.

## Worker pool

Kanban assignees are concrete profile names. A base/template profile can be used to clone workers, but cards must be assigned to concrete workers.

Recommended pattern:

```bash
hermes profile create meeseeks-1 --clone-from meeseeks-base
hermes profile create meeseeks-2 --clone-from meeseeks-base
hermes profile create meeseeks-3 --clone-from meeseeks-base
```

Do not assign implementation cards to `meeseeks-base`; treat it as the source/template.

Start with a fixed pool, e.g. 3 coding workers + 1 reviewer. If a task decomposes into more subtasks than available workers, queue overflow across the existing pool instead of creating unlimited new profiles dynamically.

## Branch lifecycle

For one coherent user request:

1. Orchestrator creates an integration branch from the intended base branch, usually `origin/main` or the requested feature base.
2. Workers create branches from that integration branch.
3. Workers commit and push their worker branches.
4. Workers complete or block their Kanban cards with branch name, changed files, tests/checks run, and caveats.
5. Orchestrator clean-merges/cherry-picks worker branches into the integration branch.
6. Orchestrator runs final checks.
7. Orchestrator opens one final PR from integration branch to the base branch.

Example:

- Integration branch: `patrick/issues-flow-update`
- Worker branch: `patrick/issues-flow-update/card-behavior`
- Worker branch: `patrick/issues-flow-update/pane-state`
- Worker branch: `patrick/issues-flow-update/tests`
- Final PR: `patrick/issues-flow-update` -> `main`

Workers should not open PRs by default. Worker branches are internal staging branches unless the user explicitly asks otherwise.

## Final PR grouping

Default: one coherent user ask becomes one final PR.

Split into multiple final PRs when there is an obvious separation of concerns or review/risk domain, for example:

- auth/security change plus unrelated UI polish
- database/schema migration plus unrelated copy change
- backend API contract change plus unrelated deploy/infra config
- different deployed apps or release surfaces, unless the user frames them as one coordinated release

Do not split just because different files/components changed. Do not create one PR per worker branch.

The orchestrator may decide grouping autonomously. Ask the user only when grouping is ambiguous, release-sensitive, or would create more than two final PRs from one ask.

## Conflict policy

The orchestrator may only perform clean merges/cherry-picks. On conflict:

1. Stop the integration attempt.
2. Create a conflict-resolution worker card.
3. Include integration branch, worker branches, conflicted files, command output, and intended behavior from both cards.
4. Require the worker to preserve both intended changes, run relevant checks, and push a resolution branch.
5. Orchestrator clean-merges the resolution branch after the worker completes.

Do not let the orchestrator edit files to resolve conflicts. That breaks the orchestrator-only boundary.
