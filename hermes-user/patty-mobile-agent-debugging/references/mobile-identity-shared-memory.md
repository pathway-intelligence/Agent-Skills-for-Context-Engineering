# Session Reference: Patty Mobile Thinks Akash Is Adarsh

## Symptom

On the Patty mobile app, the user asked why Patty always thinks they are Adarsh. A recent mobile chat turn showed the user asking "Whats my name" and Patty replying "Your name is Adarsh."

## Evidence Pattern

The important discovery was that transcript persistence proved mobile auth was correct:

- Akash user row: `akash@workwithpathway.com`, user_id `5a9f4bbd-4358-4f8f-9158-c8d3b9d8d11c`.
- Adarsh user row: `adarsh@workwithpathway.com`, user_id `d4adf275-2426-4a09-a9b9-119e4c2bc10c`.
- The failing mobile turn was stored in `chat_conversations` under Akash's user_id, `channel = 'mobile'`, `metadata.source = 'patty-mobile'`.
- Patty's wrong answer was in the same mobile session, so the app was not simply logged in as Adarsh.

## Code Path Inspected

Pathway web mobile path:

- `mobile-app/src/lib/pattyStream.ts`
  - Sends `message`, `selected_business_id`, `client_message_id`, optional `session_id`, optional `async`.
  - Does not send a user name/email in the mobile payload.

- `my-app/src/middleware.js`
  - Bearer token auth resolves Supabase auth user.
  - Calls `getUserContext(user.email)`.
  - Injects `x-user-context`.

- `my-app/src/utils/user-context.js`
  - Loads `users` and `user_restaurants`.
  - `getPattyScopedUserContext()` scopes selected business/restaurants.

- `my-app/src/app/api/patty/mobile/chat/route.js`
  - Validates user context and stores transcript with the right user id.
  - Forwards only page context (if any) and the user's message to Hermes.
  - Missing authoritative current actor context in the Hermes messages.

Hermes Patty path:

- `hermes-patty/src/hermes_patty/start.py`
  - Enables memory and user profile.
  - Supermemory container is business-scoped.

- `hermes-patty/src/hermes_patty/config.py`
  - Supermemory tag derives from `PATTY_BUSINESS_ID` + business label.

## Diagnosis

Patty was correctly authenticating Akash, but the agent was not being told that the current authenticated actor is Akash. The Hermes/Supermemory profile was effectively business-scoped, so stale business/user-profile memory from Adarsh could answer identity questions.

## Durable Fix

Patch the mobile chat route to inject authenticated actor context into every Hermes request, before the user message:

```text
Current authenticated mobile user:
- user_id: <userContext.userId>
- email: <userContext.email>
- role: <userContext.role>
- phone_number: <phoneNumber or null>

This authenticated actor context is authoritative for the current human user's identity. Do not infer the user's name/email/role from long-term business memory when this context is present.
```

Then make user-profile memory per-user if supported, or avoid storing current-user identity in a shared business profile. Clear/correct any polluted business-scoped memory entry after the prompt fix lands.
