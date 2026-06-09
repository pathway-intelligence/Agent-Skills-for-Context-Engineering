# Pathway `/reports` shadCN UI redesign verification pattern

Session pattern worth reusing for UI-only Pathway page updates:

- Scope: redesign an existing client component while preserving its existing API-backed behavior.
- Example shape: `/reports` became a reporting hub with two prominent full-width sections: `Recurring reports` and `My generated reports`. Avoid the vague label `Report archive` unless the backend truly stores shared business-level artifacts.
- If the user says summary stats are too heavy, remove the card chrome instead of restyling the cards. Use a lightweight inline stats strip and drop bottom/helper text that repeats the obvious. Bloody garnish belongs in the bin.
- Keep the design system boring and consistent: reuse existing shadCN primitives (`Card`, `Table`, `Tabs`, `Badge`, `Button`, `Dialog`, `DropdownMenu`) instead of custom CSS garnish. For dense report rows, tables beat cramped side-card lists.
- Before writing code, inspect the existing component, nearby UI primitives, existing API routes, and any already-built helper components for the related behavior. In the reports case, that meant scheduled report routes plus Patty workspace file list/preview/download flows.
- Generated-report delete is a real backend action, not just hiding a row: add a scoped storage helper (e.g. `deleteWorkspaceFile()`), wire a DELETE handler on the workspace files route using the same auth/business/user scoping as GET, then refresh the list after a confirmation dialog.
- Verification that was enough without adding test deps:
  - `npm run lint -- --file src/components/reports/reports-list.jsx`
  - `npm run build`
  - identify the correct running worktree port with `lsof`/process listing when multiple Next dev servers exist
  - `curl http://localhost:<port>/reports` and require HTTP 200
- Do not treat raw HTML string absence as proof the client UI failed. Hydrated client-component text may not be present in the server HTML.
- If the browser harness is unavailable, say that directly. Do not install Playwright/jsdom or claim a visual pass unless the task explicitly asks for browser test infra.

Use this as a concrete reference for the broader `UI-only shadCN page updates` guidance in SKILL.md.
