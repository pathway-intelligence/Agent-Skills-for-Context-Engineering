# Pathway invoice-ingestion pipeline: data model + the missing_invoice_date queue

How vendor invoices flow through Pathway, and the table layout you need to debug
or automate the invoice/SKU review queues. Spans both repos: ingestion +
parsers live in `pathway-agents/data-pipelines`, the review UI + resolve APIs
live in `pathway-web/my-app`.

## End-to-end flow
1. Vendor emails an invoice/order-confirmation → Gmail ingestion picks it up.
2. A PER-VENDOR parser runs: `pathway-agents/data-pipelines/parsers/<vendor>/core.py`
   (e.g. `sysco_parser`, `us_foods`, `imperial_dade`, …). It extracts line items
   + `invoice_date`. There is NO generic "any vendor" parser — vendors WITHOUT a
   dedicated parser fall to a weak path and routinely fail to extract the date.
   As of this writing the heavy E+ROSE offenders — Terrasoul, Amazon, Nuts.com,
   Joi — had NO parser, which is exactly why they piled up in review.
3. If line items parse but NO row has an `invoice_date`, the orchestrator
   (`pathway-agents/data-pipelines/api/manager.py`, ~line 1631 and ~598) does NOT
   insert. Instead it stashes the parsed purchases on the job and parks it:
     - `jobs.status = 'needs_review'`
     - `jobs.last_error_message = 'needs_review:missing_invoice_date'`
     - `jobs.metadata = {"purchases": [...clean_rows...], "awaiting": "invoice_date"}`
4. The `/issues` page (Patty's Desk) + pipeline-review UI surface these. A human
   opens the stored attachment, reads the date, and POSTs it to resolve.
5. Resolve completes the job → inserts the stashed purchases into
   `purchases_actual` with the supplied `invoice_date`.

## Key tables
- `jobs` — one per ingested attachment/email. Columns that matter:
  `id, status, last_error_message, last_error_code, manifest_path, business_id,
  restaurant_id, distributor_id, distributor_name, from_address, metadata,
  created_at`. `metadata` is JSON (stringified) holding `purchases`, `awaiting`,
  and a `resolved` sub-object the resolve route merges into.
- `purchases_actual` — the real line-item ledger. Filter by `restaurant_id`,
  group by `invoice_date`, sum `total_cost`. Rows can exist with NULL
  `invoice_date` (the "backfill" set — completed jobs whose date was never set).
- `email_data` — email METADATA (NOT the body). Columns:
  `email_message_id, received_at, from_address, to_address, subject, business_id,
  distributor_id, distributor_name, classification, attachment_names, invoice_id,
  restaurant_id, …`. The HTML/PDF body is NOT here — it's in Supabase Storage
  (bucket `artifacts`), streamed by the `attachment-url` API route from
  `jobs.manifest_path`.
- `distributors` — `distributor_id → distributor_name` (canonical names).
- `restaurant_locations` — `restaurant_id, restaurant_name, business_id`.
- `canonical_sku` — canonical SKU catalog; resolve nulls stale `sku_id`s.

## The manifest_path → email_data join (non-obvious)
`jobs.manifest_path` looks like `email-attachments/<gmail_id>/body.html`. The
Gmail message id is the SECOND path segment. To join a job to its email metadata:
  `email_data.email_message_id = split_part(jobs.manifest_path, '/', 2)`
That's how the missing-invoice-date route enriches jobs with subject/to_address,
and how you'd reach `email_data.received_at` for a stuck job.

## KEY INSIGHT — the missing date often already exists in email_data.received_at
The date these jobs wait for is frequently NOT missing from the system — only
from the parsed document. `email_data.received_at` is populated for ~100% of
jobs, and for same-day order-confirmation emails (Amazon/Terrasoul/Nuts/Joi) the
email-receipt date is a solid proxy for the order/invoice date. Before building
an LLM artifact-extractor or (worse) browser automation to click a vendor "View
your order" link, CHECK COVERAGE:
  ```
  WITH stuck AS (
    SELECT j.id, split_part(j.manifest_path,'/',2) AS gmail_id
    FROM jobs j
    WHERE j.status='needs_review' AND j.last_error_message LIKE '%missing_invoice_date%'
  )
  SELECT count(*) total, count(ed.received_at) with_date
  FROM stuck s LEFT JOIN email_data ed ON ed.email_message_id = s.gmail_id;
  ```
If `with_date` ≈ `total`, the scalable fix is plumbing: in manager.py at the
missing_invoice_date branch, fall back to `email_data.received_at` before parking
for review — TAG it (`source='email_received_date'`) so derived dates stay
distinguishable from exact document dates. Vendor-agnostic, scales to every
customer's vendor mix, no per-vendor parser needed. Caveat to state honestly:
email date ≈ but ≠ the literal invoice date printed on a PDF that arrives days
after delivery; fine for food-cost trend analysis, tag it for exact reconciliation.

## Resolve API surface (pathway-web/my-app)
- `GET /api/pipeline-review/jobs/missing-invoice-date` — returns `{pending, backfill}`.
  `pending` = needs_review jobs holding parsed purchases; `backfill` = completed
  jobs with NULL-date purchases_actual rows.
- `GET /api/pipeline-review/jobs/[jobId]/attachment-url` — streams the stored
  attachment from Supabase Storage (bucket `artifacts`, path = manifest_path).
  Auth: `requireUserContext` + `checkTenant` against `job.business_id`. 401 to
  unauthenticated requests is CORRECT behavior, not a bug.
- `POST /api/pipeline-review/jobs/[jobId]/resolve` — body `{invoice_date}` (plus
  optional distributor/restaurant create/link). Three routing cases:
    completed job → backfill NULL-date purchases_actual rows;
    needs_review with stashed `metadata.purchases` + invoice_date → insert + complete;
    needs_review without parsed purchases → stamp resolved IDs + requeue.
  Supports `{dismiss, dismiss_reason}` which cascades to sibling jobs from the
  same email (same `email-attachments/<gmail_id>/` prefix).

## DB access (from a session)
Connection string is `PATTY_DATABASE_URL` in
`/Users/akash/Desktop/pathway/pathway-web/patty-agent-service/.env.local`
(secret-file guarded — never read_file it; source it):
  ```
  cd /Users/akash/Desktop/pathway/pathway-web/patty-agent-service
  set -a; source .env.local; set +a
  psql "$PATTY_DATABASE_URL" -tAc "<sql>"
  ```
psql is at /opt/homebrew/bin/psql.
