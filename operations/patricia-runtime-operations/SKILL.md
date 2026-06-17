---
name: patricia-runtime-operations
description: "Use when configuring, deploying, debugging, or verifying Patricia runtime behavior: bundled skills/prompts, customer-task Slack rhythms, staging/prod exe.dev containers, and Hermes runtime skill drift."
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [patricia, hermes, runtime, skills, slack, exe-dev, deployment]
---

# Patricia Runtime Operations

Use this when Patricia's live behavior does not match the repo, especially on staging/prod exe.dev deployments, Slack customer-task rhythms, or Hermes skills/prompts.

## Core workflow

1. Identify which Patricia runtime is being inspected.
   - Confirm host/VM and container, e.g. `patricia-staging.exe.xyz` and `hermes-patricia-hermes-patricia-1`.
   - Confirm deployed checkout/commit and container health before blaming the model.
   - Never print secrets from env files or Doppler output.

2. Check the repo source AND the installed Hermes runtime copy.
   - Repo/bundled source commonly lives under `/app/hermes-patricia/skills/` in the container and under `hermes-patricia/skills/` in the deploy checkout.
   - Hermes runtime-loaded skills live under `/var/data/hermes/skills/<category>/<skill>/SKILL.md`.
   - If Patricia is following stale instructions, grep both locations. A stale runtime skill can override a corrected bundled repo skill.

3. For bundled Patricia skills, make startup install/sync them into `HERMES_HOME/skills`.
   - Patricia startup should copy each bundled `hermes-patricia/skills/*.md` into a Hermes skill directory such as `$HERMES_HOME/skills/productivity/<skill-name>/SKILL.md`.
   - Add YAML frontmatter if the bundled `.md` lacks it, so Hermes skill discovery loads the intended skill name.
   - Verify by reading the runtime-installed `SKILL.md` inside the live container, not just the repo file.

4. Deploy using the existing Patricia exe.dev deploy path.
   - Prefer the repo's `hermes-patricia/deploy/exe-dev/deploy-patricia.sh` or the staging tar-stream workflow shape.
   - For staging tar-stream/manual deploys, use a pre-synced checkout and pass `PATRICIA_REQUIRE_TELEGRAM=0 PATRICIA_SKIP_GIT=1 PATRICIA_DEPLOY_COMMIT=<sha>` when that mirrors the workflow.
   - Verify VM-local `/health` and `/ready` after restart.

## Customer task / Slack brief expectations

When debugging Patricia customer-task management, remember the desired behavior is all registered customers, not an old pilot:

- Run independently for every customer in the registry, e.g. E+Rose, Ggiata, Springbone, Stormburger, Every Little Thing, and Loreto.
- One customer = one independent Slack thread. Never combine customers into one mega-summary.
- The morning/rally post should be Slack `mrkdwn` rich text, not a raw ticket dump.
- Use a clear executive-brief structure:
  - `*{Customer} — Morning Brief · {Date}*`
  - divider line such as `━━━━━━━━━━━━━━━━━━━━`
  - `🎯 *Focus*` with a grounded 2–3 sentence writeup from recent calls + open Linear tickets
  - `📌 *Open customer tickets*` grouped by native Linear priority
  - one bullet per ticket with issue ID, one-line task, bold owner, due date, category/status
  - `🧭 *Owner asks*` with real Slack `<@MEMBER_ID>` mentions for status/blockers/ETA
- If a customer has no open tickets, still make that explicit in its customer thread when running the Slack rhythm; don't silently look like Patricia forgot the customer.

## Verification checklist

Before calling the fix done:

- Local syntax/build checks pass for changed Patricia code.
- The branch/commit is pushed if the fix belongs on a PR.
- VM-local `/health` and `/ready` are green.
- Container `docker compose ps` shows the Patricia container up on the expected port.
- Runtime-installed skill contains the intended new scope/format text.
- Runtime-installed skill does not contain obsolete pilot text such as `Pilot scope: E+Rose only`.
- Hash or grep evidence proves the live runtime file, not only the deploy checkout, changed.

## Pitfalls

- Don't trust `skill_view` behavior from an old runtime if the repo file has changed; Patricia may have self-improved the installed runtime skill earlier and left stale instructions in `/var/data/hermes/skills`.
- Don't fix only `SOUL.md` when the behavior comes from a named Hermes skill; patch/sync the actual skill library too.
- Don't post a live Slack rally/brief during verification unless the user explicitly asks; verify the deployed skill/config instead to avoid channel spam.

## References

- `references/patricia-customer-task-runtime-skill-drift.md` — concrete staging incident: old E+Rose-only runtime skill overrode the all-customer repo skill, plus the verification pattern.
