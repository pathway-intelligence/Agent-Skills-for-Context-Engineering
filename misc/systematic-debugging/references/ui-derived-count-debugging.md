# UI Derived Count Debugging: Badge Counts vs Filtered Views

Use this when a UI badge/header count disagrees with the currently selected view, especially when the page combines persisted records with client-side or "virtual" items.

Session pattern:
- `/issues` had triaged issues from `/api/issues` plus client-side virtual purchase/invoice issues from `usePurchaseIssues`.
- The Open tab badge was derived by `BriefingHeader` from `summary.status_counts.open + extraOpenCount`.
- When switching to the high-priority view, `extraOpenCount` was passed as `0` and `usePurchaseIssues` was disabled because the hook was gated on `view === "open"`.
- Result: the Open badge on the high view showed only triaged open issues, not triaged + virtual open issues.

Debugging checklist:
1. Identify every source feeding the displayed count: API summaries, local state, virtual/client-only records, filters, pagination.
2. Separate display membership from badge accounting. A virtual item may not render in a filtered view, but its count may still belong to another tab's badge.
3. Trace both the producer and consumer gates:
   - Hook/query `enabled` conditions.
   - Props passed to header/badge components.
   - Pure derivation helpers that combine counts.
4. Check adjacent views. If `open` and `high` are both open-issue views, keep open-count inputs available while `high` is active. Do not leak those inputs into handled/resolved views.
5. Fix the narrow boundary that dropped the count. Avoid broad fixes like keeping unrelated data enabled for every view.
6. Add or run the smallest available regression test around the pure count helper. If the bug is wiring rather than derivation, still verify the helper rules and inspect the container diff.

Minimal fix shape from this case:
```js
const purchasesEnabled = (view === "open" || view === "high") && !userLoading && selectedRestaurantId !== null

<BriefingHeader
  extraOpenCount={view !== "handled" ? filteredPurchaseIssues.length : 0}
/>
```

Pitfall:
- Do not blindly set `extraOpenCount={filteredPurchaseIssues.length}` for all views. Handled/resolved views are different semantic buckets; virtual open issues should not affect them.
