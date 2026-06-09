# Patrick-style orchestrator + Meeseeks worker pool

Use this reference when designing or operating a Slack-facing Hermes/Kanban coding agent where the front-door agent is an orchestrator only.

## Core roles

- Patrick/front-door profile: orchestrator only. It decomposes, routes, monitors, runs clean git/GitHub orchestration, final verification, and reporting. It does not edit application code.
- Meeseeks worker profiles: coding workers. They own implementation, remediation, conflict resolution, and branch-local validation.
- Reviewer profile: reviews final integrated work by default; does not implement fixes.

## Worker profile model

Hermes Kanban assigns cards to concrete profile names. A single profile used for several cards queues/serializes work for that profile; it is not an N-instance runtime template.

Recommended pattern:

1. Create a base/template-like profile, e.g. `meeseeks-base`.
2. Clone concrete profiles from it, e.g. `meeseeks-1`, `meeseeks-2`, `meeseeks-3`.
3. Do not assign cards to the base profile.
4. Use a fixed worker pool first; do not dynamically mint one clone per subtask in v1.

Initial pool:

- `meeseeks-1`, `meeseeks-2`, `meeseeks-3` for coding.
- `meeseeks-reviewer` for review.

If a request has more subtasks than coding workers, distribute overflow across the fixed pool and let Kanban serialize per profile. Do not split into more active coding lanes than the pool size.

## PR grouping policy

Default to one final PR for one coherent user ask. Split into multiple final PRs only when there is obvious separation of concerns, such as auth/security vs UI polish, schema/database vs copy cleanup, deploy/infra vs unrelated frontend work, or Challenge app vs CRM app unless explicitly coordinated.

Worker branches are internal by default. Avoid one-PR-per-worker noise.

Patrick may decide PR grouping autonomously. Ask only when grouping is ambiguous, release-sensitive, or would create more than two final PRs from one ask.

## Branch lifecycle

For each final PR group:

1. Patrick chooses base branch. User-specified base wins; otherwise default to `origin/main` after inspecting repo/remotes/context. If active stacked-work ambiguity exists, ask/block.
2. Patrick creates an integration branch from the base, e.g. `patrick/issues-flow-update`.
3. Each worker creates a branch from the integration branch, e.g. `patrick/issues-flow-update/card-behavior`.
4. Each worker uses an isolated worktree and pushes its worker branch.
5. Patrick performs only clean merges/cherry-picks into the integration branch.
6. Patrick opens one final PR from integration branch to base.

Workers never commit directly to the integration branch.

## Conflict policy

Patrick may perform clean git merges. Patrick must not edit files to resolve conflicts or patch tests.

If a merge/cherry-pick conflicts, Patrick creates a conflict-resolution card for a Meeseeks worker. The card should include integration branch, worker branches, conflicted files, command output, intended behavior from both cards, and acceptance criteria: resolve cleanly, preserve both changes, validate, push a resolution branch.

## Validation policy

Workers validate their own lanes and report exact commands/results in handoff. Patrick then runs final integrated validation on the integration branch before opening/reporting the PR. Patrick may run non-editing verification commands (status/diff/log/tests/typecheck/build/browser checks). If validation failure requires code changes, Patrick creates a worker fix card.

## Review policy

Default to final integrated review. Use per-worker review only for risky branches: backend/API/auth/database/deploy, shared contracts, migrations, or high integration risk.

Reviewer is required when work is multi-worker or risky/non-trivial. It may be skipped for tiny obvious copy/docs/mechanical changes.

Reviewer findings are not automatically commands. The original Meeseeks may accept, partially accept, or contest them with evidence. Disputes should be recorded as structured comments: finding, coder response, evidence, recommended resolution. Patrick adjudicates or escalates when needed and includes notable disagreements in the final PR report.

## Remediation loop

When final integrated review finds an attributable issue, route it back to the original Meeseeks profile for context continuity.

For post-integration findings, the worker should create a new fix branch from the current integration branch, not mutate the stale original worker branch and not edit integration directly. Patrick clean-merges the fix branch back into integration.

For non-attributable integration findings, create a new integration-fix card assigned to the most relevant available Meeseeks worker. Branch from current integration branch, fix/validate/push, then Patrick merges and reviewer rechecks if needed.

Use goal mode only for non-trivial coding cards: UI behavior, multi-file changes, tests/build/browser validation, ambiguous implementation, or expected review loop. Tiny one-shot copy/docs/mechanical changes should not use goal mode.

## Reporting policy

Concise status only:

- Kickoff: base branch, PR grouping, worker cards, parallel lanes, expected PR count.
- Major changes: blocked decisions, validation failed/fix card created, reviewer blockers, conflicts, final PR opened.
- Final PR report: PR URL(s), summary, validation commands/results, workers/branches involved, review findings/disagreements, risks or unfinished work.

Do not spam every heartbeat, commit, or ready/running transition.
