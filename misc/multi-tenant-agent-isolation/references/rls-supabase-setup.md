# Postgres Row-Level Security for Tenant Isolation (Supabase)

RLS is the layer that makes cross-tenant access PHYSICALLY impossible — Postgres
itself filters rows on a value your app set from a verified identity, so even a
buggy query (`SELECT * FROM purchases_actual` with no WHERE) returns only the
current tenant's rows.

## Pattern

1. Enable RLS and add a policy on every multi-tenant table:

```sql
ALTER TABLE purchases_actual ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON purchases_actual
  USING      (business_id = current_setting('app.business_id')::uuid)
  WITH CHECK (business_id = current_setting('app.business_id')::uuid);
```

`USING` filters reads; `WITH CHECK` blocks inserting/updating a row into another
tenant. Apply to EVERY table holding tenant data (sales, recipes, labor,
purchases_actual, etc.).

2. At the start of each request's transaction, set the tenant from the
   server-derived (authenticated) id — NEVER from a caller-supplied param:

```sql
SET LOCAL app.business_id = '<server-derived-uuid>';
```

`SET LOCAL` scopes it to the current transaction, so it can't bleed across
pooled connections / concurrent requests.

## THE caveat that defeats everything: service-role bypasses RLS

Supabase `SERVICE_ROLE_KEY` (and any Postgres superuser / BYPASSRLS role) is NOT
subject to RLS. If the agent connects with the service-role key, the policies
above do NOTHING. This is the single most common reason "we have RLS" still leaks.

Options, best first:
- **Run user-facing queries under an authenticated role / per-request JWT** so
  RLS applies. Reserve service-role for genuine admin/back-office jobs.
- **If you must stay on service-role**: RLS won't help; instead funnel ALL
  tenant queries through ONE data-access module that injects
  `WHERE business_id = <ContextVar>` and make the raw Supabase/PG client
  unreachable from tool code. Weaker (one forgotten filter = leak), but a real
  boundary if the raw client is genuinely unreachable.

## Assessment queries (read-only, run before changing anything)

Which tables have RLS on:
```sql
SELECT schemaname, tablename, rowsecurity
FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename;
```

Existing policies:
```sql
SELECT schemaname, tablename, policyname, qual
FROM pg_policies WHERE schemaname = 'public';
```

Then confirm which role/key the service actually connects as (grep for
SERVICE_ROLE_KEY in the service config/env) — that determines whether RLS is
even in effect.
