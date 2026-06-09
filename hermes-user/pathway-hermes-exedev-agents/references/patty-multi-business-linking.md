# hermes-patty multi-business linking (deploy-business.sh)

CORRECTION (2026-06, user-confirmed): Patty is deployed ONE VM PER BUSINESS, not one shared VM you switch between businesses. Each Patty box (`hermes-patty.exe.xyz`=Green Collective, `hermes-patty-erose.exe.xyz`=E+ROSE, etc.) serves exactly ONE business, pinned by `PATTY_DEPLOYMENT`. The `${PATTY_DEPLOYMENT}` parameterization is a TEMPLATE mechanism so the same compose/script stamps out each box's single container — not a live multi-tenant switch. So in practice you don't "relink an existing VM to a different business"; you operate that business's own VM. The `deploy-business.sh <business>` recipe below is how each box is (re)deployed for its own business.

Team-VM note: some Patty boxes are team-owned. A non-admin with access can `ssh <vm>.exe.xyz` directly but the box will NOT show in `ssh exe.dev ls` (`--a` is admin-only). DNS-probe hostname variants (watch word order: `hermes-patty-erose`, not `patty-hermes-erose`) before assuming a box is missing.

Patty's whole compose stack is parameterized:

## Compose parameterization

`deploy/exe-dev/docker-compose.yml`:

```yaml
services:
  hermes-patty:
    image: pathway/patty-python-${PATTY_DEPLOYMENT}:local
    env_file:
      - path: /srv/patty/env/${PATTY_DEPLOYMENT}.env
        required: true
    volumes:
      - /srv/patty/${PATTY_DEPLOYMENT}-python/hermes:/var/data/hermes
      - /srv/patty/${PATTY_DEPLOYMENT}/workspace:/workspace
    ports:
      - "127.0.0.1:${PATTY_HOST_PORT:-8080}:8080"
```

Editing this file or businesses.yaml does NOT change a running container. It only matters at the next `deploy-business.sh` run.

## deploy-business.sh flow

`bash deploy-business.sh <business> [git-ref-or-sha]` (default ref `origin/main`):

1. Validates `<business>` (alnum/dot/dash/underscore only).
2. `export PATTY_DEPLOYMENT="$business"`, `PATTY_HOST_PORT=${PATTY_HOST_PORT:-8080}`.
3. Requires per-business Doppler token `/srv/patty/doppler-tokens/<business>.token` AND a shared token `/srv/patty/doppler-tokens/vm-shared.token` (falls back to `shared.token`). Missing token → hard fail.
4. Fetches/checks out the repo at `<ref>` into `/srv/patty/deploy-checkouts/patty`.
5. GENERATES `/srv/patty/env/<business>.env` by merging Doppler secrets + businesses.yaml registry fields.
6. Builds + restarts compose (project name defaults to `<business>`).
7. Health-checks `http://127.0.0.1:<port>/` (and readiness).

## Env-key sourcing (from deploy-business.sh arrays)

- shared_env (from shared Doppler token): AGENTMAIL_MCP_URL, ANTHROPIC_API_KEY, HERMES_MODEL, HERMES_PROVIDER, HERMES_TERMINAL_BACKEND, HERMES_TERMINAL_PERSISTENT, OPENAI_API_KEY, PATTY_DATABASE_ROLE, PATTY_DATABASE_SSL, PATTY_DATABASE_URL, PATTY_INTERNAL_JWT_SECRET, PORT, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_URL, TERMINAL_ENV, TOOL_GATEWAY_USER_TOKEN
- optional_shared_env: HERMES_STT_OPENAI_MODEL, OPENROUTER_API_KEY, PATTY_CONVERSATION_LOGGING_ENABLED, STT_OPENAI_BASE_URL, STT_OPENAI_MODEL, VOICE_TOOLS_OPENAI_KEY
- business_env (from per-business Doppler token): AGENTMAIL_API_KEY, PATTY_BUSINESS_ID, SUPERMEMORY_API_KEY, TELEGRAM_ALLOWED_USERS, TELEGRAM_BOT_TOKEN
- optional_business_env: PATTY_CONVERSATION_LOGGING_CHANNEL, PATTY_CONVERSATION_LOGGING_TABLE
- registry_env (from businesses.yaml): PATTY_RESTAURANT_IDS, PATTY_BUSINESS_SLUG, PATTY_USER_ID
- derived_env (computed): HERMES_STT_ENABLED, HERMES_STT_OPENAI_MODEL, HERMES_STT_PROVIDER, SUPERMEMORY_CONTAINER_TAG, VOICE_TOOLS_OPENAI_KEY

