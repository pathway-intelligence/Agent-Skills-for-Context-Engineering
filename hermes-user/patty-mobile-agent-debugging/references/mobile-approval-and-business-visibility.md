# Patty mobile approvals and VM business visibility

Session-derived implementation notes for mobile Patty approval UX and business visibility.

## Approval UI for Hermes `execute_code` / dangerous command prompts

Hermes approval is normally a slash command (`/approve` or `/deny`). In mobile Patty, users should not have to know or type this manually.

Recommended UI behavior:

- Add `/approve` to the slash-command menu.
- Add an explicit approval pill/button near the composer.
- The button must bypass the normal send button behavior, because while Patty is running the main send button often becomes Stop/Cancel.
- The button should send a normal chat message with text `/approve` through the same mobile chat path, preserving `businessId` and `sessionId`.

Visibility rule:

- Show the approval affordance while the thread is running.
- Also show it when the latest assistant/error text looks like an approval prompt or denial, because the run can surface approval text and stop being marked running.

Useful detection patterns include:

- `/approve`
- `pending Hermes tool request`
- `approve pending tool/command/code`
- `consent to running/executing`
- `BLOCKED: execute_code`
- `dangerous command approval`

## Server events route note

The mobile live-events route may translate Hermes run events and can ignore unknown event types. If Hermes emits `approval.request`, do not drop it silently forever. Either translate it into a mobile-visible event/error that trips the approval UI, or ensure the final/error text includes an approval phrase the UI detects.

## VM-enabled business visibility for non-superadmins

Symptom: Patty's Burger Joint or another VM-enabled business is visible to superadmins but not to regular users.

Common cause:

- Mobile calls `/api/user/context` for regular users.
- The API returns only a single primary `businessId` even though `userContext.businessIds` contains multiple authorized businesses.
- Mobile filters only that one business against `/api/patty/vm-businesses`, so VM-enabled secondary businesses disappear.
- Superadmins do not hit this because mobile calls `/api/businesses` for them and then filters the full list.

Fix pattern:

1. Backend `/api/user/context` should return a `businesses` array for the authenticated user's authorized `userContext.businessIds`, with `{ business_id, business_name }`.
2. Mobile `usePattyContext` should use that authorized list for non-superadmins, then filter it to VM-enabled ids from `/api/patty/vm-businesses`.
3. Keep the old single `businessId/businessName` fallback for compatibility.
4. Do not make `/api/businesses` available to regular users just to fix mobile; that endpoint is intentionally superadmin-only.

If a business still does not show after this code path is fixed, verify the user's actual `user_restaurants` rows include that business. Then it is an access assignment issue, not UI.

## 405 pitfall when testing approval/mobile chat

If mobile `/api/patty/mobile/chat` suddenly returns 405 after dashboard work, check whether the business's exe.dev URL was repointed from Hermes API port 8000 to dashboard port 9119. Mobile direct-Hermes routing uses that URL for API calls; the dashboard server will return 405 for Hermes API routes. Restore the share to port 8000 for chat, and use a separate dashboard URL/exposure.
