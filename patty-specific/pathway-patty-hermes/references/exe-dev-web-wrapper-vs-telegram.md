# exe.dev Patty web wrapper vs Telegram service

Use this when Vercel `/api/patty/chat` routes to an exe.dev Patty/Hermes VM and returns 503/501, or when standing up web Smart Mode beside an existing Telegram bot.

## Correct runtime shape

Do not expose raw Hermes or the Telegram Python wrapper directly to Vercel.

```text
Vercel /api/patty/chat
  -> https://<vm>.exe.xyz/api/chat/stream
  -> patty-agent-service on public exe.dev share port
  -> localhost Hermes API server
  -> Patty MCP tools
```

If the VM already runs a Telegram Patty service, leave it alone. Run the web wrapper on a separate port instead.

Typical exe.dev split:

```text
Telegram/Python wrapper: 127.0.0.1:8080   # keep if already live
Web patty-agent-service: 0.0.0.0:8081     # exe.dev share points here
Hermes API for web:      127.0.0.1:8766   # separate from Telegram/default
HERMES_HOME:             /home/exedev/hermes-web
```

Then:

```sh
ssh exe.dev 'share port <vm-name> 8081'
```

## Diagnose 503 vs 501 quickly

- `503` from Vercel with external call to `https://<vm>.exe.xyz/api/chat/stream` often means exe.dev share points at the wrong/dead port. Check:

```sh
ssh exe.dev 'share show <vm-name>'
ssh <vm>.exe.xyz 'ss -ltnp | grep -E ":(8080|8081|8765|8766)"'
```

- `501 Unsupported method ('POST')` means the public port is hitting the wrong server, often the old Python `HermesPatty/0.1` health wrapper. That wrapper may serve `/health` but does not implement `POST /api/chat/stream`.

Good public target is `patty-agent-service`; `curl http://127.0.0.1:<port>/health` should return a simple `{"ok":true}` from the Node wrapper, not the old Python `{"service":"hermes-patty"...}` response.

## Starting patty-agent-service on exe.dev

Copy the service without giving the VM a GitHub key:

```sh
git archive origin/feat/patty-hermes-web-routing-config patty-agent-service \
  | ssh <vm>.exe.xyz 'mkdir -p ~/pathway-web && tar -x -C ~/pathway-web'
```

Install Node if needed, then from the VM:

```sh
cd ~/pathway-web/patty-agent-service
set -a
source .env
set +a
PORT=8081 HERMES_HOME=/home/exedev/hermes-web HERMES_API_SERVER_PORT=8766 npm start
```

## Required env gotchas

`PATTY_DATABASE_URL` and `PATTY_DATABASE_ROLE` are not enough. They power scoped SQL tools, but startup/context loading uses Supabase JS and requires:

```sh
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
```

Also required for web routing/auth/profile startup:

```sh
PATTY_BUSINESS_ID=<business uuid>
PATTY_INTERNAL_JWT_SECRET=<same secret as Vercel>
HERMES_BIN=/opt/hermes/.venv/bin/hermes   # if `hermes` is not on PATH
ANTHROPIC_API_KEY=<model key>
HERMES_HOME=/home/exedev/hermes-web       # not /var/data on exe.dev unless created/writable
HERMES_API_SERVER_PORT=8766               # avoid colliding with Telegram/default gateway
PORT=8081
```

If the error is `spawn hermes ENOENT`, Hermes may already be installed but not on PATH. On these Patty VMs, check `/opt/hermes/.venv/bin/hermes` and set `HERMES_BIN` to that absolute path.

If the error is `EACCES: permission denied, mkdir '/var/data'`, replace Render's `HERMES_HOME=/var/data/hermes` with a writable exe.dev path like `/home/exedev/hermes-web`.

## Business ID reminder from E+ROSE pilot

`3c773c27-d937-4091-843b-4fa67318609d` is E+ROSE. Verify from repo/DB if reused in a new context, but do not confuse this business id with VM name or service URL.