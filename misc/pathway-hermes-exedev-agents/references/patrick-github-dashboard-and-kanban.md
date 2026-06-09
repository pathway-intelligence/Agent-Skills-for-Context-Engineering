# Patrick GitHub App, Hermes dashboard, and Kanban notes

Concrete lessons from hardening `hermes-patrick.exe.xyz` as a Pathway coding agent.

## GitHub App auth inside a Dockerized Hermes wrapper

For a Slack coding agent that should push branches/open PRs without a PAT:

1. Configure a GitHub App with the intended repo/org permissions.
2. Put these in the VM env file:
   - `GITHUB_APP_ID`
   - `GITHUB_APP_INSTALLATION_ID`
   - `GITHUB_APP_PRIVATE_KEY_PATH=/srv/<agent>/env/<agent>-github-app.pem`
3. Mount the env/secrets directory read-only into the container, e.g. `/srv/<agent>/env:/run/<agent>-env:ro`.
4. In wrapper startup, translate host-style private-key paths (`/srv/<agent>/env/...`) to the mounted container path (`/run/<agent>-env/...`) before signing.
5. Mint an installation token at startup and export both `GITHUB_TOKEN` and `GH_TOKEN` into the child Hermes env / generated `.env`.
6. Install `gh` in the image and verify from inside the container with `gh api /installation/repositories` and `gh repo view <owner>/<repo>`.

Permission pitfall: the private key must be readable by the container user. Patrick's base image runs as uid/gid `10000`. The deploy script should set:

```bash
chmod 711 /srv/<agent>/env
chown 10000:10000 /srv/<agent>/env/<agent>-github-app.pem
chmod 600 /srv/<agent>/env/<agent>-github-app.pem
```

`chmod 700` on the env directory blocks traversal by uid 10000 even if the key file itself is owned correctly. Preserve these permissions on every deploy; do not just fix them interactively once.

## Stable internal API key when multiple processes share HERMES_HOME

If you run both gateway and dashboard containers sharing the same `HERMES_HOME`, do not let each process mint a random `HERMES_INTERNAL_API_KEY`. They can race/stomp generated `.env` and the health probe starts failing with "invalid API key".

Deploy scripts should append a stable key to the manual env file if missing:

```bash
if ! grep -Eq '^HERMES_INTERNAL_API_KEY=.+' "$env_file"; then
  printf 'HERMES_INTERNAL_API_KEY=%s\n' "$(openssl rand -hex 32)" >> "$env_file"
fi
```

The wrapper should pass the same key to the gateway child and readiness probe.

## Forwarding the real Hermes dashboard securely

`hermes dashboard` is the real dashboard. Do not fake this with a custom log page when the user asks for the Hermes dashboard.

Inside the Docker image, the wrapper Dockerfile may have an ENTRYPOINT like `python -m hermes_<agent>.start`. A compose dashboard sidecar must override the entrypoint, not just `command`, otherwise it starts another gateway while pretending to be dashboard.

Pattern:

```yaml
hermes-dashboard:
  image: pathway/hermes-<agent>:local
  restart: unless-stopped
  depends_on:
    - hermes-<agent>
  env_file:
    - path: ${AGENT_ENV_FILE:-/srv/<agent>/env/<agent>.env}
      required: true
  environment:
    HERMES_HOME: /var/data/hermes
    HERMES_TERMINAL_BACKEND: local
    TERMINAL_ENV: local
  volumes:
    - ${AGENT_DATA_DIR:-/srv/<agent>/data/hermes}:/var/data/hermes
    - ${AGENT_WORKSPACE_DIR:-/srv/<agent>/workspace}:/workspace
    - ${AGENT_ENV_DIR:-/srv/<agent>/env}:/run/<agent>-env:ro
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
    - "127.0.0.1:${AGENT_DASHBOARD_HOST_PORT:-9119}:9119"
```

Why `--insecure` is acceptable here: Hermes refuses non-loopback binds without dashboard auth. Docker needs the process to bind `0.0.0.0` inside the container, but Docker publishes it only on VM localhost (`127.0.0.1:9119`). This keeps it off the public internet while allowing SSH tunneling.

Local viewing command:

```bash
ssh -N -L 9120:127.0.0.1:9119 \
  -i ~/.ssh/id_exe \
  -o IdentitiesOnly=yes \
  exedev@hermes-patrick.exe.xyz
```

Then open `http://localhost:9120`. If `9120` is busy, change only the local side: `-L 9121:127.0.0.1:9119`.

Security verification:

```bash
ss -ltnp | grep 9119
# expect 127.0.0.1:9119, not 0.0.0.0:9119

docker ps --format 'table {{.Names}}\t{{.Ports}}' | grep dashboard
# expect 127.0.0.1:9119->9119/tcp

curl -I http://127.0.0.1:9119/
# from VM: works

curl -I http://hermes-patrick.exe.xyz:9119/
# from public network: connection fails
```

## Kanban shape for Patrick coding

Use Patrick as Slack-facing orchestrator and spawn worker profiles for parallel code work. Do not ask one Patrick session to edit several branches in the same checkout.

Recommended roles:

- `patrick` / `patrick-orchestrator`: receives Slack prompt, decomposes, creates cards.
- `patrick-coder-1`, `patrick-coder-2`, `patrick-coder-3`: implement cards in separate worktrees/branches.
- `patrick-reviewer`: optional fan-in reviewer card depending on implementation cards.

Parallelism requires multiple worker profiles. Multiple cards assigned to one profile are effectively queued/serialized. For code cards, use a git worktree per card and a PR per branch. Code-changing workers should usually block with `review-required: ...` and include PR URL + validation notes rather than silently completing.
