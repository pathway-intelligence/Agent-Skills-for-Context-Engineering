---
name: patricia-staging-operations
description: Operate and troubleshoot Patricia staging on exe.dev, including runtime skill drift, all-customer Slack rally behavior, temporary model switches, and VM-local verification.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [patricia, staging, exe-dev, hermes, slack, linear, oauth]
---

# Patricia Staging Operations

Use this when operating, debugging, deploying, or temporarily reconfiguring Patricia staging on `patricia-staging.exe.xyz`.

## Core rules

1. Verify staging state from inside the VM/container, not from the repo alone.
2. Treat `/srv/patricia/deploy-checkouts/patricia` as the deployed checkout and `/srv/patricia/data/hermes` as the live Hermes home.
3. Never print secrets from env/auth files. Check presence, hashes, or selected non-secret config only.
4. After any restart or deploy, verify VM-local health:
   - `curl -fsS http://127.0.0.1:8080/health`
   - `curl -fsS http://127.0.0.1:8080/ready`
   - `docker compose -p hermes-patricia ps hermes-patricia`
5. If a change is meant to be temporary, prefer env/runtime changes and say exactly how to roll back.

## Runtime skill drift

Patricia has repo-bundled skills under `/app/hermes-patricia/skills`, but Hermes loads installed skills from `HERMES_HOME/skills`, typically `/var/data/hermes/skills/...`. If Patricia behavior contradicts the repo skill, inspect both:

- repo/app copy: `/app/hermes-patricia/skills/customer-task-management.md`
- live Hermes copy: `/var/data/hermes/skills/productivity/customer-task-management/SKILL.md`

If the runtime copy is stale, fix startup/deploy so bundled Patricia skills are installed into `HERMES_HOME/skills/productivity/<skill-name>/SKILL.md`, preserving or adding YAML frontmatter. Then redeploy and verify the live runtime skill, not just the source file.

## Customer task/rally output

For customer task-management, Patricia staging should operate every customer in the registry, one isolated thread per customer. Do not let it collapse back to an E+Rose-only pilot scope.

Slack parent messages should be posted to `#agents` (Slack channel ID `C0B8UED3A6M`) as new top-level channel messages, not `#pathway-internal` and not replies in the triggering thread. The Patricia Slack bot is a member of `#agents`; verify membership again if Slack returns `not_in_channel`.

Slack parent messages should be structured, readable mrkdwn morning briefs — not raw ticket dumps:

```text
*{Customer} — Morning Brief · {Date}*
━━━━━━━━━━━━━━━━━━━━

🎯 *Focus*
{2–3 sentence grounded writeup}

📌 *Open customer tickets*
*🔴 Urgent*
• {ISSUE-ID} — {one-line task} — *{Owner}* — due {date} — {status/category}

🧭 *Owner asks*
• <@MEMBER_ID>: status / blockers / ETA for {ISSUE-ID}
```

If a customer has no open tickets, post a short customer thread stating that after refresh, rather than silently skipping, unless the specific ingestion job says no in-window meeting means no-op.

## Temporary OpenAI Codex OAuth model switches

Switching Patricia staging to OpenAI Codex via OAuth is sensitive because it requires copying an OAuth credential into the VM/runtime Hermes home and restarting the container. Do not do this without explicit user approval for copying the credential and restarting staging.

Safe sequence:

1. Inspect current non-secret config:
   - live model block in `/var/data/hermes/config.yaml`
   - `hermes auth list` inside the container
2. Confirm whether `openai-codex` is already in the staging credential pool.
3. Preferred if OAuth is absent: have the operator SSH to the VM, enter the container, and run device OAuth manually:
   - `ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@patricia-staging.exe.xyz`
   - `docker exec -it hermes-patricia-hermes-patricia-1 sh`
   - `/opt/hermes/.venv/bin/hermes auth add openai-codex --type oauth --no-browser`
   - open the printed URL locally, approve, then verify with `/opt/hermes/.venv/bin/hermes auth list`
4. If direct credential transfer is explicitly approved and tool safety allows it, transfer only the `openai-codex` subset from local `~/.hermes/auth.json` into `/srv/patricia/data/hermes/auth.json`; preserve existing auth and back it up first. If the tool layer blocks root-path/auth mutation, stop retrying and hand the user the manual SSH/device-code flow.
5. Set temporary env in `/srv/patricia/env/patricia.env`:
   - `HERMES_PROVIDER=openai-codex`
   - `HERMES_MODEL=openai/gpt-5.5` or the explicitly requested Codex model
6. Restart only staging Patricia:
   - `cd /srv/patricia/deploy-checkouts/patricia/hermes-patricia/deploy/exe-dev`
   - `docker compose -p hermes-patricia up -d --force-recreate hermes-patricia`
7. Verify:
   - `/health` and `/ready`
   - runtime `model:` block shows `provider: openai-codex`
   - `hermes auth list` shows usable `openai-codex`

Rollback: restore the backed-up env/auth files or set `HERMES_PROVIDER`/`HERMES_MODEL` back to the prior provider/model, then force-recreate the container and re-run health checks.

## References

- `references/patricia-staging-codex-and-rally-routing.md` — OpenAI Codex OAuth temporary switch, Doppler env reset gotcha, runtime customer-task skill verification, and Slack rally parent/top-level formatting rules from staging operations.

- `references/patricia-staging-runtime-skills.md` — concrete runtime skill drift and morning-brief verification pattern.
