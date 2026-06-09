# Invoice Review Architecture Trace — 2026-06

This reference captures a concrete repo trace for Pathway invoice review architecture across `pathway-agents` and `pathway-web`.

## One-Sentence Architecture

Invoice reviews are currently `jobs` rows in Supabase with `status='needs_review'`, routed by `last_error_message` strings and sometimes carrying parsed invoice rows inside `jobs.metadata`.

## Email Flow

1. `data-pipelines/pollers/email/collector.py`
   - Fetches Gmail messages for configured business labels.
   - Uploads artifacts to Supabase Storage bucket `artifacts`:
     - `email-attachments/{gmail_id}/body.html`
     - attachments such as `00_invoice.pdf`
     - `links.txt` if present
     - `manifest.json`
   - Upserts `email_data` with `processed=false`.
   - If multiple business labels cannot be disambiguated by recipient address, logs/returns `needs_review:email_configuration`; this is not necessarily a normal `jobs` review row.

2. `data-pipelines/pollers/email/classifier.py`
   - Reads `email_data.processed=false`.
   - Uses one LLM call over all artifacts.
   - Prompt leans toward invoice to avoid missed data.
   - If invoice and artifact found, upserts `jobs` row:
     - `source='email'`
     - `job_type='process_invoice'`
     - `status='queued'`
     - `business_id`
     - optional `restaurant_id`, `distributor_id`, `distributor_name`
     - `manifest_path` = exact invoice artifact path
     - SHA-based `external_id` when file SHA is available.
   - If invoice but no processable artifacts, marks `email_data.classification='needs_review'`, `processed=false`.

## Current Worker Flow

Files:

- `data-pipelines/api/worker/sources/db.py`
- `data-pipelines/api/worker/loop.py`
- `data-pipelines/api/worker/store.py`
- `data-pipelines/api/worker/processors/purchases/invoice.py`

Flow:

1. `DbJobSource.poll_batch()` finds `jobs.status='queued'` for `job_type='process_invoice'` and due `next_attempt_at`.
2. `JobStore.claim()` atomically sets job to `processing`, increments attempts, writes `started_at`.
3. `WorkerLoop._process_one()` runs processor with heartbeat.
4. `InvoiceProcessor.process()` downloads artifact, creates/resumes RunManager run, uploads file, runs pipeline sync.
5. `WorkerLoop._apply_result()` routes result:
   - success -> `JobStore.complete()` -> `jobs.status='completed'`
   - `error_code='needs_review'` -> `JobStore.needs_review()` -> `jobs.status='needs_review'`
   - `error_code='skipped'` -> `jobs.status='skipped'`
   - retryable -> requeue with backoff
   - non-retryable -> `failed`
   - exhausted retry -> `dlq`

## RunManager Paths

File: `data-pipelines/api/manager.py`

### Parser Path

Triggered when registered parser matches distributor/content type.

High-level:

1. Resolve invoice distributor and restaurant.
2. Run parser module.
3. Convert parser result to purchase rows.
4. Deterministic SKU matching.
5. Optional agent matching for unmatched items.
6. Trusted-source gate.
7. Missing invoice date hold if needed.
8. Insert into `purchases_actual`.
9. Create SKU match drafts for probable matches.
10. Mark run completed/failed.

### OCR/LLM Path

Used when no vendor parser matches.

High-level:

1. Resolve distributor and restaurant first.
2. Extract content via `prepare_attachment`.
3. Parse line items via `parse_tables_to_items`.
4. Build purchases preview / SKU matching.
5. Finalize insert if `auto_finalize=True`.

For email jobs, auto-finalize is true. For manual upload, it is false.

## How Review Reasons Are Created

### `needs_review:unresolved_distributor`

Set in RunManager when `resolve_invoice()` cannot produce distributor ID.
Worker converts RunState failed needs-review into `jobs.status='needs_review'`.
Web resolution stamps distributor and requeues.

### `needs_review:unresolved_restaurant`

Set when delivery/address/business context cannot resolve to a restaurant.
Web resolution stamps restaurant and requeues.

### `needs_review:not_an_invoice`

Set when parser/OCR path produces no purchase rows or no parsed rows.
Usually internal/superadmin triage rather than a normal restaurant/distributor/date fix.

### `needs_review:missing_invoice_date`

Special hold:

