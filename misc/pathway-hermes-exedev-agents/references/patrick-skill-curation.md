# Patrick skill curation notes

Use when deciding which external/general skills to bundle into Patrick or Patapop profiles.

## First principle

Patrick is not Patricia and not a generic business assistant. On the `new-hire/patrick` branch, Patrick is a Slack/user-facing engineering orchestrator. Substantive coding runs through fixed Patapop worker profiles, with Patrick selecting repos, writing kickoff/grill docs, creating Kanban cards, integrating branches, validating, and opening PRs.

Before recommending or adding skills for Patrick:

1. Check the active branch and repo shape, especially `hermes-patrick/README.md`, `src/hermes_patrick/start.py`, `docs/patrick-kanban-orchestration.md`, and `docs/adr/0001-patrick-kanban-patapop-orchestration.md`.
2. Inspect existing bundled skills under `hermes-patrick/skills/`.
3. Map candidate skills to the role boundary:
   - Patrick root: orchestration, triage, kickoff/grill, issue/card decomposition, handoff/final reports, zoom-out context.
   - Patapop coders: diagnosis, implementation discipline, TDD when behavior changes justify it, validation, handoff.
   - Patapop reviewer: standards/spec review, validation review, findings with severity/evidence/recommendation.
4. Prefer adapting procedures into the existing Patrick skills over installing a long flat list of external skills.

## Existing Patrick skill surface observed

The branch already contains:

- `patrick-kanban-orchestrator`
- `patapop-coding-worker`
- `patapop-reviewer`
- `pathway-engineering-context`

These are the natural edit points. External skills should usually be folded into them, not bolted on as many standalone triggers.

## Recommended mapping for Matt Pocock-style skills

Good fits for Patrick root:

- `triage` -> Slack intake classification: bug, feature, investigation, refactor, product decision, multi-worker split.
- `grill-me` / `grill-with-docs` -> Patrick kickoff doc: assumptions, PR grouping, repo/base branch, task split, validation plan, blocking questions.
- `to-issues` -> convert large Slack asks into Kanban cards or Linear/GitHub issues.
- `handoff` -> final PR/user report shape and continuation summaries.
- `zoom-out` -> concise system/product context before splitting ambiguous work.

Good fits for Patapop coders:

- `diagnose` -> reproduce, isolate, inspect/instrument, fix, regression-test.
- `tdd` -> conditional on meaningful behavior change; do not force test-first for tiny copy or mechanical edits.

Good fits for Patapop reviewer:

- `review` -> split review into standards/spec/validation axes and report findings with severity, evidence, recommendation.

Usually skip for Patrick:

- `caveman` — Patrick already has concise voice rules; caveman mode would be too weird for Slack by default.
- writing/article skills unless Patrick is explicitly doing content work.
- Obsidian unless the deployed team context actually lives in Obsidian.
- course/test-data-specific skills such as `scaffold-exercises` or `migrate-to-shoehorn`.
- deprecated skills.

## Pitfall

Do not answer from the agent name alone. `Patrick` sounds like a sibling of `Patricia`, but the branch shows a different operating model: orchestrator plus Patapops. Check the branch before giving architecture or skill recommendations. Otherwise you serve the wrong bloody dish.