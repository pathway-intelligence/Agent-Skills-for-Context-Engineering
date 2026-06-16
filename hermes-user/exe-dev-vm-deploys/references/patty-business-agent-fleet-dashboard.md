# Patty business Agent Fleet dashboard exposure

Use this when a Patty business VM (for example `hermes-patty-pattys-burger-joint`) needs its Hermes dashboard visible from Pathway Agent Fleet.

## Durable pattern

1. The Patty business compose needs a sibling `hermes-dashboard` service using the same image, env file, `HERMES_HOME`, and workspace volumes as `hermes-patty`.
2. Run the dashboard command against the shared Hermes home:

```yaml
command:
  - /opt/hermes/.venv/bin/hermes
  - dashboard
  - --host
  - 0.0.0.0
  - --port
  - "9119"
  - --no-open
  - --skip-build
  - --insecure
ports:
  - "${PATTY_DASHBOARD_BIND_HOST:-0.0.0.0}:${PATTY_DASHBOARD_HOST_PORT:-9119}:9119"
```

3. The deploy script must start both services:

```bash
docker compose -p "$compose_project" up -d --remove-orphans hermes-patty hermes-dashboard
```

4. If the VM checkout is tar-streamed and has no `.git`, the deploy script needs `PATTY_SKIP_GIT=1` / `PATTY_DEPLOY_COMMIT=<sha>` support. Otherwise it will fail in the VM-side `git -C "$checkout_dir" ...` step.
5. Point exe.dev's private HTTPS proxy at the dashboard port:

```bash
ssh exe.dev share port <vm-name> 9119
```

6. If the VM should appear in Agent Fleet for the Pathway team, grant team/share access without making it public:

```bash
ssh exe.dev share access allow <vm-name>
ssh exe.dev share add <vm-name> team
```

7. Keep mode private. Never run `share set-public` for an insecure Hermes dashboard.

## Agent Fleet card URL convention

For the local `pathway-agents` dashboard plugin, cards should open the explicit dashboard path, not the root URL:

```json
{
  "dashboard_url": "https://<vm>.exe.xyz/dashboard",
  "health_url": "https://<vm>.exe.xyz/api/dashboard/plugins",
  "service_url": "https://<vm>.exe.xyz/dashboard"
}
```

The root URL may work after `share port`, but `/dashboard` makes the intent clear and avoids the operator thinking the service link is a generic app root.

## Verification

From the VM:

```bash
docker compose -p <business> ps
ss -ltnp | grep -E ':(8080|8000|9119)\b'
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

Expected dashboard evidence:

- compose shows `0.0.0.0:9119->9119/tcp`
- `ss` shows `0.0.0.0:9119`
- `/api/dashboard/plugins` returns dashboard plugin JSON

From outside:

```bash
ssh exe.dev share show <vm-name>
curl -I https://<vm-name>.exe.xyz/dashboard
```

Expected:

- `Port: 9119`
- `Mode: Private`
- team share/access present when desired
- unauthenticated curl gets `307` to `/__exe.dev/login?...redirect=%2Fdashboard`

## Pitfalls

- Binding `0.0.0.0:9119` is necessary for fleet forwarding but not sufficient; `ssh exe.dev share port <vm> 9119` is what makes the root/fleet URL point at the dashboard.
- A healthy Patty `/health` only proves the bot runtime health server is up. It does not prove the dashboard is registered in Agent Fleet or that `/dashboard` is the configured card URL.
- The local Agent Fleet page at `127.0.0.1:9119/pathway-agents` reads the local plugin's `agents.json`, not remote VM state. Add/update the card there separately when a new VM dashboard is exposed.
- Do not use `https://<vm>.exe.xyz/` as the card `dashboard_url` when the user expects an explicit dashboard path. Prefer `/dashboard`.
- Patty readiness can show `http_401` if the wrapper probes the API server with an internally generated key while Hermes gateway uses `API_SERVER_KEY`. The durable fix is for Patty config to fall back from `HERMES_INTERNAL_API_KEY` to `API_SERVER_KEY`, and from `HERMES_API_SERVER_HOST/PORT` to `API_SERVER_HOST/PORT`, so wrapper readiness and gateway auth use the same values.
