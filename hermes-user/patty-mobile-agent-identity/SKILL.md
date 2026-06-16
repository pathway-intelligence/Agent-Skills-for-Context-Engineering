---
name: patty-mobile-agent-identity
description: Use when debugging or modifying Patty mobile chat identity, multi-user mobile auth, Hermes forwarding, or cross-user memory/profile bleed.
version: 1.0.0
author: Pathway
license: proprietary
---

# Patty Mobile Agent Identity

Archived after consolidation into `patty-mobile-agent-debugging`. The broader mobile-agent debugging umbrella now contains the identity contract, session-key rule, memory/profile rule, emergency VM remediation guidance, and copied reference files.

## When to use

Use for Patty mobile identity/auth/memory bugs: Patty thinks the mobile user is someone else, answers based on another owner/GM, or `/api/patty/mobile/chat` / Hermes forwarding / memory configuration is being modified.

## Core diagnosis

Do not assume the mobile app logged the user in wrong. Prove it.

1. Check mobile transcript rows in `chat_conversations` for the reported turn.
2. Compare `chat_conversations.user_id` to the expected row in `users`.
3. If the transcript row has the correct user id, auth is not the bug; the bug is almost certainly agent context or memory.
4. Inspect the payload forwarded by `/api/patty/mobile/chat` to Hermes.
5. If the Hermes payload lacks server-verified actor context, Patty can fall back to shared business memory and misidentify the human.

## Required mobile identity contract

Every Patty mobile request forwarded to Hermes must include a server-derived system message before user content. The identity must come from `requireUserContext(request)` / server auth, not the client body.

Include:

- `user_id`
- `email`
- `role`
- `phone_number` when known
- selected business id/name
- accessible restaurant ids

The system message must explicitly state that the authenticated mobile user is the current human talking to Patty; this server-verified identity overrides long-term memory, business memory, prior conversations, and inferred names; Patty must not infer the current user’s personal identity from shared business memory; and Patty must not save or reinforce wrong user-profile memories.

This applies to both sync `/v1/chat/completions` and async `/v1/runs` payloads.

## Memory/profile rule

Patty deployments are often business-scoped. Business memory can be shared; user identity/profile memory cannot. If Hermes user profiles are business-scoped, disable `user_profile_enabled` for Patty business deployments or namespace it per authenticated user.

## Emergency VM hardcode remediation

When explicitly asked for a direct VM fix because Patty is misidentifying someone, patch both identity surfaces:

1. SSH to the relevant Patty VM.
2. Inspect active `memories/USER.md`, `memories/MEMORY.md`, `SOUL.md`, and `config.yaml`.
3. Back up files before changing them with timestamped `.bak.YYYYMMDD_HHMMSS` copies.
4. Put the corrected user identity in `memories/USER.md` with an explicit override preventing stale shared business memory from identifying the current human as someone else.
5. Add a short deployment-level identity block near the top of `SOUL.md`.
6. Verify with `grep` that the old incorrect email/name no longer appears as an affirmative identity in active `USER.md` or `SOUL.md`.
7. Check health after changes; restart only with approval if prompts/memory are cached.

## Session-key rule

Mobile Hermes session keys should be scoped by:

```text
business_id + user_id + session_id
```

A business-only key leaks across humans. A business+user key leaks across chats.

## Test expectations

Add tests proving sync mobile chat, async runs, attachments/images/XLSX flows all send authenticated identity first and user content second; client-provided body data must not override server-derived identity.

## Branch-review pitfall

When deciding whether an old mobile branch has work worth preserving:

- `git log origin/main..HEAD` finds committed branch work not in main.
- `git status --short` finds untracked local/orphan work.
- `HEAD..origin/main` answers what main has that the branch lacks.

## References

- `references/mobile-identity-bleed.md` — Akash/Adarsh identity bleed debugging and fix pattern.
- `references/green-collective-will-identity.md` — concrete emergency VM identity remediation example.
