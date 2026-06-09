# Orchestrator-only coding fleet pattern

Use this reference when a Slack/user-facing agent should coordinate coding work through Kanban without becoming the primary implementer.

## Core shape

- Front-door agent is orchestrator-first: decomposes, assigns, monitors, integrates, validates, opens PRs, reports.
- Coding workers are concrete profile clones from a base/template profile, e.g. `coder-base` -> `coder-1`, `coder-2`, `coder-3`.
- Kanban assigns to concrete profile names, not ephemeral instances of a template. A single profile receiving many cards queues/serializes; true parallel coding requires multiple named profiles.
- Prefer a fixed small worker pool for v1. Do not dynamically mint one clone per subtask unless the user explicitly wants a worker factory and accepts the ops cost.

## Recommended v1 pool

- 3 coding workers max.
- 1 reviewer profile.
- Overflow cards are queued across the fixed pool rather than creating more profiles.

Rationale: more workers increase merge conflicts, CI noise, token/API burn, duplicated discovery, and integration bottlenecks. Scale pool size only after observing throughput and conflict rate.

## PR grouping

- Default to one final PR per coherent user ask.
- Split into multiple final PRs only for obvious separation of concerns: different review/risk domains, auth/security vs UI polish, schema/database vs copy, deploy/config vs app behavior, or separate apps unless the user wants one coordinated release.
- Worker branches are internal by default; do not open one PR per worker.

## Branch/worktree lifecycle

1. Orchestrator chooses target base. User-specified base wins; otherwise inspect context and usually use `origin/main`.
2. Orchestrator creates an integration branch from the target base.
3. Each coding card gets a worker branch from the integration branch and its own worktree.
4. Worker implements only inside its assigned worktree/branch and pushes the worker branch.
5. Orchestrator clean-merges worker/fix branches into the integration branch.
6. Final PR is integration branch -> target base.

Branch naming:
- Integration: `orchestrator/<human-readable-slug>`
- Worker/fix: `<integration-branch>/<task-id>-<short-slug>`

Worktree rule: one worktree per code-changing card/branch; never have multiple workers switch branches inside one shared checkout.

## Orchestrator code boundary

Prompt-enforced is often enough for v1. The orchestrator is allowed to keep tools, but should route substantive implementation to workers.

Allowed for orchestrator:
- Create branches/worktrees/tasks.
- Push worker/integration branches.
- Run non-editing validation: git status/diff/log, tests, typecheck, build, browser checks.
- Open/update final PRs and comments.
- Perform clean merges/cherry-picks.
- Make tiny mechanical edits only when spawning a worker would be disproportionate, and disclose them in the final report.

Not allowed by default:
- Feature implementation.
- UX behavior changes.
- Business logic/API/auth/database/deploy changes.
- Conflict resolution requiring code judgment.
- Reviewer remediation.
- Merging PRs to main.

If integration conflicts require file edits, create a conflict-resolution worker card instead of editing.

## Review/remediation loop

- Default to final integrated review, not per-worker review.
- Per-worker review only for risky branches: backend/API/auth/database/deploy/schema/shared contracts or high integration risk.
- Reviewer comments findings; reviewer does not code.
- Original responsible worker should handle attributable fixes to preserve context.
- For post-integration fixes, create a new fix branch from the current integration branch rather than updating stale original worker branches.
- Non-attributable integration issues become a new integration-fix card assigned to the most relevant available worker.
- Workers may contest reviewer findings with structured evidence. Orchestrator adjudicates or escalates, then includes notable disagreements/resolution in the PR report.

## Worker mini-grill

For coding cards, require a bounded pre-cook grill:
- Worker starts in its isolated worktree/branch.
- Worker inspects relevant code/docs before editing.
- Worker asks the orchestrator only a few important questions that materially affect product behavior, architecture, acceptance criteria, risk, or PR grouping.
- Orchestrator answers from the user request, locked policy, repo docs/code, or escalates to the user only for truly blocking ambiguity.
- For local implementation taste, tell the worker to follow repo conventions and proceed.

## Validation and done

Worker card done:
- scope implemented,
- relevant validation passed,
- branch pushed,
- handoff written with branch, changed files, commands/results, assumptions, and unresolved questions/disputes,
- if review loop applies, accepted by reviewer or adjudicated by orchestrator.

Orchestrator final done:
- integration branch pushed,
- final PR(s) opened,
- integrated validation passed or explicitly documented,
- required reviewer completed,
- disputes/risks included in report,
- user-facing final report posted.

Never merge to main unless the user’s policy explicitly permits it; for cautious coding agents, human merge is the endpoint.

## Slack/reporting

- Kickoff summary: chosen base, PR grouping, task split, worker assignments, parallel lanes, validation/review expectations.
- Slack pings only for blockers, failed workers after retry limit, product/release ambiguity, reviewer/coder disputes needing a call, and final complete PR report.
- Do not ping PR URL until complete/validated/reviewed as required.
- Final report: PR URL, short summary, validation commands/results, reviewer status, notable disputes/resolutions, concise task IDs + branch names + responsibilities.
