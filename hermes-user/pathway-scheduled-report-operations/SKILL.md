---
name: pathway-scheduled-report-operations
description: Verify and troubleshoot Pathway scheduled/customer reports before they send, including DB schedule rows, source data freshness, executor repos, and unmerged report changes.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, scheduled-reports, customer-reports, readiness, sql-reports]
---

# Pathway Scheduled Report Operations

## When to use

Use this when the user asks whether a Pathway customer/internal report is ready to send, whether latest report changes are deployed, whether report recipients/schedules are correct, or why a scheduled report did/did not run.

This covers reports stored in `public.scheduled_reports`, including SQL-backed reports where `is_agentic = false` and `sql_script_name` points at a report script.

## Core rule

Do not answer readiness from the web app alone. Scheduled report truth spans:

1. The live database row in `scheduled_reports`.
2. The source data tables feeding the report.
3. The executor implementation, often in `pathway-agents`, not only `pathway-web`.
4. Git/PR state for report-specific changes.

If a report will run but an unmerged PR contains required fixes, say exactly that: "it will send, but not with the latest corrected logic."

## Readiness workflow

1. Identify the business/report rows.
   - Query `scheduled_reports` joined to `restaurant_businesses`.
   - Check `id`, `name`, `business_id`, `is_active`, `is_agentic`, `sql_script_name`, `schedule_cron`, `timezone`, `next_run_at`, `last_run_at`, `last_run_status`, `last_run_error`, `recipients`, `restaurant_ids`, `period_type`, `period_config`.
   - Use `LIMIT` and narrow by business/report name.

2. Confirm the send schedule in human terms.
   - Convert `next_run_at` to the report timezone mentally or with a tool when needed.
   - Confirm preview/internal and customer reports separately if both exist.
   - Confirm recipients distinguish internal preview from customer send.

3. Check data freshness.
   - Run small aggregate queries against the source tables, scoped by `business_id`/locations and a bounded date window.
   - For purchase reports, check latest invoice date, latest created/updated timestamp, and recent row counts.
   - Do not query raw full tables without limits.

4. Inspect the executor repo.
   - For SQL-backed reports, look in `pathway-agents/menu-manager-sdk/services/sql_reports/<sql_script_name>.sql` and any sibling `.py` sidecar.
   - For agentic reports, inspect `report_executor`/agent paths and report prompt/config.
   - Do not assume `pathway-web` contains the executed report logic.

5. Check git and PR state in every relevant repo.
   - At minimum for Pathway reports: `pathway-web` and `pathway-agents`.
   - Check current branch, dirty state, ahead/behind, open PRs matching the business/report/script.
   - Open report-specific PRs matter more than generic app PRs.
   - If there are local uncommitted report-script changes, call them out as not deployed.

6. Validate the report script when safe.
   - Run the SQL report against the DB or via the report runner if credentials are available.
   - Report row count and latest rows/period covered, not giant output.
   - If validation shows unexpected vendor/location/date leakage, identify the filter missing from deployed code.

7. When asked to send a test email, match the production shape unless the user explicitly asks for a fixture.
   - Prefer the real report runner/SQL, real email renderer, real subject naming, and real attachment filename.
   - Override the recipient to the requester/internal address; do not send to customer recipients unless explicitly instructed.
   - Make clear whether the test used local unmerged code or deployed code.
   - A “TEST” subject is useful for smoke tests, but if the user asks for “proper/exactly what will be sent,” remove the test label and use the scheduled send date in the subject/filename.

8. To skip only today's customer send, move the customer report row's `next_run_at` forward one interval instead of disabling the whole report.
   - Scope the update by `id`, `name`, and `business_id`.
   - Leave `is_active = true` and `schedule_cron` unchanged so future sends continue.
   - Verify prod/staging by checking the Supabase project ref before and after the update.
   - Treat internal preview rows separately; do not pause or reschedule them unless the user asks.

## Common pitfalls

- Saying "scheduled and last run succeeded" without checking whether a newer PR changes the executed logic. That is undercooked.
- Checking only `pathway-web`; SQL-backed report execution may live in `pathway-agents`.
- Treating preview report readiness as customer report readiness. Preview can run earlier and may use different proof-check behavior.
- Ignoring dirty local report files. Local changes are not live unless committed, merged, and deployed.
- Reporting open PRs generically without identifying which ones affect the report.
- Sending a customer-facing test to customer recipients without explicit instruction; default test emails to requester/internal recipients.
- Assuming identical store/week values are duplicates; steady daily/standing orders can produce identical weekly totals.

## Test-send workflow

When the user asks for a test email, send to the requester/internal address by default unless they explicitly say to email the customer. After sending, report recipient(s), subject, attachment filename, row count, date range, Gmail message id, and whether the test used deployed code or local/unmerged code.

For SQL-backed reports, use the report runner/rendering/email path from `pathway-agents/menu-manager-sdk`: `run_sql_report()`, `rows_to_csv()`, `_compute_date_range()`, `_load_analysis()`, `_render_sql_report_email()`, and `EmailService(test_mode=False).send_html_email_with_attachments()`.

## Validating suspicious numbers

When the user asks whether report numbers are correct or why two weeks match, do not eyeball the email. Query the underlying source rows:

1. Aggregate by week/location/category with `sum(units)`, `sum(cost)`, `count(*)`, `count(distinct invoice_number)`, `min(invoice_date)`, and `max(invoice_date)`.
2. Compare overall week totals separately from per-store totals.
3. Drill down to daily rows for examples that match exactly.
4. Distinguish duplicated report output from naturally repeated standing-order quantities.
5. If unit costs are fixed, matching units implies matching spend.

For Monday-morning reports, DB `current_date` may already be Monday UTC before the local customer timezone morning. If SQL excludes `invoice_date >= date_trunc('week', current_date)`, the just-finished Monday-Sunday week is expected to appear once UTC has rolled to Monday.
