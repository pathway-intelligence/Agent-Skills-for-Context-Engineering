# Patty per-business normal vs minimal tool deploys

Use this when moving Patty read-tool catalog changes between per-business exe.dev VMs, especially when one business should keep the normal/default named read tools and another should test a reduced single-SQL catalog.

## Pattern

1. Scope the deploy to the business the user asked for first.
   - If the user says "Burger first" or similar, do not continue deploying the other VM in the same pass.
   - Park cross-business changes as a patch/stash before rebuilding the requested VM.

2. Preserve experimental/minimal-tool changes before reverting normal business behavior.
   - Save both a git stash and a plain patch when practical:
     - `git stash push -u -m "patty-erose-single-sql-read-tools" -- <relevant paths>`
     - `git diff -- <relevant paths> > .local-patches/patty-erose-single-sql-read-tools.patch`
   - Include modified skills, `compat_tools.py`, `patty_tools.py`, `start.py`, `config.py`, tests, `businesses.yaml`, and deploy script changes if they are part of the tool-catalog experiment.

3. For the normal/default business, deploy code where:
   - `compat_tools.py` still exposes the legacy/named read tools such as `get_sales_snapshot`, `get_top_items`, `get_purchase_summary`, `search_skus`, labor helpers, and `mcp__database__execute_sql`.
   - The soul prompt still says to use Patty MCP tools / named Patty tools, not "one custom business-data read tool".
   - No `PATTY_MINIMAL_TOOL_CATALOG` env exists in that business env.

4. Verify the actual runtime catalog from inside the container, not just repo text or health checks:

```bash
ssh exedev@<vm> "docker exec <container> python -c 'from hermes_patty.config import service_config; from hermes_patty.patty_tools import create_patty_tools; cfg=service_config(); tools=create_patty_tools(cfg); print(\"tool_count\", len(tools)); [print(n, n in tools) for n in [\"get_sales_snapshot\",\"get_top_items\",\"get_purchase_summary\",\"search_skus\",\"get_labor_by_department\",\"mcp__database__execute_sql\",\"run_sql_query\"]]'"
```

Expected normal/default business result:

- `get_sales_snapshot True`
- `get_top_items True`
- `get_purchase_summary True`
- `search_skus True`
- `get_labor_by_department True`
- `mcp__database__execute_sql True`
- `run_sql_query False`

Expected minimal/single-SQL test business result is the inverse for the read catalog: `run_sql_query True` and old named read tools absent, if that experiment is intentionally applied.

## Pitfalls

- Health/ready being green does not prove the tool catalog is correct. Verify tool names inside the container.
- Repo text being correct does not prove the running image is correct. Rebuild/restart the business container and verify inside it.
- A failed readiness probe after reverting can be an API-key split, not a tool-catalog failure. If `/v1/capabilities` rejects the wrapper probe, align `HERMES_INTERNAL_API_KEY` with `API_SERVER_KEY` in the business env, backup first, then restart.
- Do not keep deploying the second VM after the user narrows scope. Stop, stash/patch the remaining changes, and finish the requested business first.
