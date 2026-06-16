# Patty business tool catalog and dashboard triage

Use this when a per-business Patty VM appears to have broken MCP tools or a missing dashboard after a manual deploy.

## Dashboard triage

Check these separately; do not treat one as proof of the others:

1. Patty wrapper health: `curl -fsS http://127.0.0.1:8080/health` and `/ready`.
2. Direct Hermes/API port: usually host `127.0.0.1:8000` mapped to container `8765`.
3. Hermes dashboard: `curl -fsS http://127.0.0.1:9119/api/dashboard/plugins`.
4. exe.dev private share: `ssh exe.dev share show <vm-name>` should report `Port: 9119`, not `8000`, for dashboard access.

If the dashboard is missing but Patty is healthy, start/restore the `hermes-dashboard` sidecar and repoint the share:

```bash
ssh exe.dev share port <vm-name> 9119
```

Then verify an unauthenticated external request redirects to `/__exe.dev/login`; that confirms the private auth wall is active.

## Tool catalog triage

Inspect exact tool evidence before declaring MCP broken:

- A dashboard transcript entry like `Tool: mcp_patty_get_sales_snapshot` with a real result is proof that the named MCP read tool worked.
- Nearby failures from `mcp_patty_mcp__database__execute_sql` are usually raw SQL generation/schema issues, not proof that named read tools are down.
- `execute_code` approval errors are Hermes sandbox approval failures, not Patty MCP failures.
- Missing `/tmp/*.json` or `/tmp/*.csv` files are local temp-file workflow failures, not MCP failures.

Useful container probe:

```bash
docker exec <patty-container> python -c 'from hermes_patty.config import service_config; from hermes_patty.patty_tools import create_patty_tools; tools=create_patty_tools(service_config()); print("tool_count", len(tools)); [print(n, n in tools) for n in ["get_sales_snapshot","get_top_items","get_purchase_summary","run_sql_query","mcp__database__execute_sql"]]'
```

Expected examples:

- Normal/default Burger-style catalog: many tools, `get_sales_snapshot=True`, `run_sql_query=False`.
- Single-SQL E+ROSE-style experiment: `tool_count 1`, `run_sql_query=True`, named read tools false.

## Catalog rollout pitfall

Keep minimal/single-SQL experiments per business. Do not change the global Patty default unless the intent is to remove normal read tools from every business VM. A per-business flag is safer than replacing the default catalog globally.