So: identity (business_id, slug, user_id, restaurant_ids, email, extra_tool_groups) comes from a combo of the per-business Doppler config + the businesses.yaml registry entry. SUPERMEMORY_CONTAINER_TAG is derived as `patty_<slug>_<business_id>_granola`, keeping each business's memory isolated.

## businesses.yaml registry entry shape

```yaml
- business_id: "3c773c27-d937-4091-843b-4fa67318609d"
  slug: "e-rose"
  name: "E+ROSE"
  patty_user_id: "8b95dd58-8349-4316-8a11-0362e3ac56b1"
  patty_email: "patty+erose@workwithpathway.com"
  extra_tool_groups:
    - "prep_invoice_read"
  restaurant_ids:
    - "e6d43402-35d1-48d7-83bf-2e0d937d19ff"
```

This is a roster. Presence in businesses.yaml ≠ currently deployed. The live deployment is whichever single business `deploy-business.sh` last ran for.

## Diagnose "which business is live RIGHT NOW"

```bash
ssh hermes-patty.exe.xyz 'docker ps --format "{{.Names}}  {{.Status}}  {{.Image}}"'
# container name + image embed the slug, e.g. green-collective-hermes-patty-1 / pathway/patty-python-green-collective:local
ssh hermes-patty.exe.xyz 'docker exec $(docker ps -q | head -1) sh -c "env | grep -iE \"PATTY_BUSINESS|PATTY_SLUG|PATTY_RESTAURANT|PATTY_USER\""'
ssh hermes-patty.exe.xyz 'ls -la /srv/patty/env/'   # only env files for businesses ever deployed here exist
```

## Switch / relink to a different business

```bash
# 1. Confirm prerequisites exist on the VM
ssh hermes-patty.exe.xyz 'ls -la /srv/patty/doppler-tokens/<business>.token /srv/patty/doppler-tokens/vm-shared.token'
ssh hermes-patty.exe.xyz 'grep -n "<business>" /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev/businesses.yaml'
# 2. Redeploy (this is the ONLY way to relink — editing files alone does nothing)
ssh hermes-patty.exe.xyz '
  cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev
  bash deploy-business.sh <business> origin/main
'
# 3. Verify the live env flipped
ssh hermes-patty.exe.xyz 'docker exec $(docker ps -q | head -1) sh -c "env | grep PATTY_BUSINESS"'
```

If the target business has no Doppler token / no businesses.yaml entry, the deploy hard-fails — that prerequisite must be created first (per-business Doppler service token scoped to that business config, plus a registry entry).

## "Still broken / dog poop" triage

A vague complaint after a "linking fix" is almost always one of:
- (a) Wrong business should be served → redeploy with correct `<business>` + its Doppler token.
- (b) Edited businesses.yaml/compose/env and expected the LIVE container to change → no; must re-run deploy-business.sh. Tell-tale: `docker ps` uptime predates their edit.
- (c) Correct business is served but its data/behaviour is wrong → "linking" is a red herring; debug the DB/tooling, not the deployment.

Always pull `docker ps` (uptime + slug) + live container env + env-file listing BEFORE guessing which one it is.
