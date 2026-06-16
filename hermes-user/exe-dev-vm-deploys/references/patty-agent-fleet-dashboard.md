# Patty business VM Agent Fleet dashboard exposure

Use this reference when enabling a Hermes dashboard for a per-business Patty exe.dev VM and making it visible from Agent Fleet.

## Goal

Expose the business VM's Hermes dashboard through the exe.dev private HTTPS proxy / Agent Fleet root URL while keeping it behind exe.dev team auth. Do not make the dashboard public; Hermes dashboard commonly runs with `--insecure` because the outer proxy provides auth.

## Code changes for Patty business deploys

In `hermes-patty/deploy/exe-dev/docker-compose.yml`, add a second service next to `hermes-patty`:

```yaml
  hermes-dashboard:
    image: pathway/patty-python-${PATTY_DEPLOYMENT}:local
    restart: unless-stopped
    depends_on:
      - hermes-patty
    env_file:
      - path: /srv/patty/env/${PATTY_DEPLOYMENT}.env
        required: true
    environment:
      NODE_ENV: production
      HERMES_HOME: /var/data/hermes
      HERMES_TERMINAL_BACKEND: local
      TERMINAL_ENV: local
    volumes:
      - /srv/patty/${PATTY_DEPLOYMENT}-python/hermes:/var/data/hermes
      - /srv/patty/${PATTY_DEPLOYMENT}/workspace:/workspace
    entrypoint: []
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

In `hermes-patty/deploy/exe-dev/deploy-business.sh`, bring up both services:

```bash
docker compose -p "$compose_project" up -d --remove-orphans hermes-patty hermes-dashboard
```

If deploying via tar-stream/preloaded checkout, the script needs a skip-git mode:

```bash
if [[ "${PATTY_SKIP_GIT:-0}" == "1" ]]; then
  log "using pre-synced deploy checkout"
  [[ -d "$checkout_dir" ]] || fail "missing pre-synced checkout: $checkout_dir"
  commit="${PATTY_DEPLOY_COMMIT:-$ref}"
else
  # normal git clone/fetch/checkout path
fi
```

## Readiness pitfall

Patty direct-Hermes env uses unprefixed `API_SERVER_*` variables from Doppler. The Python config must honor those as fallbacks when prefixed `HERMES_API_SERVER_*` values are absent:

```python
api_key = env("HERMES_INTERNAL_API_KEY", env("API_SERVER_KEY"))
api_server_host=env("HERMES_API_SERVER_HOST", env("API_SERVER_HOST", "127.0.0.1"))
api_server_port=int_env("HERMES_API_SERVER_PORT", int_env("API_SERVER_PORT", 8765))
```

Without this, deploy health can show `gateway_status: http_401` because the wrapper probes `/v1/capabilities` using a generated key while the gateway expects `API_SERVER_KEY`.

## Manual tar-stream deploy pattern

From the Patty repo:

```bash
DEPLOY_COMMIT=$(git rev-parse HEAD)
git archive --format=tar HEAD | gzip -c | \
  ssh -i "$HOME/.ssh/id_exe" -o IdentitiesOnly=yes \
    exedev@hermes-patty-pattys-burger-joint.exe.xyz \
  "set -euo pipefail
   app_root=/srv/patty
   checkout_dir=\"\$app_root/deploy-checkouts/patty\"
   tmp_dir=\"\$app_root/deploy-checkouts/patty.tmp.\$\$\"
   mkdir -p \"\$app_root/deploy-checkouts\"
   rm -rf \"\$tmp_dir\"
   mkdir -p \"\$tmp_dir\"
   tar -xzf - -C \"\$tmp_dir\"
   rm -rf \"\$checkout_dir\"
   mv \"\$tmp_dir\" \"\$checkout_dir\"
   cd \"\$checkout_dir\"
   PATTY_SKIP_GIT=1 PATTY_DEPLOY_COMMIT=\"$DEPLOY_COMMIT\" \
     bash hermes-patty/deploy/exe-dev/deploy-business.sh patty-s-burger-joint \"$DEPLOY_COMMIT\""
```

## Agent Fleet / exe.dev proxy commands

Point the private HTTPS proxy root at the dashboard port:

```bash
ssh exe.dev share port hermes-patty-pattys-burger-joint 9119
```

Allow team access and share with the team when needed:

```bash
ssh exe.dev share access allow hermes-patty-pattys-burger-joint
ssh exe.dev share add hermes-patty-pattys-burger-joint team
```

## Verification

On the VM:

```bash
cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev
docker compose -p patty-s-burger-joint ps
ss -ltnp | grep -E ':(8080|8000|9119)\b'
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

Expected evidence:

- `hermes-dashboard` is up.
- Compose shows `0.0.0.0:9119->9119/tcp`.
- `/health` and `/ready` are OK.
- `/api/dashboard/plugins` returns JSON.

From local/operator machine:

```bash
ssh exe.dev share show hermes-patty-pattys-burger-joint
curl -I https://hermes-patty-pattys-burger-joint.exe.xyz/
```

Expected:

- `Port: 9119`
- `Mode: Private`
- team share/access as intended
- unauthenticated curl returns `307` to `/__exe.dev/login`

## Notes

- Dashboard root becomes `https://hermes-patty-pattys-burger-joint.exe.xyz/`.
- Kanban tab is at `/kanban`.
- A per-business Patty dashboard may only show bundled plugins unless a Patty-specific inspector plugin is installed in that VM's `HERMES_HOME/plugins`.
