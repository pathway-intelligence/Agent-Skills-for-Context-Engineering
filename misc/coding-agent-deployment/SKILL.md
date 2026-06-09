---
name: coding-agent-deployment
description: "Deploy and harden Slack/Linear/GitHub coding agents that can work tickets, push branches, and open/review PRs."
version: 1.0.0
author: Hermes Agent
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [coding-agent, github-app, slack, linear, pr-workflow, deployment]
---

# Coding Agent Deployment

Use this skill when setting up or troubleshooting an autonomous coding worker agent like Patrick: a Hermes-backed bot reachable from Slack, capable of reading tickets, editing code, pushing branches, opening PRs, reviewing PRs, and reporting status.

## Core architecture

A production coding worker needs four separate pieces. Do not conflate them:

1. **Messaging trigger** — Slack/Telegram/API server receives user instructions.
2. **Coding runtime** — writable repo checkout, terminal/file tools, tests/build/browser verification.
3. **GitHub identity** — fine-grained PAT for quick setup, or GitHub App installation tokens for the proper bot setup.
4. **Work intake** — manual Slack request at first; Linear polling/webhook later for autonomous ticket pickup.

## GitHub access: PAT vs GitHub App

Fast path: fine-grained PAT.
- Acts as the human user who created it.
- Good for getting the agent working today.
- Scope it to selected repositories only.

Proper bot path: GitHub App.
- Acts as the app/bot.
- Best audit trail and least-privilege story.
- Requires App ID, Installation ID, and private key.
- Use short-lived installation tokens over HTTPS; do not use SSH keys for the bot.

GitHub App auth does **not** need Client ID/Client Secret for server-side repo work. Those are for user OAuth/login flows.

See `references/github-app-coding-agent-permissions.md` for exact permission choices and setup notes.

## Required runtime checklist

Before claiming the agent can open PRs, verify all of this in the live runtime. If using GitHub App auth, the wrapper must mint a short-lived installation token at startup and export both `GITHUB_TOKEN` and `GH_TOKEN` into the child Hermes runtime; merely passing App ID / Installation ID / private-key path through env is not enough.

See `references/patrick-dashboard-and-github-app-runtime.md` for the Patrick pattern: token minting via GitHub App JWT, secret mount permissions, and a token-protected operator dashboard.

Before claiming the agent can open PRs, verify all of this in the live runtime:

```bash
command -v git
git --version
command -v gh
gh --version | head -1
printenv GITHUB_TOKEN >/dev/null || printenv GH_TOKEN >/dev/null
git -C /workspace/<repo> status --short --branch
gh auth status
```

If the repo checkout is missing, clone it into a durable mounted workspace, not inside the image layer:

```bash
cd /workspace
gh repo clone OWNER/REPO repo
```

Set the agent's terminal cwd to the repo path, e.g. `/workspace/patricia`, so ordinary file/terminal tools operate in the product repo instead of the wrapper app.

## Skill and workflow bootstrapping

A coding worker should have local/bundled access to the skills it depends on, not just whatever happens to be in the base image. Bundle or install at least:

- GitHub PR workflow and GitHub auth/review skills
- systematic debugging
- test-driven development
- code review/requesting-review workflow
- planning/spike workflow
- project-specific framework conventions, e.g. Next.js conventions
- a local worker skill describing the agent's exact mission and final-response shape

If the wrapper copies bundled skills into `$HERMES_HOME/skills`, make sure updates refresh existing bundled skills. A bootstrap that skips when `SKILL.md` already exists leaves stale worker instructions behind after deploys.

## Slack gotchas

Slack image/file upload requires the **bot token scope** `files:write`. It is not an app-level token scope. If image generation succeeds but Slack upload fails with `missing_scope needed: files:write`, update the Slack app OAuth Bot Token Scopes and reinstall the app.

To reduce chatty Slack behavior:

```env
SLACK_REQUIRE_MENTION=true
SLACK_STRICT_MENTION=true
SLACK_FREE_RESPONSE_CHANNELS=
SLACK_ALLOWED_CHANNELS=C123...,C456...
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
```

Use channel allowlists and strict mention before adding elaborate prompt rules.

## Operator visibility and dashboard safety

For first coding-agent tasks, give operators visibility without exposing raw internals publicly:

- Keep a simple Slack progress contract: inspect → edit → test → push → PR.
- For live operational visibility, expose logs/status through a small token-protected dashboard or SSH tunnel, not a public unauthenticated route.
- Use an explicit dashboard token (`PATRICK_DASHBOARD_TOKEN`-style), accepted via `Authorization: Bearer`, an HttpOnly cookie, or a one-time `?token=` login that sets the cookie and redirects away from the URL.
- If no dashboard token is configured, the dashboard should fail closed.
- Redact token-shaped strings in dashboard log output, HTML-escape logs, and set defensive headers such as `X-Frame-Options: DENY` and `X-Content-Type-Options: nosniff`.
- Prefer SSH-tunneled localhost access first. If the user wants Pathway-only web access later, put Cloudflare Access / Google OIDC / proper reverse-proxy auth in front rather than hand-rolling OAuth in a tiny health server.

## Linear-driven autonomous work

GitHub webhooks do not start work from Linear tickets. For Linear assignment workflows, use one of:

1. Manual Slack bridge: “work on LIN-123 and open a PR.”
2. Linear polling watchdog: periodically query issues assigned/labeled/statused for the agent.
3. Linear webhook: event-driven, but requires public endpoint, signature verification, idempotency, and queueing.

A safe Linear work intake rule should require an explicit routing signal such as label `patrick` plus status `Ready for Patrick`, not merely “assigned” if humans also use assignments.

## PR workflow contract

For any coding task, the agent should:

1. Load its worker skill and relevant GitHub/debugging/testing skills.
2. Inspect repo state and relevant files before editing.
3. Create a feature branch from the intended base.
4. Make the smallest correct change.
5. Run relevant tests/build/typecheck.
6. Browser-verify UI-visible work when relevant.
7. Stage only intended files.
8. Commit with a focused conventional message.
9. Push branch.
10. Create PR with summary, validation, browser notes, and blockers.
11. Report the verified PR URL back to Slack/Linear.

Never claim success until the PR URL is verified from GitHub.

## Pitfalls

- If the wrapper bind-mounts a host secret directory read-only into a non-root container, remember both file ownership and directory traversal: the key file must be readable by the container UID/GID (e.g. `chown 10000:10000 key.pem && chmod 600 key.pem`) and the parent env directory must allow execute traversal without listing secrets (e.g. `chmod 711 envdir`). Bake this into the deploy script; otherwise every deploy can reset permissions and put the container back into a crash loop.
- When accepting host-style private-key paths in env (e.g. `/srv/patrick/env/key.pem`) but reading inside a container mount (e.g. `/run/patrick-env/key.pem`), normalize/translate the path at startup and strip accidental shell quotes from env-file values.
- GitHub App install on a personal account usually does not grant clean access to org-owned repos. For org repos, ask an org owner to install the app on selected repos, or use a user fine-grained PAT temporarily.
- If GitHub App webhook is off, leave event subscriptions empty. Subscriptions are only needed for event-driven PR/comment/CI reactions.
- If Workflows has no read-only option, set it to No access unless the agent is explicitly allowed to edit `.github/workflows/*`.
- Do not grant GitHub org/account permissions for normal coding work. Repository-level permissions are enough.
- Avoid GitHub App SSH setup for coding bots. Use HTTPS remotes with installation tokens.
- Do not give Administration, Secrets, Environments, Deployments write, Codespaces, Agent secrets/tasks/variables, or Webhooks write unless a specific future workflow requires it.
