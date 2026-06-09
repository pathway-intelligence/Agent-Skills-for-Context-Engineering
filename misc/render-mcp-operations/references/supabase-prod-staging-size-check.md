# Supabase prod/staging DB size sanity check

Use this when the user asks whether a Supabase staging refresh from prod has the expected size, especially if a dashboard says staging is "about N GB".

## Workflow

1. Prefer the actual Supabase Postgres URLs over Render resources. For Pathway, the menu-manager env files commonly hold both DB URLs:
   - `/Users/akash/Desktop/pathway/pathway-agents/menu-manager-sdk/.env.prod`
   - `/Users/akash/Desktop/pathway/pathway-agents/menu-manager-sdk/.env.staging`

2. Do not read or print secret values. Source the env file in the shell and use `SUPABASE_DB_URL`:

```bash
PSQL=/opt/homebrew/bin/psql
for ENV in prod staging; do
  FILE="/Users/akash/Desktop/pathway/pathway-agents/menu-manager-sdk/.env.$ENV"
  echo "=== $ENV ==="
  set -a; source "$FILE"; set +a
  "$PSQL" "$SUPABASE_DB_URL" -v ON_ERROR_STOP=1 -P pager=off -tAc "
    select 'db=' || current_database() || ' size=' || pg_size_pretty(pg_database_size(current_database())) || ' bytes=' || pg_database_size(current_database());
    select 'pg_default_tablespace=' || pg_size_pretty(pg_tablespace_size('pg_default')) || ' bytes=' || pg_tablespace_size('pg_default');
    select coalesce(sum(size),0) || ' wal_bytes=' || pg_size_pretty(coalesce(sum(size),0)) from pg_ls_waldir();
  "
done
```

3. Break down top relations so the answer explains whether the size is plausible:

```sql
select schemaname || '.' || relname,
       pg_size_pretty(pg_total_relation_size(relid)) as total,
       pg_size_pretty(pg_relation_size(relid)) as table_size,
       pg_size_pretty(pg_indexes_size(relid)) as index_size,
       n_live_tup
from pg_stat_user_tables
order by pg_total_relation_size(relid) desc
limit 15;
```

4. For the largest tables, run exact `count(*)` on both DBs and compare staging/prod percentages. `n_live_tup` can be stale or zero after a refresh until ANALYZE runs, so exact counts are better for the headline tables.

5. Interpret carefully:
   - `pg_database_size(current_database())` is the live DB size for that environment.
   - Supabase dashboard/storage numbers may include multiple DBs, WAL, backups, or project-level storage. If staging appears ~25GB but `pg_database_size` says ~12GB, check whether ~25GB equals prod + staging (+ WAL).
   - A freshly refreshed staging DB being slightly smaller than prod is often normal if prod advanced after the refresh or some excluded tables lagged.
   - Warn on collation version mismatch messages, but do not conflate them with storage bloat.

## Reporting shape

Keep it short:

- `Staging alone is X GB, not Y GB.`
- `Prod is Z GB.`
- `Prod + staging (+ WAL) is about Y GB, so the dashboard number likely means combined/project storage.`
- Name the top table(s) proving plausibility.
