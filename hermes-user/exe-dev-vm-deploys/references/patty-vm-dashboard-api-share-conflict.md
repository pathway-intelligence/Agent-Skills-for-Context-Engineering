# Patty VM dashboard/API share conflict

Session-derived pitfall for per-business Patty exe.dev VMs.

## Symptom

Mobile Patty starts returning HTTP 405 after the VM dashboard is made visible at the business exe.dev URL.

Typical chain:

1. The per-business VM has Hermes API on host port `8000`.
2. Mobile `/api/patty/mobile/chat` routes direct Hermes requests through the exe.dev URL from `PATTY_HERMES_DIRECT_URLS`.
3. Someone runs `ssh exe.dev share port <vm> 9119` so the same root URL shows the Hermes dashboard.
4. Mobile now POSTs Hermes API paths such as `/v1/runs/...` to the dashboard server, not the API server.
5. Dashboard returns 405 Method Not Allowed.

## Rule

Do not repoint a mobile-routed Patty business VM's primary exe.dev share from API port `8000` to dashboard port `9119` unless pathway-web is updated to use a separate API URL.

The single root URL cannot simultaneously be:

- the mobile direct-Hermes API endpoint on `8000`, and
- the dashboard endpoint on `9119`.

## Immediate fix

Restore chat by pointing the share back to API:

```bash
ssh exe.dev share port hermes-patty-pattys-burger-joint 8000
ssh exe.dev share show hermes-patty-pattys-burger-joint
```

Expected share evidence:

- `Port: 8000`
- `Mode: Private`

## Dashboard fix pattern

If the dashboard is also needed, use a separate exposure pattern instead of stealing the API URL. Options:

- provision/use a distinct dashboard hostname/share if exe.dev supports it,
- expose dashboard through Agent Fleet/local dashboard metadata rather than the mobile API URL,
- or add separate pathway-web envs for API URL vs dashboard URL so mobile continues using port `8000`.

## Verification

On the VM:

```bash
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:8000/v1/capabilities -H "Authorization: Bearer $API_SERVER_KEY"
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

External share check:

```bash
ssh exe.dev share show <vm>
```

If share shows `Port: 9119` and mobile uses that same hostname as `PATTY_HERMES_DIRECT_URLS`, expect mobile chat API calls to fail with 405.
