# Scheduled report readiness reference: Ggiata bread pattern

Use this as a concrete pattern for SQL-backed customer reports where readiness depends on DB schedule rows, source data, and `pathway-agents` code.

## Canonical checks

1. Query the report rows in prod:

```sql
select sr.id, sr.name, rb.business_name, sr.is_active, sr.is_agentic,
       sr.sql_script_name, sr.schedule_cron, sr.timezone, sr.next_run_at,
       sr.last_run_at, sr.last_run_status, sr.last_run_error,
       sr.recipients, sr.restaurant_ids, sr.period_type, sr.period_config
from scheduled_reports sr
join restaurant_businesses rb on rb.business_id = sr.business_id
where rb.business_name ilike '%ggiata%'
order by sr.next_run_at nulls last
limit 20;
```

2. Verify prod vs staging before writes. For Pathway Supabase refs:
- prod: `iuprdbucchsspqebmkmx`
- staging: `fojilybqztaztvustouk`

3. For SQL-backed reports, inspect the executing repo, usually:
- `pathway-agents/menu-manager-sdk/services/sql_reports/<sql_script_name>.sql`
- optional sidecar: `pathway-agents/menu-manager-sdk/services/sql_reports/<sql_script_name>.py`
- executor: `pathway-agents/menu-manager-sdk/services/report_executor.py`

4. Check open PRs and local dirty state in `pathway-agents` as well as `pathway-web`. The web app may only store/manage config; the customer CSV logic may live in agents.

## Ggiata bread report specifics from the session

Report rows:
- Customer report: `Ggiata Weekly Bread Purchases`, id `a1be474e-8749-4489-92c7-794ec1abdabe`, cron `0 6 * * 1`, timezone `America/Los_Angeles`.
- Internal preview: `INTERNAL PREVIEW: Ggiata Weekly Bread Purchases`, id `fbf1d8e2-9f4d-4190-88c6-0d0a7428329e`, cron `0 5 * * 1`.

Important bug/fix:
- The report must explicitly filter distributor `BREAD Artisan Bakery`.
- Relying only on SKU-name matching (`ciabatta`, `demi sesame`, `sesame semolina`, `french baguette`) lets non-Bread-Artisan vendors leak in, e.g. Nature's Produce/Bread Lounge/Fonuts rows.
- The fix is in `menu-manager-sdk/services/sql_reports/ggiata_bread_weekly.sql`: join `distributors d` and add `d.distributor_name = 'BREAD Artisan Bakery'`.

Data completeness check for a just-finished week:
- Build a date × store × bread_type grid and left join actuals.
- Missing rows should be zero for complete expected coverage.
- For Ggiata bread, expected latest complete week coverage was 7 stores × 2 bread types × 7 days = 98 grouped rows.
- Store/day rows with future invoice_date but earlier created_at can be normal for preloaded/future-dated bread invoices; judge completeness by `invoice_date` if that is what the report uses.

Previous-week match check:
- Compare current corrected Bread-Artisan-only totals for the prior week to Bread-Artisan-only totals as of the previous customer `last_run_at`.
- Also check rows created after the previous send. If late non-Bread-Artisan bread-like rows appeared after the previous send, current unfiltered output can diverge from the prior report; corrected Bread-Artisan-only output should still match.

## Proper customer-style test email pattern

When the user asks for the proper email as a test:
- Use real SQL/report runner and real renderer, not a synthetic fixture.
- Send only to the requester/internal test address.
- Use the production-style subject and attachment name, e.g. `Ggiata Weekly Bread Purchases — Jun 15, 2026` and `ggiata_bread_weekly_2026-06-15.csv`.
- State whether the email used local unmerged code or deployed code.

## Skip today's customer send without disabling future sends

To skip only one customer send, update only the customer report row:

```sql
update scheduled_reports
set next_run_at = '<next scheduled run in UTC>'::timestamptz,
    updated_at = now()
where id = '<customer-report-id>'
  and name = '<customer report name>'
  and business_id = '<business-id>'
returning id, name, is_active, schedule_cron, timezone, next_run_at, recipients;
```

Do not set `is_active = false` unless the user wants to pause the whole recurring report. Leave internal preview rows alone unless explicitly asked.
