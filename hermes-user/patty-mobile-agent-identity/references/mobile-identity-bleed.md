# Mobile identity bleed: Akash/Adarsh pattern

## Symptom

A correctly authenticated Patty mobile user asked “what’s my name?” and Patty answered with another Pathway user’s name.

## What proved it was not login

Recent `chat_conversations` rows showed the affected mobile messages were stored under the correct authenticated user id/email. The wrong name appeared only in the assistant response. That means the app/middleware auth path was correct, but the agent was not given the authenticated actor identity.

## Root cause pattern

`/api/patty/mobile/chat` validated the mobile bearer token and saved transcripts with the correct `user_id`, but forwarded only user content to Hermes:

```js
const messages = []
if (pageContext) messages.push({ role: 'system', content: ... })
messages.push({ role: 'user', content: effectiveMessage })
```

Hermes/Patty memory was business-scoped. Another user had used the same business-scoped Patty VM earlier, so the agent fell back to shared memory/profile and misidentified the current human.

## Fix pattern

Add a server-derived identity system message before page context and user content:

```js
messages.push({
  role: 'system',
  content: buildAuthenticatedMobileUserContext({ userContext, pattyUserContext, phoneNumber }),
})
```

The message should include user id/email/role/phone/business/restaurants and explicitly say the server-verified authenticated user overrides memory and prior conversations.

Apply to both:

- `/v1/chat/completions` via `messages`
- `/v1/runs` via `input`

## Memory hardening

For business-scoped Patty deployments, set Hermes generated config to keep business memory but disable global user profile memory:

```yaml
memory:
  memory_enabled: true
  user_profile_enabled: false
```

If per-user profile namespaces become available, use those instead of disabling profiles globally.

## Verification

Targeted tests should assert:

- first Hermes message is a system identity message
- second Hermes message is the user content
- async runs use the same identity message
- attachment and image flows keep the same ordering

## Cleanup note

This forward-fix prevents future bleed. Existing polluted profile/memory entries may still exist in Supermemory or local profile stores; clean them separately if the deployment has access.
