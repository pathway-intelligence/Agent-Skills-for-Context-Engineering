---
name: patricia-workflow-authoring
description: Use when a user asks Patricia to create, change, deploy, schedule, or inspect a Centaur workflow.
---

# Patricia Workflow Authoring

Use this skill when the user asks to create or update a Centaur workflow from
Slack.

## Source Of Truth

Workflow source lives in:

```text
pathway-intelligence/patricia/centaur-overlay/workflows
```

The mounted overlay at `/home/agent/overlay/org` is read-only deployment state.
Do not edit it as the final deliverable. Local files in a sandbox do not make a
workflow live.

## Required Flow

1. Create a branch in `pathway-intelligence/patricia`.
2. Add or update a workflow file under `centaur-overlay/workflows/`.
3. Add or update focused tests under `centaur-overlay/tests/`.
4. Run the overlay tests from `centaur-overlay/`.
5. Commit and open a PR.
6. Tell the user the workflow becomes live after the PR is merged and the
   overlay image is deployed.

If GitHub authentication is missing or invalid, stop after preparing the patch
and report exactly that GitHub write access is required. Do not claim the
workflow is deployed.

## Repository Checkout

Prefer this when the repo is mounted:

```bash
git-branch pathway-intelligence/patricia workflow-name
```

If `/home/agent/github/pathway-intelligence/patricia` is not mounted, clone a
writable copy instead:

```bash
mkdir -p /home/agent/branches/pathway-intelligence
git clone https://github.com/pathway-intelligence/patricia.git \
  /home/agent/branches/pathway-intelligence/patricia
cd /home/agent/branches/pathway-intelligence/patricia
git checkout -b centaur/workflow-name
```

After committing, push the branch and open the PR:

```bash
git push -u origin HEAD
gh pr create --fill
```

## Workflow Shape

Every workflow module must export:

```python
WORKFLOW_NAME = "short_stable_name"

async def handler(inp, ctx):
    ...
```

Use one of these schedules when the user asks for recurring work:

```python
INTERVAL = 3600
```

or:

```python
CRON = "0 * * * *"
```

For Granola workflows, prefer the existing `granola` tool methods:

```text
list_notes
list_all_notes
search_notes
get_note
get_transcript
```

For Slack delivery, use `ctx.post_to_slack(channel, text)` only when the target
channel is clear. If the user asked from a Slack thread but did not specify a
channel, ask for the destination channel before making an always-on scheduled
workflow.

## Status Language

Use precise status:

- "Drafted" means code exists only in a branch or patch.
- "Opened PR" means GitHub has the change.
- "Live" means the overlay image was deployed and the API discovered the
  workflow.
