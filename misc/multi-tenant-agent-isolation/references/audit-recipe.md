# Read-Only Isolation Audit Recipe (Supabase/Postgres + agent)

Run this BEFORE proposing any fix. Establishes the actual posture instead of
guessing. All probes are read-only. Pathway DB access pattern: connection string
is `PATTY_DATABASE_URL` in
`/Users/akash/Desktop/pathway/pathway-web/patty-agent-service/.env.local`.
Connect via: `cd` there, `set -a; source .env.local; set +a; psql "$PATTY_DATABASE_URL" -tAc "<sql>"`
(psql at /opt/homebrew/bin/psql; read_file is BLOCKED on .env.local — use the
source pattern, never read_file).

## 1. Which role does the agent connect as, and does it bypass RLS?

```sql
select current_user, session_user;
select rolname, rolsuper, rolbypassrls, rolcanlogin
from pg_roles where rolname = current_user;
```

THE GOTCHA: a role can have `rolsuper = f` (not a superuser) yet `rolbypassrls = t`,
and BYPASSRLS alone is enough to skip every policy. Don't only check rolsuper.
Pathway observed: `postgres | f | t` — bypassed all policies despite not being superuser.

## 2. Is RLS enabled (and forced) on the multi-tenant tables?

```sql
select relname, relrowsecurity, relforcerowsecurity
from pg_class
where relname in ('recipes','order_actual','purchases_actual',
                  'restaurant_locations','user_restaurants',
                  'sms_conversations','browser_sessions')
  and relkind='r' order by relname;
```

`relrowsecurity=t` = RLS enabled. `relforcerowsecurity=f` = NOT forced, so the
table owner / bypass roles still skip it. Both being true is strongest.

## 3. What policies already exist? (the fix may be pre-built)

```sql
select tablename, count(*) from pg_policies
where tablename in ('recipes','purchases_actual','order_actual')
group by tablename order by tablename;

select tablename, policyname, roles, qual
from pg_policies where tablename in ('recipes','purchases_actual') limit 12;
```

Look for dedicated low-priv reader roles (e.g. `patty_reader`, `anon`) and a
tenant-resolver helper:

```sql
select rolname, rolsuper, rolbypassrls, rolcanlogin
from pg_roles where rolname in ('patty_reader','anon','authenticated');

select proname, prosrc from pg_proc p
join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'app_auth';
```

Pathway already had `patty_reader` (rolbypassrls=f) + `app_auth.current_business_id()`
that resolves tenant from EITHER a per-connection role name `patty_reader_<32hex>`
OR `auth.jwt()->>'business_id'`. Scaffold built; agent just wasn't using it.

## 4. PROVE the policy bites (cross-tenant block)

```sql
-- Unset business under the scoped role: hard-errors or returns 0 (refuses to leak)
set role patty_reader; select count(*) from recipes;        -- ERROR / 0
-- Wrong business id: 0 rows
set role patty_reader; set app.business_id='00000000-0000-0000-0000-000000000000';
select count(*) from purchases_actual;                       -- 0
```

If unset/wrong tenant returns 0 or errors, the policy is real. (The GUC variant
needs `app.business_id` registered at session scope; the per-connection-role
variant via `app_auth.current_business_id()` needs no GUC.)

## 5. Are tenant ids LLM-fillable tool arguments? (grep the agent code)

```
search_files pattern="business_id" path=<agent tools dir>
```

Pathway menu-manager `tools.py` findings (the anti-pattern to flag):
- `query_recipes_by_dish_name(... business_id: Optional[str] = None)` — LLM-chosen, and
  `if business_id:` means OMITTING it runs an UNFILTERED whole-table query.
- `search_recipes_by_business(business_id: str)` — LLM names the tenant outright.
- `update_recipe_row(recipe_id)` / `delete_recipe_row(recipe_id)` — NO business_id
  at all; mutate/delete ANY row by guessed UUID. Write+delete leak, not just read.

The fix: strip `business_id` from every tool signature; inject from request
context (ContextVar set server-side from the verified phone->business lookup).

## Reporting style for this user (Pathway / Coastal Kitchen)

Lead with the verdict and the single biggest lever. The user wants ROOT-CAUSE
fixes, not band-aids, and the SIMPLEST mechanism that works. For this class the
biggest single lever is almost always "stop connecting as the bypass role" —
state that first, then the supporting layers. Offer to implement + show the diff;
never commit without explicit permission (CLAUDE.md: hard rule).
