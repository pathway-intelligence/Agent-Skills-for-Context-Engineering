# SQL report internal preview QA

Use this when testing or deploying internal preview/proof-check/agentic QA for scheduled SQL reports in `pathway-agents/menu-manager-sdk`.

## Key distinction

- Customer send path: `ReportExecutor._execute_sql_report(...)`
  - Sends the report attachment and customer-facing analysis.
  - Keeps proof-check and agentic review disabled by default.
  - Do not use this to verify internal preview behavior.

- Internal preview path: `ReportExecutor.render_sql_report_preview(...)`
  - Renders proof-check, dashboard-style analysis, and optional agentic QA.
  - Needs `include_proof_check=True` and `include_agentic_review=True`.
  - Needs a real started `MenuManagerAgent` passed via `agent=...`; otherwise it correctly renders the unavailable message.

## Hosted Patty requirement

For deployable behavior, do not rely on a local one-off `MenuManagerAgent` script. Add/call a hosted internal endpoint in the menu-manager service that:

1. Authenticates with `X-Agent-Dev-Key`.
2. Loads service-side Supabase config.
3. Creates `MenuManagerAgent` in the hosted process with business/user/restaurants context.
4. Calls `render_sql_report_preview(..., agent=agent, include_proof_check=True, include_agentic_review=True)`.
5. Sends the preview email and CSV attachment.

Good endpoint shape:

```python
@router.post("/api/internal/sql-report-preview/send")
async def send_sql_report_preview_internal(request, x_agent_dev_key=Header(...)):
    _require_internal_key(x_agent_dev_key)
    if not os.getenv("SUPABASE_KEY") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        os.environ["SUPABASE_KEY"] = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    # load user_restaurants + restaurant_locations for business
    # start MenuManagerAgent
    # render_sql_report_preview(..., agent=agent)
    # send via EmailService
```

Prefer setting `PATTY_INTERNAL_PREVIEW_USER_ID` in hosted env, or pass `auth_user_id` in the request. The user chosen must have a `user_restaurants` row for the target business.

## Patty prompt expectations

The agentic analysis must be short and skimmable, but evidence-backed. Prompt Patty to:

- Query/read underlying purchases when tools are available.
- Check purchase row counts, unique invoice counts, invoice-date/day coverage, per-location counts, backfills/credits/duplicates, vendor/SKU leakage, and big spend/unit jumps.
- Explain deterministic warnings only if the evidence makes the reason at least 95% likely.
- If not 95% sure, say `Unknown — needs <specific check>`.
- Avoid long paragraphs, nested bullets, markdown tables, and `<working>` process narration.

Required output shape:

```text
Status: SAFE_TO_SEND | REVIEW_BEFORE_SEND | NOT_SAFE_TO_SEND
Summary: max 2 short sentences
Evidence checked:
- max 4 bullets, each under 18 words
Warning explanations:
- max 3 bullets; only >=95% supported, otherwise "Unknown — needs <specific check>"
Concerns:
- max 3 bullets, or "- None"
Recommended next check: one short sentence
```

## Rendering expectations

Do not render Patty QA as one string paragraph. Email clients collapse raw newlines, producing unreadable markdown soup. Parse the constrained shape into dashboard-style cards:

- Header with status badge.
- Summary card.
- Evidence checked card.
- Warning explanations card.
- Concerns card.
- Recommended next check card.

Strip markdown markers such as `**Status:**` before HTML output. Preserve a readable plain-text fallback.

## Deterministic proof-check additions

Besides coverage/spend warnings, include a report-continuity handoff check:

- Latest Week = newest week in current report.
- Expected Previous Week = Latest Week - 7 days.
- Actual Previous Week = second-newest week in current report.
- Fail if Actual Previous Week does not equal Expected Previous Week.

Label it as `Previous report handoff`: the new report's Previous Week should match the prior report's Last Week. This is deterministic continuity, not a fetch of archived email artifacts.

## Common pitfalls

- Passing `agent=None` verifies only deterministic proof-check formatting, not hosted Patty QA.
- The SQL report may be ordered oldest to newest; the Patty prompt should include latest rows, not the first/stale rows.
- A report row's `created_by_user_id` may not have a `user_restaurants` row; use an internal preview user with business context.
- Some services read `SUPABASE_KEY` directly even when deploy env has `SUPABASE_SERVICE_ROLE_KEY`; map it before starting the hosted agent if needed.