- RunManager writes `jobs.metadata = { purchases: cleanRows, awaiting: 'invoice_date' }`.
- Updates `jobs.status='needs_review'`, `last_error_message='needs_review:missing_invoice_date'`.
- Resolution route inserts these held purchases directly once invoice date is supplied.
- It does not rerun the Python pipeline.

### `needs_review:awaiting_manual_review`

Manual upload path:

- `pathway-web/my-app/src/app/api/uploads/invoice/route.js` uploads artifact and creates urgent job with `source='manual_upload'`, `priority=-1`.
- Worker parses but `auto_finalize=false`.
- Parsed state is saved to `jobs.metadata`.
- `ready_to_upload` for manual upload maps to `JobResult(error_code='needs_review', error_message='needs_review:awaiting_manual_review')`.
- User reviews/finalizes in upload review page.

## Web Review APIs

Files:

- `my-app/src/utils/invoice-review-jobs.js`
  - Fetches unresolved distributor, unresolved restaurant, and missing-date buckets; merges/dedupes by job ID.

- `my-app/src/app/api/pipeline-review/jobs/route.js`
  - Lists `jobs.status='needs_review'`.
  - Filters using `last_error_message LIKE %review_type%`.
  - Enriches with email context and distributor names.

- `my-app/src/app/api/pipeline-review/jobs/missing-invoice-date/route.js`
  - Returns `pending` jobs with missing date metadata.
  - Returns `backfill` completed jobs with `purchases_actual.invoice_date IS NULL`.

- `my-app/src/app/api/pipeline-review/jobs/[jobId]/resolve/route.js`
  - Dismisses review jobs and sibling jobs from same email.
  - For completed null-date rows, updates `purchases_actual`.
  - For missing-date metadata purchases, inserts rows and completes job.
  - For unresolved distributor/restaurant, stamps resolved IDs and requeues job.

- `my-app/src/app/api/pipeline-review/jobs/[jobId]/parsed-state/route.js`
  - GET/PATCH manual review draft state from `jobs.metadata`.

- `my-app/src/app/api/pipeline-review/jobs/[jobId]/finalize/route.js`
  - Manual reviewed upload finalization.
  - Inserts into `purchases_actual` directly.
  - Stores confirmed JSON audit artifact.
  - Updates `canonical_sku.cost_per_case_latest` for linked items.
  - Marks job completed.

- `my-app/src/app/api/pipeline-review/jobs/[jobId]/attachment-url/route.js`
  - Streams `jobs.manifest_path` from Storage.

- `my-app/src/app/api/pipeline-review/jobs/[jobId]/status/route.js`
  - Poll endpoint for upload UI.

## UI Surfaces

- `my-app/src/app/purchases/review/invoices/page.jsx`
  - Unified queue for distributor/restaurant/date resolution.
  - Requires distributor, restaurant, and invoice date before submit.

- `my-app/src/components/invoice-upload/invoice-upload-page.jsx`
  - User selects restaurant + distributor, uploads invoice file, polls job status, auto-navigates to review when ready.

- `my-app/src/components/invoice-upload/invoice-review-page.jsx`
  - Manual review UI for parsed line items.
  - Auto-saves draft to `jobs.metadata`.
  - User must link SKUs and fill required fields before finalization.

## Important Distinctions

- Invoice review != SKU/product review.
- `docs/specs/review-workers.md` describes SKU review with `review_jobs` and `audit_drafts`; do not apply that architecture to invoice review.
- `data-pipelines/pollers/queue/*` is older/local queue code using `jobs_queue_state` and `purchases_actual_preview`; current production-ish worker is `data-pipelines/api/worker/*` using `jobs` directly.

## Debug Query Starting Points

Start from `jobs`:

- `status`
- `job_type`
- `source`
- `business_id`
- `restaurant_id`
- `distributor_id`
- `distributor_name`
- `manifest_path`
- `run_id`
- `attempts`
- `next_attempt_at`
- `last_error_code`
- `last_error_message`
- `metadata`

Then branch by reason:

- unresolved distributor/restaurant: resolution should requeue.
- missing date: metadata should contain held purchases; resolution should insert directly.
- awaiting manual review: parsed-state/finalize routes should be used.
- retryable errors: expect queued/backoff, not review.
- not_an_invoice: likely dismiss/triage.
