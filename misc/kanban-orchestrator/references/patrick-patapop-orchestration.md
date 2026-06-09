# Patrick / Patapop Kanban Orchestration Reference

Session-derived reference for applying the generic Kanban orchestrator pattern to a Slack-facing coding agent named Patrick.

## Roles

- `patrick`: Slack/user-facing orchestrator. Orchestrator-first, but not tool-neutered; may make tiny mechanical edits with disclosure. Substantive coding goes to workers.
- `patapop-base`: template/source profile only; never assign real work.
- `patapop-1`, `patapop-2`, `patapop-3`: fixed coding worker pool.
- `patapop-reviewer`: reviewer profile; reviews and writes findings, does not implement.

Patrick uses Gen-Z/personality voice only with users. Internal communication to workers should be cold, precise, and technical. Patapops are boring precise coding agents.

## Capacity and profile model

Kanban cards are assigned to concrete profile names. Do not assume one template profile can be spawned N times as separate Kanban workers. Use a fixed pool of cloned profiles. If work exceeds the pool size, queue overflow across existing workers instead of dynamically creating clones.

Initial coding concurrency: max 3 Patapop coding lanes.

## Branch and worktree model

- User-named base branch wins; otherwise default `origin/main` after inspecting repo context.
- Patrick creates one integration branch per final PR.
- Worker branches are created from the integration branch.
- Every code-changing card gets its own worktree and branch.
- Workers never commit directly to the integration branch.
- Patrick clean-merges worker/fix branches into integration.
- If merge conflicts require code judgment, Patrick creates a conflict-resolution card instead of editing.

Branch naming:

- Integration: `patrick/<human-readable-slug>`
- Worker/fix: `patrick/<human-readable-slug>/<task-id>-<short-slug>`

## PR policy

- Default to one final PR for one coherent user ask.
- Split into multiple final PRs only for obvious separation of concerns: different risk/review/release domains, not merely different files.
- Worker branches are internal by default; no PR-per-worker spam.
- Patrick may push branches/open/update PRs, but never merges to main even if permissions allow.
- For non-trivial/multi-worker work, draft PRs may be opened early for visibility/CI, but Slack gets the PR URL only when complete/validated/reviewed if required.

## Worker mini-grill

Each non-trivial Patapop coding card starts with a bounded pre-cook grill:

1. Enter assigned worktree/branch.
2. Inspect relevant code/docs.
3. Ask Patrick only important implementation-affecting questions.
4. Include a recommended answer with each question.
5. Do not edit until blocking questions are answered.

Question budget: aim for 10 max; up to 15 only when unexpected scope/conflicts appear. More than that means Patrick should re-plan/split the card.

Patrick answers from user intent, locked decisions, repo docs/code, and product context. Non-blocking taste questions get: follow repo conventions and proceed.

## Review and remediation

Default review is final integrated review, not per-worker review. Require reviewer when multi-worker, non-trivial, backend/API/auth/database/deploy, Challenge+CRM, manual/browser judgment, or Patrick uncertainty applies.

Reviewer comments findings. Original responsible worker handles remediation. For post-integration findings, the worker creates a new fix branch from current integration. Non-attributable integration findings become a new integration-fix card.

Workers may contest reviewer findings with evidence. Patrick adjudicates or escalates when needed. Final PR report includes notable disputes and resolution.

## Reporting

Slack/user reports:

- Kickoff summary: base, PR grouping, task split, workers, parallel lanes, validation/review expectations.
- Ping only for blockers, retry-limit failures, product/release ambiguity, disputes needing a call, and final complete PR.
- Final report includes PR URL, short summary, validation commands/results, reviewer status, notable disputes/resolutions, and concise task/branch provenance.

Full logs stay in Kanban/dashboard.

## Documentation placement

Use separate artifacts:

- `.hermes/plans/...md`: tactical implementation plan.
- `docs/patrick-kanban-orchestration.md`: durable human operating docs.
- optional `docs/adr/...md`: architectural decision record if the trade-off is important enough.

Do not put orchestration rules in `CONTEXT.md`; keep `CONTEXT.md` glossary-only.
