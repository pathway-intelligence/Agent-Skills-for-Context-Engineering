# exe.dev Patty web wrapper provisioning notes

Use this when wiring Pathway web Smart Mode to an exe.dev VM host such as `https://<vm>.exe.xyz`.

## Correct runtime shape

Do not expose raw Hermes directly to Vercel.

```text
Vercel my-app /api/patty/chat
  -> https://<vm>.exe.xyz/api/chat/stream
  -> exe.dev HTTPS proxy
  -> patty-agent-service on VM, e.g. PORT=8081
  -> local Hermes API/gateway, e.g. HERMES_API_SERVER_PORT=8766
  -> Patty MCP tools / Supabase
```

If a Telegram bot already exists on the same VM, leave it alone. Run the web wrapper on a separate port (commonly `8081`) and point the exe.dev share at that port:

```sh
ssh exe.dev 'share port <vm> 8081'
ssh exe.dev 'share show <vm>'
```

Vercel should keep the normal HTTPS URL without a port:

```sh
PATTY_HERMES_SERVICE_URLS='{"<business-id>":"https://<vm>.exe.xyz"}'
```

## Symptoms and root causes

- `POST https://<vm>.exe.xyz/api/chat/stream -> 503`: exe.dev share is pointed at a dead/wrong port. Check `ssh exe.dev 'share show <vm>'` and VM listeners with `ss -ltnp`.
- `POST /api/chat/stream -> 501 Unsupported method`: the exe.dev share is hitting the old/small Python Telegram/health wrapper, not `patty-agent-service`. Run the web wrapper on its own port and repoint the share.
- `listen EADDRINUSE 0.0.0.0:8080`: another process (often Telegram's existing wrapper) owns 8080. Do not kill live Telegram unless explicitly intended; use `PORT=8081` for web.
- `EACCES mkdir /var/data`: Render disk path leaked into exe.dev. Use a writable home path such as `HERMES_HOME=/home/exedev/hermes-web`.
- `spawn hermes ENOENT`: `HERMES_BIN` points to a nonexistent executable or PATH lacks Hermes. Set it to the actual installed path, commonly `/home/exedev/.local/bin/hermes`.
- `No Anthropic credentials found`: wrapper defaults to Anthropic unless overridden. Set `HERMES_PROVIDER`/`HERMES_MODEL` plus the matching provider key (for example OpenAI/OpenRouter) in the wrapper env.
- `No module named 'daytona'`: terminal backend is configured for Daytona but the SDK is not installed. For exe.dev pilots, prefer `HERMES_TERMINAL_BACKEND=local` unless Daytona is deliberately required.

## Required env classes

`PATTY_DATABASE_URL` / `PATTY_DATABASE_ROLE` are not enough for startup. They power direct SQL tools. The wrapper also needs a Supabase service client for restaurant/context loading.

Minimum web-wrapper env:

```sh
PORT=8081
PATTY_BUSINESS_ID=<business uuid>
PATTY_INTERNAL_JWT_SECRET=<same as Vercel>

SUPABASE_URL=https://<project>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service role key>

HERMES_HOME=/home/exedev/hermes-web
HERMES_BIN=/home/exedev/.local/bin/hermes
HERMES_API_SERVER_PORT=8766

HERMES_PROVIDER=openai              # or openrouter/custom configured provider
HERMES_MODEL=gpt-4.1                # or provider-specific model name
OPENAI_API_KEY=<key>                # or OPENROUTER_API_KEY, etc.

HERMES_TERMINAL_BACKEND=local

# Optional SQL tools
PATTY_DATABASE_URL=<postgres url>
PATTY_DATABASE_ROLE=patty_reader
PATTY_DATABASE_SSL=true
```

## Copying service code without GitHub keys on the VM

Avoid creating a GitHub deploy key per VM. From a local checkout:

```sh
git archive origin/feat/patty-hermes-web-routing-config patty-agent-service \
  | ssh <vm>.exe.xyz 'mkdir -p ~/pathway-web && tar -x -C ~/pathway-web'
```

Then on the VM:

```sh
cd ~/pathway-web/patty-agent-service
npm ci
set -a
source .env
set +a
PORT=8081 npm start
```

Alternative: use SSH agent forwarding (`ssh -A <vm>.exe.xyz`) for a private repo clone; avoid storing private keys on every VM.

## Automatic provisioning outline

A reusable provisioning script should run from the operator laptop, not from Vercel, so secrets are not spread into every VM unnecessarily:

1. Copy `patty-agent-service` with `git archive`.
2. Install Node 22 if missing.
3. Install Hermes if missing (`curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash`).
4. Write `.env` with business, Supabase, model/provider, Hermes paths, and ports.
5. Install a user systemd service for `npm start` with `EnvironmentFile=<service>/.env`.
6. Start/restart the service.
7. Set exe.dev share port to the web wrapper port.
8. Verify local and public `/health`.

For a live Telegram VM, keep separate state and ports:

```sh
PORT=8081
HERMES_HOME=/home/exedev/hermes-web
HERMES_API_SERVER_PORT=8766
```
