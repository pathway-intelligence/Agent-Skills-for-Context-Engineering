# Patricia → Patrick architecture notes (2026-06)

These notes capture a Patricia repo inspection used to explain how to replicate the setup for Patrick.

## Patricia is three separate deployments

### 1. Public challenge app

- Vercel project: `challenge`
- Root directory: repo root `/`
- Domain: `savepatty.dev`
- Config: `vercel.json`
- Build script: root `package.json` runs `cd web && npm install && npm run build`
- Frontend: `web/`
- Backend entrypoint: `api/main.py`
- Routes: `/api/*` → `api/main.py`, static frontend from `web/dist`, SPA fallback to `index.html`
- Backend mounts only public challenge/assessment routers:
  - `/api/recruiting/challenge`
  - `/api/assessment`
- Docs disabled; no auth; production CORS allows `https://savepatty.dev`; rate limiter on challenge endpoints.

### 2. Internal CRM app

- Vercel project: `patricia`
- Root directory: `crm/`
- Domain: `pathwaypatty.com` / `www.pathwaypatty.com`
- Config: `crm/vercel.json`
- Frontend: `crm/web/`
- Backend entrypoint: `crm/api/main.py`
- Build script copies shared code at Vercel build time:
  - `../api/dependencies.py` → `crm/api/dependencies.py`
  - `../api/routers` → `crm/api/routers`
  - `../services` → `crm/services`
  - `../models` → `crm/models`
- Source of truth stays in root `api/`, `services/`, `models/`; do not edit the copied CRM build artifacts as canonical code.
- CRM backend mounts internal recruiting routers under `/api/recruiting/*`: candidates, interactions, interviews, ai, campaigns, referrers, grader, settings, emails, todos, cron.
- Auth accepts either `X-API-Key` (`PATRICIA_API_KEY`) or `Authorization: Bearer <Supabase JWT>`.
- Supabase JWT verification restricts users to `@workwithpathway.com`.
- CRM Vercel crons call:
  - `/api/recruiting/cron/poll-replies` every 5 minutes
  - `/api/recruiting/cron/send-scheduled` every 5 minutes
- Cron endpoints require `Authorization: Bearer $CRON_SECRET`.

### 3. Hermes Patricia agent runtime

- Not Vercel.
- VM/domain: `patricia.exe.xyz`
- App root: `/srv/patricia`
- Runtime directory: `hermes-patricia/`
- Docker base: `nousresearch/hermes-agent:latest`
- Entrypoint: `/opt/hermes/.venv/bin/python -m hermes_patricia.start`
- Compose file: `hermes-patricia/deploy/exe-dev/docker-compose.yml`
- Deploy script: `hermes-patricia/deploy/exe-dev/deploy-patricia.sh`
- Workflow: `.github/workflows/deploy-hermes-patricia.yml`
- Persistent data:
  - `/srv/patricia/data/hermes` → `/var/data/hermes`
  - `/srv/patricia/workspace` → `/workspace`
- Health bound locally: `127.0.0.1:8080`
- Hermes API server internal: `127.0.0.1:8765`

Production deploy flow:

1. GitHub Actions triggers on pushes to `main` touching `hermes-patricia/**` or the workflow.
2. Actions SSHes to `patricia.exe.xyz` with `EXE_SSH_PRIVATE_KEY`.
3. It streams the checked-out repo to `/srv/patricia/deploy-checkouts/patricia`.
4. VM-side script downloads Doppler env using `/srv/patricia/doppler-tokens/prd.token`.
5. Env is written to `/srv/patricia/env/patricia.env`.
6. Docker Compose rebuilds/restarts `hermes-patricia`.
7. Script checks `/health`, `/ready`, and verifies VM-local terminal execution.

Important Hermes Patricia env seen in repo docs/scripts:

- `PATRICIA_TEAM_ID`
- `PATRICIA_TEAM_NAME`
- `PATRICIA_WORKSPACE`
- `PATRICIA_ALLOWED_USERS`
- `PATRICIA_TIMEZONE`
- `PATRICIA_CONTEXT_PATH`
- `HERMES_PROVIDER`
- `HERMES_MODEL`
- `HERMES_TOOLSETS`
- `HERMES_MEMORY_PROVIDER`
- `OPENROUTER_API_KEY`
- `ANTHROPIC_API_KEY`
- `OPENAI_API_KEY`
- `HONCHO_API_KEY` or legacy `HUNCHO_API_KEY`
- `SLACK_BOT_TOKEN`
- `SLACK_APP_TOKEN`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_ALLOWED_USERS`
- `GRANOLA_API_KEY`
- `LINEAR_API_KEY`

## Patrick replication recommendation

If Patrick is just another agent/persona, clone only the Hermes runtime:

- `hermes-patrick/`
- `.github/workflows/deploy-hermes-patrick.yml`
- `patrick.exe.xyz`
- `/srv/patrick`
- Doppler project/config `patrick/prd`
- separate Slack/Telegram/Honcho identity where needed

If Patrick also needs web UI/API, add a separate Vercel app directory, e.g. `patrick/`, mirroring the CRM build-copy pattern only as needed.

## Patrick rename checklist

- `hermes-patricia` → `hermes-patrick`
- `hermes_patricia` → `hermes_patrick`
- `Patricia` → `Patrick`
- `patricia` → `patrick` for service/path/domain identifiers
- `PATRICIA_` → `PATRICK_`
- `/srv/patricia` → `/srv/patrick`
- `patricia.exe.xyz` → `patrick.exe.xyz`
- `patricia.env` → `patrick.env`
- `deploy-patricia.sh` → `deploy-patrick.sh`
- `patricia/prd` → `patrick/prd`
- compose project/image/container names → Patrick equivalents
- Honcho defaults should use `patrick`, not `patricia`

## Pitfalls

- Do not reuse Patricia's Honcho workspace/peer for Patrick; memory will contaminate across agents.
- Do not reuse Patricia's Slack/Telegram bot identity unless the user explicitly wants the same visible bot.
- Do not keep `PATRICIA_*` env names in Patrick unless intentionally preserving compatibility; identity-bearing config should be renamed.
- Do not create a Vercel clone unless Patrick actually needs browser UI/API.
- If cloning CRM/backend auth, generalize `PATRICIA_API_KEY` to a neutral `INTERNAL_API_KEY` or support `PATRICK_API_KEY`.
