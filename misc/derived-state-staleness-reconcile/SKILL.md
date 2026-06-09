---
name: derived-state-staleness-reconcile
description: "Design and fix systems where DERIVED items (issues, alerts, review-queue rows, recommendations, cached diffs) reference upstream source data and go STALE when that source changes or is deleted. Use when you see ghost/zombie items that linger after their cause is fixed, a worker crashing on a deleted parent (FK violation), or someone asking to 'clean up dead issues' / 'a loop to remove resolved items'. The durable rule: a derived item exists only while its underlying condition still holds — derive it from a live predicate, never trust a stored status to stay true. Covers the predicate design (scope + evidence), the read-time-filter + reconcile-pass pairing, and the false-positive traps that bite loose predicates."
---

# Derived-state staleness & reconcile

A recurring class of bug: an item is DERIVED from some source data — an "issue"
flagged on a SKU/recipe/ingredient, an alert, a review-queue row, a cached diff,
a recommendation — and stored as its own row with a `status`. Then the source
data changes (cost gets filled in, ingredient gets linked, recipe gets deleted)
but NOTHING re-checks the derived item. It lingers as `open`/`active` forever: a
ghost. Symptoms:

- "Why is this issue still showing? I already fixed it."
- A worker crashes with a foreign-key violation processing a deleted parent.
- "Can you make a loop that cleans up the dead/resolved items?"
- Counts/badges inflated by items that are already resolved in reality.

## The core rule

**A derived item exists only while its underlying condition still holds.** Do
not treat a stored `status='open'` as ground truth — re-derive resolution from
the LIVE source data. Resolution is then automatic: provide the missing input →
the condition flips → the item is resolved BY DEFINITION, no human dismissal.

## Two layers, ONE shared predicate

Build a single `is_resolved(item) -> bool` predicate, then call it from two places:

1. **Read-time filter** (instant correctness): when the list is fetched/rendered,
   run the predicate and HIDE already-resolved items. The user never sees a ghost,
   even one second after the fix. Correctness must NOT wait on a batch job.
2. **Reconcile pass** (DB hygiene): a scheduled job (daily is plenty) walks open
   items, runs the SAME predicate, and flips truly-resolved ones to a terminal
   status (`auto_resolved`, stamped `resolved_by='reconcile'` + `resolved_at`).
   Keeps stored state and counts honest.

Same predicate both sides ⇒ the live view and stored state can never disagree on
what "resolved" means. If the two layers live in different languages/repos
(e.g. Python backend reconcile + JS frontend filter), they MUST be kept in sync —
note it loudly in both PRs; a future divergence is a silent correctness bug.

## Predicate design — the part that bites you

The predicate is where the real bugs live. Two hard rules, both learned by
shipping them WRONG first:

### 1. SCOPE the predicate to what the item is actually about — not "any match anywhere"
A loose predicate that resolves on "any related row is now OK" produces
FALSE POSITIVES. Example that shipped broken: a "Cayenne Pepper has no SKU"
issue scoped to a SPECIFIC dish was resolved because the ingredient had a SKU in
SOME OTHER dish (and the match found there was junk — olive oil). The issue
carries the scope (`parent_entity_id` = the dish); the predicate must use it:
resolve only when the ingredient is linked in THAT dish's rows. Measured impact:
the loose rule would close 47, only 19 were genuinely fixed when scoped — 28
false positives that would have silently buried real, unfixed cost problems.

Rule: resolve only when EVERY row in the item's own scope satisfies the
condition (or the scoped entity is gone), never "at least one row anywhere".

### 2. "Entity row gone" ≠ "problem fixed" — distinguish DELETE from REPLACE/RE-UPLOAD
A judgment-type item (e.g. "this recipe uses expensive bottled water") keyed on a
transient row id will resolve if that row id disappears. But the row can vanish
because the parent was RE-UPLOADED/replaced (old rows deleted, new rows inserted
with new ids), not because the concern was addressed. If the re-upload kept the
same problem, blindly closing on "row id missing" silently drops a real issue.
Check: row gone AND parent gone → genuinely deleted, safe to close. Row gone BUT
parent still exists → re-upload; re-evaluate the actual flagged concern against
the NEW rows, don't just close.

### 3. Be CONSERVATIVE — never resolve on uncertainty
Predicate returns: True (resolved), False (still open), or None/unknown. Treat
None, missing-predicate, and any error as STILL OPEN. A false "still open" costs a
human a glance; a false "resolved" hides a real problem. Asymmetric — bias to open.

## Source-side: prevent the ghosts AND the crashes

Beyond the read/reconcile predicate, fix the lifecycle at the source where you can:

- **Cascade / cleanup on delete.** If deleting a parent should remove derived
  rows, use `ON DELETE CASCADE` (or a delete trigger / same-transaction cleanup
  of the queue). CHECK the constraint's actual delete rule first — it may already
  be cascade (`pg_constraint.confdeltype = 'c'`), in which case the gap is
  elsewhere (e.g. an unindexed work QUEUE with no FK that still hands deleted ids
  to a worker). Cascade only cleans EXISTING child rows on delete — it does NOT
  stop a fresh INSERT that references a since-deleted parent (the mid-flight race).
- **Worker resilience for the mid-flight race.** A long-running worker that
  claims (parent_id) then writes a child can hit a FK violation if the parent is
  deleted between claim and write. Re-raise / detect that specific error
  (Postgres `23503`) at the point the DB exception is caught, and SKIP just that
  item — do not let it fail the whole batch, and do not mark it succeeded with
  missing/zero derived data (which then propagates to dependents).
  PITFALL: a broad inner `except Exception:` that logs-and-continues will SWALLOW
  the FK error, so an outer handler intended to catch it becomes DEAD CODE. The
  skip logic must live where the exception is actually caught, or that catch must
  re-raise the FK case.

## Verifying the predicate WITHOUT just mirroring the code

When you write a test/harness to validate "would-close" sets, beware: re-deriving
the same SQL the predicate uses is a TAUTOLOGY — it catches future drift/reverts
but not a flaw baked into both from the start. Genuinely independent checks:
- **Contradiction assertions**: "for every item marked resolved, assert NO
  unresolved evidence exists in its scope" — an invariant, not a re-derivation.
- **Hand-verified fixtures**: pick a few real items, manually establish truth by
  eye (the user did this with Cayenne), record expected verdicts, assert the
  predicate matches. Ground truth, independent of the algorithm.
- Unit tests that pass fake in-memory data give FALSE confidence — they never
  exercise the real DB column shapes (a missing `details` column made a whole
  predicate branch dead code while its unit tests were green). Validate against
  real data shapes too.

## Human-in-the-loop review before trusting a bulk reconcile

Before letting a reconcile auto-close a backlog, generate a self-contained HTML
review page from a READ-ONLY query: per-item card showing the original item, a
"would close because:" line with the PROVEN evidence, current source data, linked
records (invoices etc.), and verdict buttons (Legit / Wrong / Unsure) with a
running tally. Local-only verdicts; nothing written back. This is how the user
caught both predicate bugs above. (See references for the generator pattern.)

## References
- `references/pathway-issue-reconcile.md` — the concrete Pathway implementation:
  the `issues` table shape, the per-issue_type predicates (sku_data, sku_link,
  unit_conversion, recipe_quality, suspicious_quantity_increase), the
  reconcile-script + read-time-filter split across pathway-agents/pathway-web,
  the recipe-cost-worker FK fix, and the HTML review-page generator.
