# exe.dev VM as Patty Smart Mode upstream

Use this when the user wants to run Patty/Hermes on an exe.dev VM instead of Render, then expose it to `pathway-web` `/patty` Smart Mode.

## Correct architecture

Do not point the web UI directly at raw Hermes. Pathway Smart Mode expects the existing web contract:

```text
my-app /api/patty/chat
  -> signs Patty agent JWT
  -> POST <upstream>/api/chat/stream
  -> receives NDJSON
  -> streams to /patty UI
```

So the exe.dev shape is:

```text
pathway-web /api/patty/chat
  -> https://<vm>.exe.xyz/api/chat/stream
  -> patty-agent-service wrapper
  -> local Hermes API Server on 127.0.0.1
  -> Patty MCP tools
  -> Supabase / restaurant data
```

## exe.dev setup

```bash
ssh exe.dev new --json
ssh <vm>.exe.xyz
```

Inside the VM:

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
hermes doctor

# Node 20+ if needed
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt-get install -y nodejs

git clone git@github.com:pathway-intelligence/pathway-web.git
cd pathway-web
git checkout codex/patty-hermes-agent
cd patty-agent-service
npm install
```

## Required service env

Set these in `patty-agent-service/.env`, systemd, or another process manager. Do not print secrets into chat/logs.

```bash
PORT=8080
HERMES_HOME=/home/$USER/.hermes-patty

PATTY_BUSINESS_ID=<business_uuid>
PATTY_INTERNAL_JWT_SECRET=<same secret pathway-web uses for signPattyAgentJwt>

SUPABASE_URL=<supabase_url>
SUPABASE_SERVICE_ROLE_KEY=<service_role_key>
PATTY_DATABASE_URL=<postgres_url_if_sql_tools_need_it>

ANTHROPIC_API_KEY=<key>        # or another Hermes provider key
HERMES_PROVIDER=anthropic
HERMES_MODEL=claude-sonnet-4-6
HERMES_TOOLSETS=all

# Optional native Telegram front door
TELEGRAM_BOT_TOKEN=<bot_token>
TELEGRAM_ALLOWED_USERS=<telegram_user_ids>
```

Start the wrapper:

```bash
npm start
curl http://localhost:8080/health
```

Expected health: `{"ok":true}`.

## Expose through exe.dev HTTPS proxy

From local/lobby:

```bash
ssh exe.dev share port <vm> 8080
ssh exe.dev share set-public <vm>
```

Public mode is necessary if Vercel/local Next needs server-to-server access without exe.dev browser login. Then verify:

```bash
curl https://<vm>.exe.xyz/health
```

## Wire pathway-web Smart Mode

In `my-app/.env.local`:

```bash
PATTY_AGENT_SERVICE_URL=https://<vm>.exe.xyz
PATTY_INTERNAL_JWT_SECRET=<same exact secret as VM>
```

Restart Next/Vercel after env changes.

Important pitfall: the web route must prioritize `PATTY_AGENT_SERVICE_URL` before `AGENT_GATEWAY_URL`, `PATTY_API_BASE`, `PATTY_API_URL`, and the legacy fallback. Branch `codex/patty-hermes-agent` contains this shape. If the active worktree route lacks it, setting `PATTY_AGENT_SERVICE_URL` will do nothing and Smart Mode will keep hitting legacy Python Patty.

Expected endpoint resolution:

```js
const endpoint = (
  process.env.PATTY_AGENT_SERVICE_URL
    ? `${process.env.PATTY_AGENT_SERVICE_URL.replace(/\/$/, '')}/api/chat/stream`
    : process.env.AGENT_GATEWAY_URL
    ? `${process.env.AGENT_GATEWAY_URL.replace(/\/$/, '')}/api/chat/stream`
    : process.env.PATTY_API_BASE
      ? `${process.env.PATTY_API_BASE.replace(/\/$/, '')}/api/chat/stream`
      : coerceToStream(process.env.PATTY_API_URL) ||
        'https://pathway-agents.onrender.com/api/chat/stream'
)
```

## Smoke test and failure map

1. Open `/patty`.
2. Enable Smart Mode.
3. Send: `what restaurants do I have access to?`
4. Verify exe.dev VM logs show `POST /api/chat/stream`.

Common failures:

- `403`: selected business in the web JWT does not match VM `PATTY_BUSINESS_ID`.
- `502`: wrapper cannot reach Hermes API server, Hermes profile failed to start, model key missing, or Patty MCP failed to connect.
- UI says `Something went wrong`: inspect upstream response body; the web route wraps non-OK upstream responses as JSON.

## Notes

- For a first smoke test, skip Telegram and verify web Smart Mode first.
- Keep `HERMES_HOME` persistent on the VM so Hermes memory, sessions, profile registry, and generated artifacts survive restarts.
- Raw Hermes API Server is not enough by itself for Pathway Smart Mode because the UI expects Patty JWT auth, business scoping, session persistence, context injection, and NDJSON event translation from `patty-agent-service`.
