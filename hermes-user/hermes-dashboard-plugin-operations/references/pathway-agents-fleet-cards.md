# Pathway Agents fleet card URL and data source notes

Use this when an agent/VM dashboard is reachable but the local Pathway Agents tab (`http://127.0.0.1:9119/pathway-agents`) does not show it, opens the wrong path, or reports a misleading status.

## Data source

The local Pathway Agents plugin loads cards from:

```text
~/.hermes/plugins/pathway-agents/agents.json
```

That is local dashboard state. Exposing a remote VM dashboard through exe.dev does not automatically add a card to this file.

## Card convention for Hermes dashboards behind exe.dev

Use explicit dashboard URLs:

```json
{
  "id": "patty-burger-joint",
  "name": "Patty's Burger Joint",
  "kind": "Business agent",
  "env": "prod",
  "dashboard_url": "https://hermes-patty-pattys-burger-joint.exe.xyz/dashboard",
  "health_url": "https://hermes-patty-pattys-burger-joint.exe.xyz/api/dashboard/plugins",
  "service_url": "https://hermes-patty-pattys-burger-joint.exe.xyz/dashboard",
  "remote_dashboard": "hermes-patty-pattys-burger-joint.exe.xyz:9119",
  "tags": ["business", "exe.dev", "dashboard", "fleet"]
}
```

Root (`https://<vm>.exe.xyz/`) may work after `ssh exe.dev share port <vm> 9119`, but `/dashboard` is the operator-facing route and avoids confusion with service/app root.

## Verification

Extract a dashboard session token from local dashboard root and call the plugin API:

```bash
TOKEN=$(python3 - <<'PY'
import re, urllib.request
html = urllib.request.urlopen('http://127.0.0.1:9119/').read().decode()
for pat in [r'__HERMES_SESSION_TOKEN__="([^"]+)"', r'"sessionToken":"([^"]+)"']:
    m = re.search(pat, html)
    if m:
        print(m.group(1)); break
PY
)
curl -fsS -H "X-Hermes-Session-Token: $TOKEN" \
  http://127.0.0.1:9119/api/plugins/pathway-agents/agents
```

A remote exe.dev-auth-gated dashboard health probe may show HTTP 401/307 externally and still be considered alive. For dashboard service proof, also verify from inside the VM:

```bash
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
```

## Pitfalls

- Seeing `/health` green on a VM does not mean the local Pathway Agents tab knows about it. Add/update `agents.json`.
- If the card says connected but opens 404, inspect `dashboard_url`; use `/dashboard` for Hermes dashboards.
- `127.0.0.1:9119/pathway-agents` is the local Hermes dashboard plugin, not the remote Patty or Patrick dashboard. Remote cards are links inside that local plugin.
- Browser caching can keep an old card URL. After editing `agents.json`, hard refresh the Pathway Agents tab.
