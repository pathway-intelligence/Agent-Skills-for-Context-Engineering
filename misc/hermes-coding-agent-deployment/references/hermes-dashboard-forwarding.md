# Forwarding the real Hermes dashboard for a Dockerized coding agent

Use this when a deployed Hermes-backed agent runs in Docker and the user wants to see the actual `hermes dashboard` UI locally.

## Goal

Run the real Hermes dashboard on the VM, bind it only to VM localhost, and reach it via SSH tunnel:

```bash
ssh -N -L 9119:127.0.0.1:9119 \
  -i ~/.ssh/id_exe \
  -o IdentitiesOnly=yes \
  exedev@<agent-host>
```

Then open:

```text
http://localhost:9119/
```

## Compose pattern

Add a separate dashboard service using the same image and shared state volume:

```yaml
services:
  agent:
    image: your-agent:local
    ports:
      - "127.0.0.1:8081:8080"
    volumes:
      - /srv/agent/data/hermes:/var/data/hermes
      - /srv/agent/workspace:/workspace

  hermes-dashboard:
    image: your-agent:local
    depends_on:
      - agent
    env_file:
      - path: /srv/agent/env/agent.env
        required: true
    environment:
      HERMES_HOME: /var/data/hermes
      HERMES_TERMINAL_BACKEND: local
      TERMINAL_ENV: local
    volumes:
      - /srv/agent/data/hermes:/var/data/hermes
      - /srv/agent/workspace:/workspace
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
      - "127.0.0.1:9119:9119"
```

Why `--insecure` is acceptable here: Docker binds the published port to `127.0.0.1` on the VM, not `0.0.0.0`; access requires SSH tunneling. Do not combine `--insecure` with a public port mapping.

## Pitfalls caught in practice

- `command:` alone may not override an image `ENTRYPOINT`. If logs show the dashboard service starting the gateway banner, add `entrypoint: []`.
- The dashboard refuses non-loopback binds without auth unless `--insecure` is supplied.
- If the dashboard and gateway share `HERMES_HOME`, pin a stable `HERMES_INTERNAL_API_KEY` in the env file before starting both containers. Otherwise one process can write a new random key to `$HERMES_HOME/.env` and the other process/readiness probe starts failing with `Invalid API key`.
- Keep it on root `/` for the tunneled port. The dashboard HTML references root assets such as `/assets/...`; path-mounting it under `/dashboard` needs reverse-proxy asset rewriting and should be avoided unless tested.
- Do not substitute a custom log/status page when the user asked for the actual `hermes dashboard` UI.

## Verification

On the VM:

```bash
docker compose -p <project> ps
curl -sS http://127.0.0.1:8081/ready
curl -sS -o /tmp/hermes_dashboard.html -w "%{http_code}\n" http://127.0.0.1:9119/
head -c 300 /tmp/hermes_dashboard.html
```

Expected:

- main agent readiness returns healthy JSON
- dashboard curl returns `200`
- HTML contains `Hermes Agent - Dashboard`

From local machine, start the SSH tunnel and open `http://localhost:9119/`.
