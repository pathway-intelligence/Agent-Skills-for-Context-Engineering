# Patrick Hermes Dashboard via exe.dev Agent Fleet

Use this reference when the user wants Patrick's Hermes dashboard visible through Agent Fleet / the VM's exe.dev HTTPS page, not merely through an SSH tunnel.

## Pattern

There are two separate layers:

1. Container bind/publish:
   - Hermes dashboard process listens inside the container on `0.0.0.0:9119`.
   - Docker must publish it to a non-loopback VM address if fleet infrastructure needs to reach it:
     `0.0.0.0:9119->9119/tcp`.
   - Loopback publish (`127.0.0.1:9119`) is tunnel-only.

2. exe.dev HTTPS proxy / Agent Fleet root:
   - The VM root URL does not automatically switch to the dashboard port just because Docker publishes it.
   - Run:
     `ssh exe.dev share port hermes-patrick 9119`
   - Expected output: `https://hermes-patrick.exe.xyz/ now points to port 9119 (private).`

## Verification

On the VM:

```bash
cd /srv/patrick/deploy-checkouts/patrick/hermes-patrick/deploy/exe-dev
docker compose -p hermes-patrick ps
ss -ltnp | grep -E ':(9119|8081)\b'
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
curl -fsS http://127.0.0.1:8081/health
curl -fsS http://127.0.0.1:8081/ready
```

From local/outside:

```bash
curl -I https://hermes-patrick.exe.xyz/
```

A `307` redirect to `/__exe.dev/login?...` is expected for private fleet access. Do not mark this as a failure; it proves exe.dev auth is in front. After login, useful paths are:

- `https://hermes-patrick.exe.xyz/`
- `https://hermes-patrick.exe.xyz/patrick`
- `https://hermes-patrick.exe.xyz/kanban`

## Safety

Hermes dashboard may be started with `--insecure`. That is acceptable only when exe.dev / Agent Fleet auth remains in front. Do not run `share set-public` for the dashboard unless a separate auth layer has been deliberately added.

## Pitfall

If `https://<vm>.exe.xyz/` still shows the old app or health endpoint after Docker shows `0.0.0.0:9119`, the missing step is almost always `ssh exe.dev share port <vm> 9119`.
