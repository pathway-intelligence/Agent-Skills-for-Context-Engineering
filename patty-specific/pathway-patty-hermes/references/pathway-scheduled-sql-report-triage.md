# Pathway scheduled SQL report triage and test-email workflow

Use this when a user asks whether a recurring restaurant report changed since the previous run, whether a report template change landed on main, or asks for a test email.

## Mental model

Pathway has SQL-backed scheduled reports in `pathway-agents/menu-manager-sdk`:

- DB config lives in `scheduled_reports`.
- Non-agentic SQL reports have `is_agentic = false` and `sql_script_name`, for example `ggiata_bread_weekly`.
- The report code lives under `menu-manager-sdk/services/sql_reports/`:
  - `<script>.sql` produces the CSV rows.
  - `<script>.py` is the analysis/email sidecar.
- The executor path is `services/report_executor.py` → `_execute_sql_report(...)` → `EmailService.send_html_email_with_attachments(...)`.
- Local helper scripts may exist under `menu-manager-sdk/scripts/`, for example `send_ggiata_test.py`.

## Check whether report code changed since the previous run

1. Identify the report row and its previous run metadata:

```bash
set -a; source /path/to/pathway-web/patty-agent-service/.env.local; set +a
psql "$PATTY_DATABASE_URL" -x -c "
  select *
  from scheduled_reports
  where lower(name) like '%ggiata%' or sql_script_name = 'ggiata_bread_weekly'
  order by updated_at desc
  limit 20;
"
```

2. Inspect the report files and git history in `pathway-agents/menu-manager-sdk`:

```bash
git fetch origin --prune
git log --oneline --decorate --date=short --pretty='%h %ad %d %s' -- \
  services/sql_reports/<script>.sql \
  services/sql_reports/<script>.py \
  services/report_executor.py \
  services/sql_report_runner.py

git diff --stat origin/main -- \
  services/sql_reports/<script>.sql \
  services/sql_reports/<script>.py \
  services/report_executor.py \
  services/sql_report_runner.py
```

3. If the user remembers a change, search all branches and PRs before assuming main has it:

```bash
git log --all --date=short --pretty='%h %ad %d %s' \
  --grep='52' --grep='ggiata' --grep='bread' --regexp-ignore-case -- \
  services/sql_reports/<script>.py services/sql_reports/<script>.sql

git cherry -v origin/main origin/<suspect-branch>
gh pr list --repo pathway-intelligence/pathway-agents --state all \
  --head <branch-name> \
  --json number,state,title,url,mergedAt,baseRefName,headRefName --limit 10
```

Interpretation:
- `git grep` showing the old text in `origin/main` means production/main still has it.
- `git cherry -v origin/main origin/<branch>` with a `+ <sha>` means the patch is not in main.
- An OPEN PR means the change was pushed but not merged; say that plainly.

## Check whether report data changed since previous run

Use `updated_at`/`created_at` on the relevant source rows, not just the scheduled-report row. Keep the query bounded to the report’s business and SKU/category filters.

Example for Ggiata bread:

```sql
WITH ggiata AS (
  SELECT business_id
  FROM restaurant_businesses
  WHERE business_name = 'Ggiata Delicatessen'
), bread AS (
  SELECT pa.*
  FROM purchases_actual pa
  WHERE pa.business_id = (SELECT business_id FROM ggiata)
    AND pa.invoice_date < DATE_TRUNC('week', CURRENT_DATE)::date
    AND (
      pa.sku_name ILIKE '%ciabatta%'
      OR pa.sku_name ILIKE '%demi%sesame%'
      OR pa.sku_name ILIKE '%sesame semolina%'
      OR pa.sku_name ILIKE '%french baguette%'
    )
)
SELECT
  count(*) AS bread_rows_changed_since_prev_run,
  min(invoice_date) AS min_invoice_date,
  max(invoice_date) AS max_invoice_date,
  sum(pack_purchase_quantity) AS units,
  sum(total_cost) AS spend
FROM bread
WHERE coalesce(updated_at, created_at) > timestamp with time zone '<previous_last_run_at>';
```

This answers "numbers changed" separately from "template/code changed." Do not conflate the two.

## Sending a safe test email

Prefer an internal-preview scheduled report row when available. If the user asks to check their own inbox, override recipients to the user only instead of sending to the customer list.

For an existing helper script:

```bash
cd /path/to/pathway-agents/menu-manager-sdk
SEND_EMAIL=1 REPORT_RECIPIENTS=akash@workwithpathway.com .venv/bin/python scripts/send_ggiata_test.py
```

If the intended template fix is on an unmerged branch, do NOT send from main and claim it verifies the fix. Use a temporary worktree at the branch tip, but reuse the known-good venv and env file from the working checkout:

```bash
git worktree add --detach /tmp/pathway-agents-report-fix origin/<fix-branch>
cd /tmp/pathway-agents-report-fix/menu-manager-sdk
SEND_EMAIL=1 \
REPORT_RECIPIENTS=akash@workwithpathway.com \
ENV_FILE=/path/to/pathway-agents/menu-manager-sdk/.env \
/Users/akash/Desktop/pathway/pathway-agents/menu-manager-sdk/.venv/bin/python scripts/send_ggiata_test.py
```

Report the Gmail message id and the exact branch/ref used. If you accidentally sent one from main first, say so; then send the correct branch version and label the correct message id.

## Pitfalls

- `pathway-web` may not have `AGENT_DEV_KEY`; direct calls to `https://pathway-agents.onrender.com/api/internal/scheduled-reports/run` can 401. For local test email delivery, the menu-manager-sdk helper script plus Gmail OAuth is often the cleaner path.
- `python` may be absent while `.venv/bin/python` exists. Use the repo venv, not system Python.
- Do not treat an unmerged pushed branch as production. Verify `origin/main`, `git cherry`, and PR state.
- Date strings like `MM/DD/YYYY` sort wrong lexicographically. Parse dates before computing first/latest week in diagnostics.
