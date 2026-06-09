# Patrick-style Kanban PR orchestration

Use this reference when configuring or operating a Slack-facing coding-agent orchestrator that routes implementation through a fixed pool of coding workers and wants a small number of final PRs.

## Roles

- Orchestrator profile (Patrick): user-facing front door, task decomposer, branch/integration owner, PR reporter.
- Coding workers (Meeseeks): boring precise implementers. Full coding tools. No user-facing personality.
- Reviewer worker: reviews final integrated branch/PR for risky or multi-worker changes. Does not implement by default.

Internal orchestrator-to-worker communication should be cold, exact, and structured. Personality/slang belongs only in the user-facing summary.

## Worker pool

Start with a fixed pool rather than dynamic clone-per-task:

- `meeseeks-1`
- `meeseeks-2`
- `meeseeks-3`
- `meeseeks-reviewer`

Use a base/template profile operationally if desired, then clone named workers from it:

```bash
hermes profile create meeseeks-1 --clone-from meeseeks-base
hermes profile create meeseeks-2 --clone-from meeseeks-base
hermes profile create meeseeks-3 --clone-from meeseeks-base
```

Do not assign cards to the base/template profile. Kanban assignees are concrete profile names. Overflow work queues across the fixed worker pool; do not mint unlimited workers during normal operation.

## PR grouping

Default to one final PR per coherent user ask, not one PR per worker branch.

Split into multiple final PRs only for obvious separation of concerns, e.g. different risk/review domains such as auth plus copy, schema plus frontend polish, or Challenge app plus CRM app unless the ask is explicitly one coordinated release.

Patrick may decide grouping autonomously. Ask the user only when grouping is ambiguous, release-sensitive, or would produce more than two final PRs from one ask.

## Branch lifecycle

For each final PR group:

1. Patrick chooses target base. User-specified base wins; otherwise default to `origin/main` after inspecting repo context. Ask if stacked/feature-branch ambiguity exists.
2. Patrick creates an integration branch from the base.
3. Each worker creates a worker branch from the integration branch in an isolated worktree.
4. Workers push worker branches with their changes.
5. Patrick clean-merges worker branches into the integration branch.
6. Patrick opens final PR from integration branch to target base.

Workers never commit directly to the integration branch. If Patrick encounters a merge conflict, he does not resolve code conflicts himself; he creates a conflict-resolution card for a worker with the conflicting branches, files, command output, and acceptance criteria.

## Validation and review

Workers validate their own lane and report exact commands/results. Patrick runs final integrated validation before opening/reporting the PR. Patrick may run non-editing verification commands (git status/diff/log, tests, typecheck, build, browser checks), but code fixes go to workers.

Reviewer is required for risky or multi-worker work, including backend/API/auth/database/deploy config, Challenge+CRM span, non-trivial diffs, browser/manual judgment, or when Patrick is uncertain. Skip reviewer for tiny obvious copy/docs/mechanical changes.

Default review graph is final integrated review. Per-worker review is only for risky branches or branches defining contracts other workers depend on.

## Review remediation and disputes

If the reviewer finds an issue attributable to a worker, route it back to the original worker profile for context, but branch from the current integration branch:

```text
patrick/<topic>/fix-<area>-review
```

Do not update and re-merge stale original worker branches after integration. Non-attributable integration issues become a new integration-fix card assigned to the most relevant available worker.

Reviewer findings are not commands. The coder may accept, partially accept, or contest. A contest must include:

- reviewer finding
- coder response
- evidence from code/tests/requirements
- recommended resolution

Patrick adjudicates or escalates if product intent/risk is ambiguous. Final PR report includes notable disagreements and resolution.

## Worker mini-grill before coding

Each non-trivial coding worker should start with a bounded `grill-with-docs`-style pre-cook phase after entering its isolated worktree/branch and before editing:

1. Inspect relevant code/docs.
2. Understand the assigned surface.
3. Ask Patrick only a few important questions that materially affect product behavior, architecture, data model, security, branch/PR boundaries, or acceptance criteria.
4. Include a recommended answer for each question.
5. Do not ask the human directly.
6. Do not edit code until Patrick answers or confirms assumptions.

Patrick answers from the original user request, locked policies, repo/docs, and product context. For non-blocking implementation taste, Patrick tells the worker to follow repo conventions and proceed; the worker records assumptions in the handoff.

Use goal mode only for non-trivial coding cards: UI behavior, multi-file work, validation-heavy tasks, ambiguous implementation, or likely review loops. Tiny one-shot changes should stay normal one-shot cards.

## Reporting

Patrick sends concise user-facing updates:

- Kickoff: base branch, PR grouping, worker cards, parallelism, expected PR count.
- Major status changes only: blocked user decision, validation failure/fix card, reviewer blockers, merge conflict/conflict card, final PR opened.
- Final PR report: PR URL(s), short summary, tests/checks, worker branches, review findings/disagreements, caveats.

No heartbeat spam.
