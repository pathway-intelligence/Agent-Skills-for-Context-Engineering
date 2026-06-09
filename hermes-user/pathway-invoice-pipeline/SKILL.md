---
name: pathway-invoice-pipeline
description: Trace, explain, debug, and modify Pathway invoice ingestion, invoice review queues, and manual invoice upload flows across pathway-agents and pathway-web.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [Pathway, invoices, purchases, review-queue, Supabase, pipeline]
    related_skills: [pathway-web-testing, pathway-patty-hermes, systematic-debugging]
---

# Pathway Invoice Pipeline

Use this skill when the user asks about invoice ingestion, invoice review queues, manual invoice uploads, purchase insertion, missing invoice dates, unresolved distributors/restaurants, or why invoice jobs enter `needs_review`.

## Core Mental Model

Invoice review is not a separate review subsystem. It is mostly `jobs` rows with:

- `status = 'needs_review'`
- `last_error_code = 'needs_review'` or equivalent processor result
- `last_error_message = 'needs_review:<reason>'`
- sometimes parsed invoice payload in `jobs.metadata`

The Next.js review UI queries Supabase directly for those jobs and routes resolution based on the string reason. Don't confuse this with SKU/product review systems that use `audit_drafts`, `review_jobs`, or `sku_match_drafts`.

## Repos and Primary Files

### pathway-agents

Email discovery/classification:

- `data-pipelines/pollers/email/collector.py`
  - Gmail -> Supabase Storage artifacts + `email_data`.
  - Uploads `body.html`, attachments, `links.txt`, and `manifest.json` under `artifacts/email-attachments/{gmail_id}/...`.
- `data-pipelines/pollers/email/classifier.py`
  - Reads `email_data.processed=false`.
  - LLM classifies artifacts as invoice/unknown.
  - Creates/upserts `jobs` rows with `job_type='process_invoice'` and `status='queued'`.

Current worker path:

- `data-pipelines/api/worker/sources/db.py`
  - Polls `jobs` by `job_type` and `status='queued'`.
- `data-pipelines/api/worker/loop.py`
  - Claims jobs, heartbeats, processes concurrently, routes results.
- `data-pipelines/api/worker/store.py`
  - Updates `jobs` status: `completed`, `needs_review`, `failed`, `dlq`, `skipped`, etc.
- `data-pipelines/api/worker/processors/purchases/invoice.py`
  - Downloads artifact, creates RunManager run, uploads file, runs pipeline sync, converts RunState into JobResult.

Pipeline execution:

- `data-pipelines/api/manager.py`
  - `run_pipeline_sync()` chooses parser path vs OCR/LLM path.
  - `finalize_upload()` inserts purchases and handles missing invoice date holds.
- `data-pipelines/api/models.py`
  - `RunStatus`, `RunState`, pipeline schemas.

Beware older/prototype code:

- `data-pipelines/pollers/queue/*`
  - Uses `jobs_queue_state` and `purchases_actual_preview`.
  - Treat as old/local prototype unless the user specifically asks about it.

### pathway-web

Review queue and APIs:

- `my-app/src/utils/invoice-review-jobs.js`
  - Merges unresolved distributor, unresolved restaurant, and missing-date queues.
- `my-app/src/app/api/pipeline-review/jobs/route.js`
  - Lists `jobs.status='needs_review'`, optional `review_type` string matching.
- `my-app/src/app/api/pipeline-review/jobs/missing-invoice-date/route.js`
  - Lists pending missing-date jobs and completed null-date backfills.
- `my-app/src/app/api/pipeline-review/jobs/[jobId]/resolve/route.js`
  - Dismisses, backfills date, inserts held missing-date purchases, or requeues after distributor/restaurant resolution.
- `my-app/src/app/api/pipeline-review/jobs/[jobId]/parsed-state/route.js`
  - Reads/writes parsed manual-review draft data from `jobs.metadata`.
- `my-app/src/app/api/pipeline-review/jobs/[jobId]/finalize/route.js`
  - Finalizes manual-upload review directly into `purchases_actual`.
- `my-app/src/app/api/uploads/invoice/route.js`
  - Manual upload creates urgent `jobs` row with `source='manual_upload'`, `priority=-1`.
- `my-app/src/app/purchases/review/invoices/page.jsx`
  - Unified invoice review queue for distributor/restaurant/date resolution.
- `my-app/src/components/invoice-upload/invoice-review-page.jsx`
  - Manual invoice review/edit/finalize UI.

## How Jobs Enter Review

### Unresolved distributor

Pipeline sets `state.error = 'needs_review:unresolved_distributor'`; worker maps it to `jobs.status='needs_review'`. UI resolves distributor and requeues the job.

### Unresolved restaurant

Pipeline sets `state.error = 'needs_review:unresolved_restaurant'`; worker maps it to `jobs.status='needs_review'`. UI resolves/creates restaurant and requeues the job.

### Not an invoice / no parsed rows

Pipeline sets `state.error = 'needs_review:not_an_invoice'`; worker marks job `needs_review`. This is usually superadmin/internal triage, not the normal user fix flow.

### Missing invoice date

RunManager writes parsed/cleaned purchases into `jobs.metadata` and sets:

- `jobs.status='needs_review'`
- `last_error_message='needs_review:missing_invoice_date'`

Resolution inserts held rows directly from metadata after the user supplies a date; it does not rerun the pipeline.

### Manual upload pause

Manual upload creates a queued urgent job. Worker parses, stores parsed data in `jobs.metadata`, and because `source='manual_upload'` sets `auto_finalize=false`; `ready_to_upload` becomes `needs_review:awaiting_manual_review`. User edits/finalizes in the upload review UI.

## Debugging Workflow

1. Start from `jobs`, not the UI.
   - Check `status`, `job_type`, `source`, `manifest_path`, `run_id`, `attempts`, `last_error_code`, `last_error_message`, `metadata`.
2. If `source='email'`, inspect `manifest_path` and sibling `manifest.json` in Supabase Storage.
3. If `run_id` exists, inspect RunState via the pipeline storage path/service logs rather than assuming UI state is complete.
4. If `status='needs_review'`, classify by `last_error_message`:
   - `unresolved_distributor` -> resolution route requeues.
   - `unresolved_restaurant` -> resolution route requeues.
   - `missing_invoice_date` -> metadata holds purchase rows; resolution inserts directly.
   - `awaiting_manual_review` -> manual upload UI finalizes directly.
   - `not_an_invoice` -> likely dismiss/triage, not normal resolution.
5. Distinguish retry failures from human-review failures:
   - retryable processor failures go back to `queued` with `next_attempt_at`.
   - `error_code='needs_review'` is terminal until user action.

## Pitfalls

- Do not claim invoice review uses `audit_drafts` or `review_jobs`; those are product/SKU review concepts.
- Do not debug current production queue behavior from `data-pipelines/pollers/queue/*` unless explicitly asked; the active API worker uses `data-pipelines/api/worker/*` and `jobs` directly.
- `last_error_message` string matching drives the web review queue. It is brittle but currently real.
- Some classifier/collector `needs_review` states live in `email_data` or run summaries, not in `jobs`, so they may not appear in the main invoice review queue.
- Manual reviewed upload finalization and automated email finalization have different insertion paths: Next.js route vs Python `DataAccess.insert_purchases`.

## References

- `references/invoice-review-architecture-2026-06.md` — concrete session trace of how invoice reviews are currently made, attempted, failed, and surfaced in the queue.
