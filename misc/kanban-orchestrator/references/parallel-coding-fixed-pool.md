# Parallel coding with a fixed worker pool

Use this reference when a Slack/front-door orchestrator routes coding work through Hermes Kanban.

## Concrete profiles, not one template instance

Kanban assignees are concrete Hermes profile names. A template/base profile is useful as a clone source, but the dispatcher does not treat one profile as N isolated runtime instances.

Recommended shape:

- `worker-base` — clone source/template; never assign tasks to it
- `worker-1` — coding worker
- `worker-2` — coding worker
- `worker-3` — coding worker
- `worker-reviewer` — review worker

If there are more coding subtasks than workers, queue overflow across the fixed pool instead of dynamically minting profiles per task. Same-profile overflow serializes safely.

## Why not dynamic clone-per-task for v1

Dynamic clones are possible operationally, but they increase:

- merge conflicts
- CI/build/test noise
- model/token spend
- GitHub/API rate-limit pressure
- profile/env drift debugging
- integration bottlenecks

Start with a small fixed pool. Increase pool size manually only after observing clean integration throughput.

## Repo selection before fan-out

For multi-repo deployments, do not assume the current checkout is the target repo. Before creating branches/cards:

1. Inspect the request, file paths, product area, links, and git remotes under the workspace root.
2. If exactly one repo matches, select it and state it in the kickoff.
3. If a GitHub/PR/Linear link identifies the repo, use that repo.
4. If the repo is not cloned and the org/remote is known, clone it before branching.
5. If multiple repos plausibly match, ask/block with one concise repo-selection question.

Every worker card should include the selected repo path, base branch, integration branch, worker branch, and workspace/worktree.

## One final PR per concern

For a coherent user ask with multiple implementation lanes:

- create one integration branch from the selected base
- create internal worker branches from the integration branch
- workers push task branches
- orchestrator clean-merges them into the integration branch
- open one final PR per concern

Avoid PR-per-worker spam unless the user asks or separation-of-concerns makes separate PRs safer.
