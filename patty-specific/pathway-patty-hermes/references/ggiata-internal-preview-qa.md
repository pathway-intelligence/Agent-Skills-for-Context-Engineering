# Ggiata internal bread preview QA patterns

Use this when working on `menu-manager-sdk` scheduled SQL report previews, especially `ggiata_bread_weekly` on branches that add internal proof-check / Patty review.

## Key pitfalls

### Customer send path is not the internal preview path

`ReportExecutor._execute_sql_report()` sends the normal customer report and intentionally disables proof-check + agentic review:

```py
_load_analysis(..., include_proof_check=False)
```

For internal preview emails, call:

```py
html, plain, csv_text = await executor.render_sql_report_preview(
    script_name="ggiata_bread_weekly",
    report_name="Ggiata Weekly Bread Purchases — INTERNAL PREVIEW",
    agent=agent,
    include_proof_check=True,
    include_agentic_review=True,
    report_timezone="America/Los_Angeles",
)
```

Then send `html/plain/csv_text` with `EmailService.send_html_email_with_attachments()`.

### Pass a real Patty agent or agentic QA will be unavailable

`render_sql_report_preview(..., agent=None)` correctly renders an unavailable Patty review. To connect Patty, create/start a `MenuManagerAgent` with an internal user context and Ggiata business/restaurants, pass it to the preview renderer, then stop it:

```py
agent = MenuManagerAgent(
    phone_number=phone_number,
    auth_user_id=internal_user_id,
    business_id=business_id,
    restaurants=restaurants,
)
await agent.start()
try:
    html, plain, csv_text = await executor.render_sql_report_preview(
        script_name="ggiata_bread_weekly",
        report_name="Ggiata Weekly Bread Purchases — INTERNAL PREVIEW",
        agent=agent,
        include_proof_check=True,
        include_agentic_review=True,
        report_timezone="America/Los_Angeles",
    )
finally:
    await agent.stop()
```

If local `.env` has `SUPABASE_SERVICE_ROLE_KEY` but no `SUPABASE_KEY`, set `SUPABASE_KEY=$SUPABASE_SERVICE_ROLE_KEY` before starting the agent so MCP services get Supabase access.

### Patty QA must investigate, not summarize

The agent prompt should demand source-data checks, not a shallow CSV recap. Require Patty to check:

- Bread Artisan-only coverage; no non-Bread-Artisan bread-like vendor leakage.
- Latest completed week coverage by location and bread type.
- Purchase row counts, unique invoice counts, and invoice-date/day coverage vs prior weeks.
- Big jumps/drops by total, location, bread type, and units/spend.
- Whether jumps are explained by invoice count/day coverage changes, new-store ramp, backfills, duplicates, missing days, credit notes, or vendor leakage.

Important: the SQL report is ordered oldest → newest. Any bounded CSV prompt sample must pass the latest/tail rows, not the oldest/head rows, or Patty will complain that only historical 2025 rows are visible and miss current-week anomalies.

### Proof-check continuity/handoff check

For weekly reports, add a deterministic handoff check:

- `Latest Week` = newest week in the new report.
- `Expected Previous Week` = `Latest Week - 7 days`.
- `Actual Previous Week` = second-newest week in the new report.

Fail the proof-check if `Actual Previous Week != Expected Previous Week`, because the new report's "Previous Week" no longer matches the prior report's "Last Week"; this may indicate a whole week is missing or duplicated.

### Email formatting: do not dump markdown-ish Patty text into one paragraph

Patty often returns constrained markdown-ish text like:

```text
**Status:** REVIEW_BEFORE_SEND
**Summary:** ...
**Concerns:**
- ...
```

If appended as a raw string, email HTML collapses newlines and renders a single ugly paragraph. Instead render Patty review as structured HTML:

- colored status badge (`SAFE_TO_SEND`, `REVIEW_BEFORE_SEND`, `NOT_SAFE_TO_SEND`)
- `Summary`
- `Evidence checked`
- `Concerns` as real `<li>` bullets
- `Recommended next check`

Strip markdown bold markers from HTML, but keep a readable plain-text fallback.

### Verification

Run targeted tests after changing this area:

```bash
PYTHONPATH=. uv run \
  --with pytest \
  --with pytest-asyncio \
  --with python-dotenv \
  --with supabase \
  --with 'psycopg[binary]' \
  pytest tests/unit/test_ggiata_bread_proof_check.py tests/unit/test_report_html_escaping.py -q
```

Also send a real internal preview email from the relevant branch/worktree to verify the rendered email, because line-break/markdown issues can pass logic tests but look awful in email clients.
