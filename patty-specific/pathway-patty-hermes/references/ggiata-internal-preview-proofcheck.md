# Ggiata bread internal preview + proof-check QA

Use this when sending or debugging the Ggiata weekly bread report internal preview from `pathway-agents/menu-manager-sdk`.

## Customer send vs internal preview

There are two different paths. Do not mix them up.

- Customer scheduled/send path:
  - `ReportExecutor._execute_sql_report(...)`
  - `scripts/send_ggiata_test.py`
  - `include_proof_check=False`
  - no agentic Patty review
  - sends the normal customer-facing email/CSV

- Internal preview path:
  - `ReportExecutor.render_sql_report_preview(...)`
  - `include_proof_check=True`
  - `include_agentic_review=True`
  - can include deterministic proof-check + optional Patty QA
  - returns `(html, plain_text, csv_text)`; you must send this yourself via `EmailService.send_html_email_with_attachments(...)`

If the user says “internal preview version,” use `render_sql_report_preview`, not `send_ggiata_test.py`. The latter plates the wrong dish.

## Connecting Patty QA

`render_sql_report_preview(...)` defaults to `agent=None`. If no agent is passed, the preview correctly renders `UNAVAILABLE: No Patty agent was provided for the internal preview`.

Create and pass a `MenuManagerAgent`:

```python
from sdk_agent.agent import MenuManagerAgent
from services.report_executor import ReportExecutor

agent = MenuManagerAgent(
    phone_number=phone_number,
    auth_user_id=internal_user_id,
    business_id=business_id,
    restaurants=restaurants,
)

await agent.start()
try:
    html, plain, csv_text = await ReportExecutor().render_sql_report_preview(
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

Then send the returned HTML/plain/CSV via `EmailService.send_html_email_with_attachments(...)`.

## Context hydration pitfall

Do not assume the `scheduled_reports` row can hydrate Patty by itself:

- `created_by_user_id` may not have a matching `user_restaurants` row.
- `restaurant_ids` may be `null` for business-wide SQL reports.

For internal previews, pick a known internal user for that business with a `user_restaurants` row and load all business restaurants if `restaurant_ids` is null.

## Env pitfall

Some MCP services inside `MenuManagerAgent` look for `SUPABASE_KEY`, while the env may only provide `SUPABASE_SERVICE_ROLE_KEY`. For a local internal preview run, bridge it before starting the agent:

```python
if not os.getenv("SUPABASE_KEY") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
    os.environ["SUPABASE_KEY"] = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
```

Do not record “MCP/Supabase is broken” as the lesson. The durable fix is the env bridge.

## Proof-check formatting pattern

For internal preview proof-check output, avoid a single mashed paragraph like `Proof-check reasons: ...`. Use:

- metrics card for status/coverage summary
- colored findings block with bullet list
- details table for structured checks

If the findings block is emitted as `{type: "html", body: ..., plain: ...}`, make sure `report_executor._extract_analysis_text(...)` includes the dict `plain` field. Otherwise Patty only sees the status card and complains that warning details are missing.

## Bread Artisan-only SQL lesson

For Ggiata bread reporting, filter explicitly to distributor `BREAD Artisan Bakery` by joining `distributors`. Do not rely only on SKU-name matching, because other vendors can have bread-like SKUs such as Nature's Produce gluten-free ciabatta that get bucketed as Ciabatta.

SQL shape:

```sql
FROM purchases_actual pa
JOIN restaurant_locations rl ON rl.restaurant_id = pa.restaurant_id
JOIN distributors d ON d.distributor_id = pa.distributor_id
WHERE pa.business_id = (SELECT business_id FROM ggiata)
  AND d.distributor_name = 'BREAD Artisan Bakery'
```
