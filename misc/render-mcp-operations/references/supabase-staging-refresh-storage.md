# Supabase staging refresh disk autoscale

Context: Pathway-staging can receive Supabase emails saying disk expanded (e.g. 27GB -> 40GB) even when SQL-visible `pg_database_size(current_database())` is only ~12GB after the refresh.

Key distinction:
- Supabase autoscale is for the whole staging project's allocated disk/filesystem, not just the final SQL-visible database size after the job finishes.
- SQL queries can confirm current database/tablespace/WAL size, but they usually cannot prove the historical peak that triggered autoscale.

Why the spike can be real:
- The `staging-refresh` job intentionally loads in one atomic transaction: `BEGIN`, clear target tables, stream prod data into staging, then `COMMIT`/`ROLLBACK`.
- That is safe all-or-nothing behavior, but during the transaction Postgres/Supabase must preserve rollback-able old staging state while writing the new prod-sized data.
- So staging-only disk pressure can approximate: old staging data + incoming prod data + WAL/restore overhead.
- Example from the session: staging was ~12.03GB, prod was ~12.52GB, and the old+incoming footprint (~24.55GB) crossed Supabase's 90% threshold on a 27GB disk (~24.3GB), triggering 27GB -> 40GB autoscale.

Do not claim too much:
- If the user asks "are you sure?", say exactly what is proven vs inferred.
- Proven by SQL: current DB/tablespace/WAL sizes and table contributors.
- Inferred unless dashboard metrics are checked: the exact historical peak at autoscale time.
- Final confirmation is the Supabase dashboard storage/disk chart around the refresh timestamp.

Investigation checklist:
1. Verify the staging project identity/host from the env without printing secrets.
2. Query current SQL-visible sizes:
   - `pg_database_size(current_database())`
   - `pg_tablespace_size('pg_default')`
   - `sum(size) from pg_ls_waldir()` if permitted
   - top tables by `pg_total_relation_size(relid)`
3. Compare to prod size to estimate refresh transaction peak.
4. Read the refresh implementation if present (`staging-refresh/refresh-staging.sh`) to confirm whether it uses one atomic transaction.
5. Report with humility: current usage is fact; autoscale trigger cause is supported by code+math unless dashboard peak confirms it.

Mitigations:
- Keep 40GB and preserve atomic refresh safety.
- Trim the largest copied table (e.g. `ORDER_ACTUAL_DAYS=365` or `90`) if staging does not need full history.
- Avoid committing the clear before the load just to save disk unless staging is truly disposable; that lowers peak disk but risks partial/broken staging on load failure.
