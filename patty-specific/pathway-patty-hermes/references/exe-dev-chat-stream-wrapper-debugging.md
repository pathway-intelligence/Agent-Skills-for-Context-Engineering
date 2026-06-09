# exe.dev Patty chat-stream wrapper debugging

Use this when Vercel `/api/patty/chat` is mapped to `https://<vm>.exe.xyz` and returns 503/501.

## Expected port shape

Do **not** expose raw Hermes publicly.

- Public exe.dev HTTPS proxy: `https://<vm>.exe.xyz` -> local port `8080`
- Local port `8080`: `patty-agent-service` wrapper with `POST /api/chat/stream`
- Local Hermes API server: usually `127.0.0.1:8765`, private behind the wrapper
- Hermes gateway/MCP/tools: local child processes behind the wrapper

## Fast diagnosis

From local machine:

```sh
ssh exe.dev 'share show <vm-name>'
ssh <vm>.exe.xyz 'ss -ltnp 2>/dev/null | sed -n "1,120p"'
```

Then inside the VM:

```sh
curl -i http://127.0.0.1:8080/health
curl -i -X POST http://127.0.0.1:8080/api/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"test"}'
```

Interpretation:

- Vercel/exe returns `503`: exe.dev is usually proxying to the wrong local port or no process is listening there. Check `share show` vs `ss -ltnp`. Fix with:

```sh
ssh exe.dev 'share port <vm-name> 8080'
```

- Local `GET /health` works but `POST /api/chat/stream` returns `501 Unsupported method`: the process on 8080 is the wrong/incomplete wrapper, often a tiny health server. Replace it with `patty-agent-service`; do not just “start Hermes.”
- Local `POST /api/chat/stream` returns `401/403` without a Vercel JWT: good. The route exists and auth is the next boundary.
- Local `POST /api/chat/stream` returns `404/501`: wrong server or wrong route.

## Starting the right wrapper on exe.dev

If the VM does not have GitHub auth, do not create a key per VM. Stream the source from a local checkout:

```sh
cd /Users/akash/Desktop/pathway/pathway-web
git fetch origin feat/patty-hermes-web-routing-config
git archive origin/feat/patty-hermes-web-routing-config patty-agent-service \
  | ssh <vm>.exe.xyz 'mkdir -p ~/pathway-web && tar -x -C ~/pathway-web'
```

On the VM:

```sh
cd ~/pathway-web/patty-agent-service
npm ci
set -a
source .env.local
set +a
npm start
```

Required env shape:

```sh
PORT=8080
PATTY_BUSINESS_ID=<business uuid>
PATTY_INTERNAL_JWT_SECRET=<same secret as Vercel>
SUPABASE_URL=<supabase url>
SUPABASE_SERVICE_ROLE_KEY=<service role key>
HERMES_HOME=/home/exedev/hermes
HERMES_BIN=hermes
HERMES_API_SERVER_PORT=8765
HERMES_PROVIDER=anthropic
HERMES_MODEL=claude-sonnet-4-6
ANTHROPIC_API_KEY=<key>
DAYTONA_API_KEY=<key>
```

If `npm` is missing on a bare VM, install Node 22 once:

```sh
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt-get install -y nodejs
node --version
npm --version
```

No-sudo fallback:

```sh
cd ~
curl -fsSL https://nodejs.org/dist/v22.16.0/node-v22.16.0-linux-x64.tar.xz -o node.tar.xz
tar -xf node.tar.xz
mkdir -p ~/.local
mv node-v22.16.0-linux-x64 ~/.local/node22
export PATH="$HOME/.local/node22/bin:$PATH"
```

## Auth-free clone alternatives

Prefer this order:

1. `git archive ... | ssh <vm>.exe.xyz tar -x ...` from a local repo.
2. SSH agent forwarding: `ssh -A <vm>.exe.xyz`, then clone with `git@github.com:...`.
3. HTTPS token clone only if intentionally storing/using GitHub credentials on the VM.
