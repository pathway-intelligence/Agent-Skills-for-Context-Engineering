---
name: patty-runtime-tool-surface
description: Use when designing, reducing, verifying, or deploying Patty's MCP/runtime tool surface, especially moving read workflows from many bespoke tools into skills backed by one scoped SQL tool.
version: 1.0.0
metadata:
  hermes:
    tags: [patty, pathway, mcp, tools, skills, sql, runtime, deployment]
    related_skills: [exe-dev-vm-deploys, patty-sales-data, patty-purchase-data]
---

# Patty Runtime Tool Surface

## When To Use

Use this skill when changing or reviewing Patty's runtime/MCP tool catalog:

- Reducing many domain read tools into skills
- Adding or removing Patty MCP tools
- Deciding whether a capability belongs in a tool or a skill
- Verifying Patty's generated Hermes config and MCP include list
- Smoke-testing a Patty business deployment after tool-surface changes

## Core Architecture Rule

Keep Patty's default business-data read surface tiny.

Default business-data read architecture:

- Expose one scoped read-only SQL tool: `run_sql_query`.
- Move domain workflows into rich class-level skills.
- Use Bash/Read/code_execution only for local file/report prep and transformation; they do not contain Supabase/business DB credentials.
- Do not keep old domain readers around as convenience tools. If a workflow is a read/report/query over existing business data, improve the skill, not the tool list.

## Minimum Default Tool Surface

For business-data reads, default Patty should load:

```text
['run_sql_query']
```

The generated config should include only:

```yaml
mcp_servers:
  patty:
    tools:
      include:
        - run_sql_query
```

The default `PATTY_TOOL_GROUPS` should be empty unless a deployment explicitly opts into extra action tools.

## What Belongs In Skills

Put these workflows in skills using `run_sql_query`:

- Sales/POS/forecasts: `patty-sales-data`
- Purchases/invoices/vendors/SKUs: `patty-purchase-data`
- Labor: `patty-labor-data`
- Recipes/SKUs/inventory: recipe/SKU/inventory data skill
- Scheduled reports/report QA: report data skill
- PDF rendering instructions: `patty-pdf-reports`

Skills should include:

- Trigger conditions
- Safety/scope rules
- Schema discovery queries
- Proven query patterns
- Answer format and caveats

## What Belongs In Tools

Add a bespoke MCP tool only when the capability needs one of these:

- Mutation or external side effect
- Explicit approval/confirmation enforcement
- Non-SQL storage or vendor system access
- Credential handling
- Browser/vendor automation
- Runtime behavior that cannot safely be encoded as skill instructions

## Required `run_sql_query` Guardrails

Preserve these guardrails:

- Only `SELECT` or `WITH`
- One SQL statement only
- Block write/DDL/admin/function patterns
- Read-only transaction
- Reader role switch, e.g. `patty_reader`
- RLS enabled
- `app.business_id` set from deployment state, not user input
- Statement timeout
- Hard row limits
- Refuse unsafe DB roles such as superuser or bypass-RLS roles

## Verification Checklist

Local:

```bash
uv run --with pyyaml python -m unittest hermes-patty/tests/test_service.py
```

Tool catalog probe:

```python
from hermes_patty.config import service_config
from hermes_patty.patty_tools import create_patty_tools
config = service_config(require_patty_scope=False)
print(config.patty_tool_groups)
print(list(create_patty_tools(config).keys()))
```

Expected default:

```text
[]
['run_sql_query']
```

Business smoke test:

- Deploy to one safe Patty business first.
- Verify `/health` and `/ready` are both green.
- Verify generated `config.yaml` includes only `run_sql_query` for Patty.
- Verify container-side `create_patty_tools(config)` returns only `run_sql_query`.
- Exercise `run_sql_query` with a harmless scoped query such as `select current_setting('app.business_id', true) as business_id` and verify it returns the deployed business id.

## Pitfalls

- Do not confuse skills with tools. Skills are the recipe; `run_sql_query` is the stove.
- Do not remove all read capability. Patty still needs one safe substrate to fetch business facts.
- Do not leave aliases like `mcp__database__execute_sql` exposed if the goal is a single read tool; migrate skills to name `run_sql_query`.
- Do not rely on generated config alone. Verify inside the running container after deployment.
- If `/ready` is `http_401`, check that `HERMES_INTERNAL_API_KEY` falls back to `API_SERVER_KEY` when only the latter is configured for a business.
- On exe.dev smoke deploys, verify sidecars. A targeted `docker compose up -d --remove-orphans hermes-patty` can remove dashboard/router sidecars if they are not included in the compose target.

## References

- `exe-dev-vm-deploys/references/patty-single-sql-tool-burger-joint-smoke.md` documents the Patty's Burger Joint smoke test pattern and exact runtime checks.
