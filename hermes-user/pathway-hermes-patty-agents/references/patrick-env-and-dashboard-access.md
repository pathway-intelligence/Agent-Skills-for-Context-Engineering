# Patrick env, staging Supabase, and dashboard access

Use this when configuring hermes-patrick on exe.dev, especially when the user asks what env vars to provide, whether staging Supabase is read-only, or how to open the Patrick dashboard.

## Env source of truth

For Patrick on exe.dev, the manual env file is:

```text
/srv/patrick/env/patrick.env
```

The wrapper generates runtime Hermes env files from it under:

```text
/var/data/hermes/.env
/var/data/hermes/profiles/<profile>/.env
```

Verify the generated files, not only `docker exec env`, because the container process env and Hermes terminal/profile env can differ.

## Sensible staging env set

Minimum Patrick identity/model/Slack:

```env
PATRICK_TEAM_ID=pathway
PATRICK_TEAM_NAME=Pathway
PATRICK_TIMEZONE=America/New_York

OPENAI_API_KEY=<openai key>
HERMES_PROVIDER=openai
HERMES_MODEL=gpt-4o-mini

SLACK_APP_TOKEN=<xapp token>
SLACK_BOT_TOKEN=<xoxb token>
SLACK_REQUIRE_MENTION=true
SLACK_STRICT_MENTION=true
SLACK_REPLY_TO_MODE=first
SLACK_REPLY_IN_THREAD=true
```

Staging Supabase API access:

```env
SUPABASE_URL=https://<staging-project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<staging service-role key>
```

Direct SQL/Postgres access, only if Patrick should inspect/query with SQL:

```env
SUPABASE_DB_URL=<postgres connection URI>
PATTY_DATABASE_URL=<same postgres connection URI>
```

`PATTY_DATABASE_URL` is not a separately-created Patty resource. It is just the direct Postgres URI for the Supabase project. If the user already has it named `SUPABASE_DB_URL`, duplicate the exact value into `PATTY_DATABASE_URL`; do not rely on `${SUPABASE_DB_URL}` expansion in plain env files.

## Changing Patrick's provider/model (and why Doppler alone does nothing)

Patrick on exe.dev is **NOT wired to deploy from Doppler** by default. `deploy-patrick.sh` honors `PATRICK_SKIP_DOPPLER`: the GitHub workflow (`deploy-hermes-patrick.yml`) defaults `PATRICK_SKIP_DOPPLER=1`, and there is usually no `/srv/patrick/doppler-tokens/prd.token`. With skip=1 the deploy uses the LOCAL `/srv/patrick/env/patrick.env` and never touches Doppler. So you can mirror the env into a Doppler `patrick/prd` config (good as a source-of-truth copy), but **changing Doppler will not affect the running agent** until Patrick is actually Doppler-linked (mint a `prd.token` into `/srv/patrick/doppler-tokens/` and flip the workflow default to `PATRICK_SKIP_DOPPLER=0`).

To actually switch the chat model/provider (e.g. to OpenRouter `deepseek/deepseek-v4-pro`):

1. Edit the VM file `/srv/patrick/env/patrick.env` (back it up first):
   - `HERMES_PROVIDER=openrouter`
   - `HERMES_MODEL=deepseek/deepseek-v4-pro`  (verify the slug exists: `curl -s https://openrouter.ai/api/v1/models | grep <name>`)
2. Optionally mirror the same two keys into Doppler `patrick/prd` to keep the copy current.
3. **Recreate the container** — a plain `docker restart` does NOT reload `env_file`; you must force-recreate:
   ```bash
   cid=hermes-patrick-hermes-patrick-1
   WD=$(docker inspect "$cid" --format '{{ index .Config.Labels "com.docker.compose.project.working_dir"}}')
   PROJ=$(docker inspect "$cid" --format '{{ index .Config.Labels "com.docker.compose.project"}}')
   cd "$WD" && docker compose -p "$PROJ" up -d --force-recreate hermes-patrick
   ```
4. Verify: `docker exec "$cid" printenv HERMES_PROVIDER HERMES_MODEL`, then check logs for a clean gateway start.

Scope note: `HERMES_PROVIDER`/`HERMES_MODEL` only move the **chat agent**. Image-gen / TTS / STT have their own `*_PROVIDER` vars (often `openai`) and still consume `OPENAI_API_KEY`. Moving chat to a non-OpenAI provider does NOT break those as long as `OPENAI_API_KEY` is still present. Confirm the OpenAI key is still set before assuming media features broke.

## Read/write semantics

`SUPABASE_SERVICE_ROLE_KEY` is not read-only. It bypasses RLS and can write. That may be fine for staging if the user explicitly accepts it.

For hard read-only enforcement, do not give the service-role key. Give a read-only Postgres user in `PATTY_DATABASE_URL` instead.

## Wrapper passthrough pitfall

Putting vars in `patrick.env` is not enough unless the wrapper passes them through into generated Hermes env files. For Supabase/Product DB access, ensure `ENV_PASSTHROUGH` in `hermes-patrick/src/hermes_patrick/start.py` includes:

```python
"SUPABASE_URL",
"SUPABASE_SERVICE_ROLE_KEY",
"SUPABASE_DB_URL",
"PATTY_DATABASE_URL",
```

Then redeploy/recreate Patrick and verify by sourcing `/var/data/hermes/.env` and the Patapop profile env files if workers need access.

## Dashboard SSH tunnel

Clean dashboard tunnel:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -N -L 127.0.0.1:9120:127.0.0.1:9119 exedev@hermes-patrick.exe.xyz
```

Open:

```text
http://127.0.0.1:9120
```

Meaning: SSH into the Patrick exe.dev VM and forward local port 9120 to the dashboard bound to remote-local port 9119.

Anyone with SSH authorization to the VM can create the same tunnel using their own private key. Treat dashboard access as admin/operator access: it can expose shared Patrick/Patapop sessions, Kanban state, logs, processes, and runtime artifacts. This is acceptable for internal Patrick/Patricia operators, not as a customer/user privacy boundary for Patty agents.
