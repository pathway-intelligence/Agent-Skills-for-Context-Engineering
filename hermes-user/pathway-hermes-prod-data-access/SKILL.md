---
name: pathway-hermes-prod-data-access
description: Wire and verify Pathway Hermes agents such as Patrick for read-only prod Supabase/Postgres data access, including Doppler env discovery, RLS/role tradeoffs, and elevated read-only stopgaps.
version: 1.0.0
author: Hermes Agent
license: private
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, hermes, patrick, supabase, postgres, doppler, rls, mcp]
    related_skills: [pathway-hermes-exedev-agents, pathway-patty-hermes]
---

# Pathway Hermes Prod Data Access

## When to use

Use this skill when wiring or debugging a Pathway Hermes agent's production database access, especially Patrick/Patty Supabase/Postgres MCP tools, Doppler envs, read-only SQL, all-business access, or RLS/role questions.

This is for internal agent data access. Do not use it to justify exposing prod credentials to untrusted users or customer-facing clients.

## Core principle

Keep the two layers separate:

1. **MCP/application read-only**: SQL validation, `begin read only`, row caps, and no write tools.
2. **Database permissions/RLS**: which rows/tables the connection is allowed to see.

`begin read only` blocks writes even for an elevated connection. It does **not** make the credential least-privilege. The risk of elevated read-only mode is credential blast radius if the MCP validator has a bug, not ordinary writes through the happy-path MCP tool.

## Doppler discovery pattern

Check secret presence without printing secret values:

```bash
python3 - <<'PY'
import subprocess, json
wanted = [
  'PATTY_DATABASE_URL',
  'PATTY_DATABASE_ROLE',
  'PATTY_BUSINESS_ID',
  'PATRICK_SUPABASE_MCP_ENABLED',
  'PATRICK_SUPABASE_MCP_DATABASE_URL',
  'PATRICK_SUPABASE_MCP_DATABASE_ROLE',
  'PATRICK_SUPABASE_MCP_BUSINESS_ID',
]
res = subprocess.run(['doppler','secrets','--json','--project','patrick','--config','prd','--no-check-version'], text=True, capture_output=True, check=True)
data = json.loads(res.stdout)
for k in wanted:
    print(f'{k}: {"present" if k in data else "missing"}')
PY
```

Known Pathway layout:

- `patrick/prd` can already contain the prod Postgres connection as `PATTY_DATABASE_URL`.
- `patty/prd_vm_shared` commonly contains `PATTY_DATABASE_URL`, `PATTY_DATABASE_ROLE`, `PATTY_DATABASE_SSL`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`.
- Per-business Patty configs live under `patty/prd_prod_<business>`.

Prefer reusing `PATTY_DATABASE_URL` for Patrick unless a Patrick-specific connection is intentionally created.

## Role/RLS behavior to verify

With `set local role patty_reader`, existing RLS may make all-business queries return zero rows when no business id is set. Common policy shape:

```sql
business_id = app_auth.current_business_id()
```

Where:

```sql
current_setting('app.business_id', true)::uuid
```

So `patty_reader` without `PATTY_BUSINESS_ID` / `PATRICK_SUPABASE_MCP_BUSINESS_ID` is read-only but may see no rows.

If the connection uses an elevated role with `rolbypassrls=true` and the MCP does **not** `set local role`, read-only queries can see all businesses. Treat this as an explicit elevated read-only mode, not the default.

## Preferred durable design

Use a dedicated all-business read-only role such as `patrick_prod_reader`:

- SELECT only on an allowlist of tables/views.
- Not superuser.
- No `BYPASSRLS`.
- RLS SELECT policies allow internal all-business read, e.g. `using (true)` for that role on approved objects.

Doppler for Patrick:

```bash
doppler secrets set \
  PATRICK_SUPABASE_MCP_ENABLED=true \
  PATRICK_SUPABASE_MCP_DATABASE_ROLE=patrick_prod_reader \
  PATRICK_SUPABASE_MCP_MAX_ROWS=1000 \
  PATRICK_SUPABASE_MCP_STATEMENT_TIMEOUT_MS=45000 \
  --project patrick \
  --config prd
```

Leave `PATRICK_SUPABASE_MCP_BUSINESS_ID` unset for all-business access.

## Fast internal stopgap: elevated read-only

If the team explicitly accepts the blast-radius tradeoff, an agent may use the existing elevated `PATTY_DATABASE_URL` without `set local role` while still enforcing:

- `begin read only`
- strict SELECT/WITH SQL validation
- unsafe keyword/function blocking
- hard row caps
- no write tools

Make this mode explicit in code/env, e.g. `PATRICK_SUPABASE_MCP_ALLOW_ELEVATED_READONLY=true`, rather than silently skipping role safety.

## Verification probes

Run via Doppler without printing URLs:

```bash
doppler run --project patrick --config prd --no-check-version -- python3 - <<'PY'
import os, psycopg
from psycopg.rows import dict_row
url = os.environ['PATTY_DATABASE_URL']
with psycopg.connect(url, row_factory=dict_row) as conn:
    with conn.cursor() as cur:
        cur.execute('select current_user')
        print('current_user:', cur.fetchone()['current_user'])
        cur.execute("select rolname, rolsuper, rolbypassrls from pg_roles where rolname=current_user")
        print('role_safety:', dict(cur.fetchone()))
        cur.execute('begin read only')
        cur.execute('set local row_security = on')
        for table in ['restaurant_businesses','restaurant_locations','purchases_actual','order_actual']:
            cur.execute(f'select count(*) as n from public.{table}')
            print(table, cur.fetchone()['n'])
        for sql in [
            'create temp table mcp_readonly_probe (id int)',
            'update public.restaurant_businesses set business_id = business_id where false',
            'delete from public.restaurant_businesses where false',
        ]:
            try:
                cur.execute(sql)
                print(sql.split()[0], 'UNEXPECTEDLY_SUCCEEDED')
            except Exception as exc:
                print(sql.split()[0], type(exc).__name__, str(exc).split('\n')[0])
                conn.rollback(); cur.execute('begin read only')
        cur.execute('rollback')
PY
```

If testing `set local role patty_reader`, also check visible row counts. Zero rows usually means RLS requires `app.business_id`.

## Pitfalls

- Do not answer all-business/read-only questions from theory. Probe the live Doppler connection, role flags, RLS policies, and read-only transaction behavior.
- Do not print DB URLs, service keys, or full Doppler secret values.
- Do not claim `begin read only` is equivalent to least-privilege credentials.
- Do not silently switch to elevated read-only mode. Require explicit env/config and explain the blast-radius tradeoff.
