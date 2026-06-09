# Front-door orchestrator + fixed worker pool pattern

Use when a user-facing agent should coordinate coding work but not be the primary implementer.

## Shape

- Front-door/orchestrator profile talks to the user and owns task graphing, branch integration, validation, PR creation, and reporting.
- Concrete worker profiles do implementation. A base/template profile is only a clone source, not an assignee.
- Example pool: `worker-base`, `worker-1`, `worker-2`, `worker-3`, `worker-reviewer`.
- Cap active coding lanes to the number of concrete coding workers; queue overflow across the fixed pool.

## Branching

- One integration branch per coherent final PR.
- Worker/fix branches branch from the integration branch.
- Each code-changing card gets its own worktree.
- Worker branches are internal by default; the orchestrator clean-merges them into the integration branch.
- Open one final PR per coherent concern. Split final PRs only for obvious separation of concerns or release/review risk.

## Orchestrator boundary

- Orchestrator may do clean git merges/cherry-picks, final validation, PR title/body/comments, and concise user reporting.
- If a merge conflict requires file edits or code judgment, create a worker conflict-resolution card.
- Prompt-only enforcement can be acceptable for v1 if the orchestrator may make tiny mechanical edits; require disclosure of any direct code edits in the final report.
- Never merge to main unless the workflow explicitly allows it; many teams should keep merge human-owned.

## Worker mini-grill

Before editing, workers inspect their assigned worktree and relevant docs/code, then ask the orchestrator only implementation-shaping questions.

- Ideal max: 10 questions.
- Emergency max: 15 when unexpected complexity/scope expansion appears.
- Non-blocking local taste decisions should follow repo conventions and be recorded as assumptions.
- Headless workers ask the orchestrator via Kanban comment/block flow, not the human.

## Review loop

- Default to final integrated review, not per-worker review.
- Use per-worker review only for risky branches: API/auth/database/deploy, schema/migration, shared contracts, high integration risk.
- Reviewer comments findings and does not implement.
- Original worker owns attributable remediation. Post-integration fixes should branch from the current integration branch rather than re-opening stale worker branches.
- Coders may contest review findings with evidence; unresolved disputes are included in the final PR report.
