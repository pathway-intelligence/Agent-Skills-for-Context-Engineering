# Patty business tool catalog and dashboard repair notes

Use this when a per-business Patty VM has the wrong read-tool catalog or the Agent Fleet dashboard disappears after a deploy.

## Tool catalog verification

Inside the VM, verify the live catalog in the container rather than inferring from prompts or old logs:

```bash
docker exec <business>-hermes-patty-1 python -c '
from hermes_patty.config import service_config
from hermes_patty.patty_tools import create_patty_tools
tools = create_patty_tools(service_config())
print("tool_count", len(tools))
for name in ["get_sales_snapshot", "get_top_items", "get_purchase_summary", "mcp__database__execute_sql", "run_sql_query"]:
    print(name, name in tools)
'
```

Expected patterns:

- Normal/default Burger-style catalog: many tools; `get_sales_snapshot=True`; `run_sql_query=False`.
- Single-SQL E+ROSE-style catalog: `tool_count 1`; `run_sql_query=True`; named sales/purchase/labor tools are absent.

A successful dashboard tool card can show a real MCP success even when nearby container logs include other failed attempts. Separate the specific tool result from adjacent failed SQL/temp-file/execute_code calls.

## Per-business minimal catalog switch

A safe pattern is:

- Keep default `PATTY_TOOL_GROUPS` as the full normal catalog.
- Add a per-business env/registry flag such as `PATTY_MINIMAL_TOOL_CATALOG=true`.
- In config, when that flag is true, set `patty_tool_groups=[]` so only compatibility tools such as `run_sql_query` are exposed.
- Pass that flag through the Hermes MCP server env.

Do not make the single-SQL catalog global unless every business is meant to lose named read tools.

## Dashboard disappearance repair

Symptoms:

- `ssh exe.dev share show <vm>` reports `Port: 8000` when the user expects the dashboard.
- `curl http://127.0.0.1:9119/api/dashboard/plugins` fails.
- `docker ps` shows only `<business>-hermes-patty-1`, no `hermes-dashboard` sidecar.

Repair:

1. Start/add a `hermes-dashboard` compose service using the same image and volumes as `hermes-patty`.
2. Bind `0.0.0.0:9119->9119` but keep exe.dev share private.
3. Point the root share at the dashboard when dashboard access is the priority:

```bash
ssh exe.dev share port <vm-name> 9119
```

4. Verify:

```bash
curl -fsS http://127.0.0.1:9119/api/dashboard/plugins
ssh exe.dev share show <vm-name>   # Port: 9119, Mode: Private
curl -I https://<vm-name>.exe.xyz/ # unauthenticated 307 to /__exe.dev/login
```

## Important tradeoff

The exe.dev root share has one active port. If mobile/direct-Hermes routing uses `https://<vm>.exe.xyz/` to reach the API server, it usually needs port `8000`. If the dashboard is served at root, it needs `9119`. Before switching the share port, decide whether the root URL should serve mobile API traffic or dashboard traffic, or provide a separate routing strategy.
