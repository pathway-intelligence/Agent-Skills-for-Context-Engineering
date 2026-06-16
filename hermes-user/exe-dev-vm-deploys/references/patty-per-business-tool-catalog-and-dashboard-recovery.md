# Patty per-business tool catalog changes and dashboard recovery

Use this when moving Patty read-tool experiments between per-business exe.dev VMs, or when a Patty business dashboard disappears after a deploy.

## Per-business read-tool changes

- Keep Burger / production-smoke businesses on the normal/default Patty catalog unless the user explicitly asks otherwise.
- Put minimal/single-SQL experiments behind a per-business env/registry switch such as `PATTY_MINIMAL_TOOL_CATALOG=true`; do not make the reduced catalog global.
- Save experimental catalog changes before switching targets:
  - `git stash push -u -m "patty-erose-single-sql-read-tools" -- <changed files and untracked skill dirs>`
  - Also write a plain patch under `.local-patches/` when useful so the change is visible without knowing the stash name.
- Deploy only the target VM. Do not redeploy Burger while moving an experiment to E+ROSE, and vice versa.

## Verification pattern

A green `/health` and `/ready` is not enough. Verify the actual in-container catalog:

```bash
ssh exedev@<vm>.exe.xyz "docker exec <container> python -c '
from hermes_patty.config import service_config
from hermes_patty.patty_tools import create_patty_tools
tools=create_patty_tools(service_config())
print("tool_count", len(tools))
for n in ["get_sales_snapshot", "get_top_items", "get_purchase_summary", "run_sql_query", "mcp__database__execute_sql"]:
    print(n, n in tools)
'"
```

Expected Burger/normal result: many tools (about 70+), named reads like `get_sales_snapshot=True`, and `run_sql_query=False`.
Expected minimal/single-SQL result: `tool_count 1`, `run_sql_query=True`, named reads false.

When asked whether Patty successfully used MCP tools recently, inspect logs for successful calls, not just catalog availability:

```bash
docker logs <container> --since 45m 2>&1 | grep -E 'mcp_patty_|Tool .*returned|tool_executor|Auto-repaired tool name'
```

If logs only show SQL timeouts, missing temp files, wrong-table errors, or blocked `execute_code`, report that the catalog was available but the interaction did not cleanly succeed. Do not call that a successful MCP use just because tools existed.

## Dashboard recovery after Patty business deploys

Symptom: user cannot see dashboard, `curl 127.0.0.1:9119/api/dashboard/plugins` fails, `ssh exe.dev share show <vm>` points at port `8000`, and only the `hermes-patty` container is running.

Fix:

1. Ensure compose includes a `hermes-dashboard` sidecar using the same Patty image, `HERMES_HOME`, env file, and workspace volumes as `hermes-patty`.
2. Bring it up with the business compose project:
   `PATTY_DEPLOYMENT=<slug> docker compose -p <slug> up -d hermes-dashboard`
3. Verify VM-local dashboard:
   `curl -fsS http://127.0.0.1:9119/api/dashboard/plugins`
4. Point exe.dev private share at dashboard port:
   `ssh exe.dev share port <vm-name> 9119`
5. Verify:
   - `ssh exe.dev share show <vm-name>` shows `Port: 9119`, `Mode: Private`
   - `curl -I https://<vm-name>.exe.xyz/` returns a 307 to `/__exe.dev/login`
   - `docker ps` shows `hermes-dashboard` with `0.0.0.0:9119->9119/tcp`

Pitfall: deploy scripts using `docker compose up -d --remove-orphans hermes-patty` will remove the dashboard sidecar. Patch future deploys to start both `hermes-patty hermes-dashboard`.