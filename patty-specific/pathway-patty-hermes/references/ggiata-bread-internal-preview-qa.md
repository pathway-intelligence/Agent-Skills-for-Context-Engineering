# Ggiata Bread Internal Preview QA Pattern

Use this pattern for SQL-backed internal preview emails that combine deterministic proof-checks with Patty agentic analysis.

## Deterministic checks

For weekly rolling reports, include a report-continuity handoff:

- `latest_week` = newest week in the current report.
- `previous_week` = second-newest week in the current report.
- Expected previous week = `latest_week - 7 days`.
- Fail if `previous_week` is missing or not exactly the expected previous week.

This catches the class of bug where the new report's "Previous Week" does not line up with the prior report's "Last Week" because a whole week is missing, duplicated, or the window shifted.

## Agentic Patty review

Internal previews should call:

```python
html, plain, csv_text = await ReportExecutor().render_sql_report_preview(
    script_name="ggiata_bread_weekly",
    report_name="Ggiata Weekly Bread Purchases — INTERNAL PREVIEW",
    agent=agent,
    include_proof_check=True,
    include_agentic_review=True,
    report_timezone="America/Los_Angeles",
)
```

If `agent=None`, the preview will render an unavailable Patty review. To connect Patty, create/start a `MenuManagerAgent` with a real internal user/business/location context and stop it in `finally`:

```python
agent = MenuManagerAgent(
    phone_number=phone_number,
    auth_user_id=internal_user_id,
    business_id=business_id,
    restaurants=restaurants,
)
await agent.start()
try:
    html, plain, csv_text = await executor.render_sql_report_preview(..., agent=agent)
finally:
    await agent.stop()
```

Local pitfall: many SDK/MCP services expect `SUPABASE_KEY`, not only `SUPABASE_SERVICE_ROLE_KEY`. For local preview tests, set `SUPABASE_KEY=$SUPABASE_SERVICE_ROLE_KEY` when needed.

## Prompt design

Patty should not merely summarize deterministic warnings. Prompt her to:

- Query/read underlying purchases when tools are available.
- Compare latest week to at least three prior comparable weeks.
- Check purchase row counts, unique invoice counts, invoice-date/day coverage, and per-location invoice count.
- Check vendor/SKU leakage (e.g. non-Bread-Artisan bread-like SKUs).
- Look for missing whole days, duplicate-looking invoices, credit notes, backfills, and one-location spikes.
- Explain deterministic warnings only when the cause is at least ~95% supported by evidence.
- If not 95% sure, say `Unknown — needs <specific check>` rather than inventing a reason.

If report rows are bounded for prompt safety, pass the latest rows/tail, not the first rows, because many reports are ordered oldest→newest.

## Formatting expectations

The user dislikes text-wall Patty analysis in emails. Render agentic analysis like the report dashboard:

- Compact header + colored status badge.
- Cards for Summary, Evidence checked, Warning explanations, Concerns, Recommended next check.
- Strip markdown markers like `**Status:**` before HTML rendering.
- Preserve bullets as real `<li>` items.
- Keep prompt output short: max 2 short summary sentences, max 3–4 bullets per section, no nested bullets, no markdown tables, no `<working>` process narration.

This keeps the internal preview skimmable while still forcing real evidence-backed analysis.
