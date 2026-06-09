# exe.dev Hermes wrapper stop/restart diagnostics

Use this when a standalone exe.dev Hermes wrapper such as `hermes-patricia` or `hermes-patrick` appears to have stopped, disappeared from Slack, or lost its dashboard.

## Goal

Separate a real crash/VM failure from an intentional redeploy. Do not assume "stopped" means OOM, outage, or broken Slack. First prove what sent SIGTERM.

## Fast triage

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o BatchMode=yes exedev@<agent>.exe.xyz '
  hostname
  date
  uptime -s
  docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
  curl -fsS http://127.0.0.1:<health-port>/health || true
  curl -fsS http://127.0.0.1:<health-port>/ready || true
'
```

Expected Patrick ports:
- health wrapper: `127.0.0.1:8081`
- dashboard: `127.0.0.1:9119`
- internal Hermes API server: `127.0.0.1:8765` inside the gateway container

## Determine why it stopped

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o BatchMode=yes exedev@<agent>.exe.xyz '
  echo "--- docker containers all ---"
  docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.CreatedAt}}"

  echo "--- docker events recent ---"
  docker events --since 8h --until 0s \
    --filter container=hermes-<agent>-hermes-<agent>-1 \
    --filter container=hermes-<agent>-hermes-dashboard-1 \
    --format "{{.Time}} {{.Type}} {{.Action}} {{.Actor.Attributes.name}} {{.Actor.Attributes.exitCode}}" \
    2>/dev/null | tail -80

  echo "--- env/deploy mtimes ---"
  stat /srv/<agent>/env/<agent>.env 2>/dev/null || true
  stat -c "%y %n" /srv/<agent>/deploy-checkouts/<agent>/hermes-<agent>/deploy/exe-dev/deploy-<agent>.sh 2>/dev/null || true

  echo "--- gateway logs around stop ---"
  docker exec hermes-<agent>-hermes-<agent>-1 sh -lc \
    "tail -240 /var/data/hermes/logs/gateway.log 2>/dev/null" || true
'
```

Interpretation:
- `kill -> stop -> die -> destroy -> create -> start` clustered together usually means `docker compose down` / redeploy, not a spontaneous crash.
- Gateway log lines like `Received SIGTERM — initiating shutdown` with fast clean adapter disconnects mean the service was asked to stop cleanly.
- VM `uptime -s` unchanged across the incident rules out a host reboot.
- `/srv/<agent>/env/<agent>.env` or deploy script mtimes immediately before container kill point to config edit/redeploy.
- Repeated local API warnings such as invalid API key probes can be noise; do not blame them unless they correlate with the fatal event.

## Prove current recovery

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o BatchMode=yes exedev@<agent>.exe.xyz '
  docker inspect hermes-<agent>-hermes-<agent>-1 hermes-<agent>-hermes-dashboard-1 \
    --format "{{.Name}} status={{.State.Status}} started={{.State.StartedAt}} exit={{.State.ExitCode}} restart={{.HostConfig.RestartPolicy.Name}}"
  docker exec hermes-<agent>-hermes-<agent>-1 hermes status
'
```

Report compactly:
- whether the VM rebooted
- whether containers crashed or were redeployed
- exact UTC stop/restart window
- current health/ready state
- whether Slack Socket Mode reconnected

## Common root cause

The wrapper deploy script intentionally restarts containers:

```bash
docker compose -p hermes-<agent> down --remove-orphans
docker compose -p hermes-<agent> build hermes-<agent>
docker compose -p hermes-<agent> up -d --remove-orphans hermes-<agent> hermes-dashboard
```

So if docker events and logs line up with a deploy script run, say plainly: it stopped because deploy killed and recreated the containers. Don’t dress it up as a mysterious outage. The kitchen was shut down for service, not burned down.
