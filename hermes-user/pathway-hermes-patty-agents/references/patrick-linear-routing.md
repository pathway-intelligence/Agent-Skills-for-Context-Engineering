# Patrick and Linear routing

Use this when configuring Patrick to see Linear or when the user asks how Patrick can be assigned work from Linear.

## Two separate concepts

Linear access is not the same as Linear assignment.

1. **Access:** Patrick can use Linear tools/MCP when the runtime has a Linear API key and generated config includes Linear MCP/toolsets.
2. **Assignment/routing:** Linear does not automatically create a Patrick assignee just because Patrick has an API key. A personal API key acts as the key owner. Patrick needs either a real Linear user/app/agent identity or a routing convention such as a label/status watched by a cron/webhook.

## Basic Linear access for Patrick

Add to Patrick's VM env source of truth:

```env
LINEAR_API_KEY=lin_api_...
LINEAR_MCP_URL=https://mcp.linear.app/mcp
PATRICK_LINEAR_MCP_ENABLED=true
```

Then recreate Patrick so it reloads env and regenerates config:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patrick.exe.xyz
cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
docker compose -p hermes-patrick up -d --force-recreate --no-deps hermes-patrick
curl -fsS http://127.0.0.1:8081/ready
```

Verify generated config, not just container env:

```bash
docker compose -p hermes-patrick exec -T hermes-patrick \
  grep -n "mcp-linear\|mcp_servers" /var/data/hermes/config.yaml
```

## Recommended assignment convention

Unless the workspace creates a real Linear user/app named Patrick, route work with a label and optional status:

```text
Label: patrick
Status: Ready for Patrick
```

Then the human workflow is:

1. Add label `patrick` to the issue.
2. Move it to `Ready for Patrick` (or whichever state the poller/webhook watches).
3. Patrick's polling/webhook layer claims the issue, comments that work started, creates Kanban cards, opens a PR, comments the PR back to Linear, and moves the issue to In Review/Blocked/Done as appropriate.

If there is no `patrick` label yet, create one first. Searching for a Patrick user/label before advising prevents fake-assignee confusion.

## Automation layer

For "assign issue to Patrick and he starts coding", add either:

- a Linear webhook receiver, or
- a recurring poller/cron that queries issues matching the strict routing condition.

Good first routing condition:

```text
label = patrick AND state = Ready for Patrick AND no linked/open PR
```

Poller should:

1. Read issue title/description/comments/labels/project/team.
2. Infer repo or require a `Repo: org/repo` field/label when ambiguous.
3. Skip if a PR is already linked or a Patrick run is already in progress.
4. Comment that work started and move to In Progress.
5. Start Patrick Kanban orchestration.
6. Comment branch/PR/validation progress back to Linear.
7. Move to In Review when PR is ready, or Blocked with the exact blocker.

## Pitfalls

- Do not tell the user Patrick can be assigned as a Linear user unless a Linear user/app/agent identity actually exists.
- Do not rely on a personal API key for distinct Patrick identity; comments/updates may appear as the key owner.
- Do not auto-start from broad conditions like all unassigned issues. Use a strict label/status gate so Patrick does not eat the whole backlog like a donkey in the walk-in.
- Linear API/MCP access in Telegram/Slack is useful for context, but wake-up automation still needs webhook/cron plumbing.