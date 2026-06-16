---
name: patty-mobile-agent-debugging
description: Use when debugging or modifying Patty mobile app chat behavior, especially identity/auth confusion, mobile-to-Hermes request routing, session continuity, direct VM routing, or business/user memory leakage.
---

# Patty Mobile Agent Debugging

## When to Use

Use this skill when the user reports Patty mobile app behavior such as:

- Patty thinks the user is the wrong person.
- Mobile Patty answers with stale context from another Pathway user.
- Mobile chat/session continuity is wrong.
- A mobile request reaches Patty but the answer suggests the agent saw the wrong identity, business, or conversation.
- Debugging `/api/patty/mobile/chat`, Hermes direct VM routing, or mobile chat transcript persistence.

## Core Principle

Separate authentication from agent inference. The app can authenticate the correct user while the agent still infers the wrong identity from shared business memory or missing prompt context. Do not collapse those into one sloppy explanation.

## Standard Debugging Flow

0. Verify the code baseline before diagnosing.
   - Fetch first, then compare the active worktree against its tracking branch and `origin/main`.
   - If the mobile branch is behind main, inspect missing commits touching `mobile-app`, `my-app/src/app/api/patty`, `my-app/src/lib/patty`, `my-app/src/utils/patty-hermes.js`, and `my-app/src/middleware.js` before proposing a fix.
   - For mobile identity/session bugs, do not patch on top of a branch missing recent mobile session-history or auth/middleware changes; merge/rebase main or explicitly cherry-pick the relevant commits first.

1. Verify the live mobile auth path.
   - Inspect the mobile Bearer-token middleware path.
   - Confirm the token resolves to the expected Supabase auth user and `users` row.
   - In Pathway web, this usually means checking `my-app/src/middleware.js` and `getUserContext()`.

2. Verify transcript persistence for the exact turn.
   - Query `chat_conversations` for the relevant `session_id` / recent timestamp.
   - Check `user_id`, `business_id`, `channel`, `sender`, and `metadata`.
   - For mobile turns, expect `channel = 'mobile'`, `metadata.source = 'patty-mobile'`, and `metadata.session_kind = 'mobile_chat'`.
   - If the row has the correct `user_id`, the mobile app is not logged in as the wrong person.

3. Inspect what the gateway forwards to Hermes.
   - `mobile-app/src/lib/pattyStream.ts` — request body from native app.
   - `my-app/src/app/api/patty/mobile/chat/route.js` — system/user messages sent to Hermes, headers, session keys, async run payloads.
   - `my-app/src/utils/user-context.js` — selected business and scoped restaurant logic.
   - `my-app/src/middleware.js` — Bearer auth and injected `x-user-context`.

4. Check memory/session scope.
   - Hermes/Supermemory may be scoped by business rather than by mobile user.
   - If current actor identity is not injected into every request, Patty can reuse stale user-profile memory from another user in the same business.

## Identity Bug Fix Pattern

When Patty says the current mobile user is someone else:

1. Add authenticated actor context to every mobile Hermes request as a system/developer message before the user message. The identity must come from server auth (`requireUserContext(request)` / middleware), never from client body fields.

   Include:
   - `user_id`
   - `email`
   - `role`
   - `phone_number` when available
   - selected business id/name
   - accessible restaurant ids when useful

2. Add an explicit instruction:

   Current authenticated actor context is authoritative for the human user's identity. Do not infer the user's name, email, phone, role, or personal identity from long-term memory, business memory, prior conversations, or inferred names when actor context is present.

3. Apply the identity contract to every path that reaches Hermes:
   - sync `/v1/chat/completions`
   - async `/v1/runs`
   - attachments/images/XLSX flows
   - replayed conversation-history payloads

4. Keep business facts in business-scoped memory, but avoid shared user-profile facts unless namespaced per authenticated user. If Hermes user profiles are business-scoped, disable `user_profile_enabled` for Patty business deployments or namespace it per authenticated user.

5. Scope mobile Hermes session keys by `business_id + user_id + session_id`. A business-only key leaks across humans; a business+user key leaks across chats.

6. If the memory/profile is already polluted, clear or correct the stale entry after patching the prompt path.

## Emergency VM identity remediation

When the user explicitly asks for a direct VM fix because Patty is misidentifying them, patch both active identity surfaces, not just one:

1. SSH to the relevant Patty VM and locate the active Hermes home/deployment path.
2. Inspect `memories/USER.md`, `memories/MEMORY.md`, `SOUL.md`, and `config.yaml` without printing secrets.
3. Back up files before changing them with timestamped `.bak.YYYYMMDD_HHMMSS` copies.
4. Put the corrected user identity in `memories/USER.md` with an explicit override that prevents stale shared business memory from identifying the current human as someone else.
5. Add a short deployment-level identity block near the top of `SOUL.md` so startup prompt identity also overrides stale memory.
6. Verify with `grep` that the old incorrect email/name no longer appears as an affirmative identity in active `USER.md` or `SOUL.md`. Negative guards like “do not identify the current user as X” are acceptable.
7. Check health after changes. Restart only if the process caches prompt/memory at startup and the user approved the restart.

Concrete examples live in `references/mobile-identity-bleed.md` and `references/green-collective-will-identity.md`.

## Direct Hermes VM env wiring for mobile chat

When mobile `/api/patty/mobile/chat` should route a business to a dedicated Hermes Patty VM, update pathway-web server-side envs, not the native mobile app binary. The mobile app calls pathway-web; pathway-web owns VM selection and credentials.

Required pathway-web env maps are JSON objects keyed by `business_id`:

- `PATTY_HERMES_DIRECT_URLS`: business ID -> real exe.dev VM URL.
- `PATTY_HERMES_DIRECT_KEYS`: business ID -> the business VM `API_SERVER_KEY` from the business Doppler config.
- `EXEDEV_VM_TOKENS`: business ID -> exe.dev VM HTTPS proxy token scoped to the real VM.

Operational checklist:

1. Verify the real exe.dev hostname with `ssh exe.dev 'ls'`; exe.dev may sanitize names differently from local scripts, especially apostrophes.
2. Verify `ssh exe.dev 'share show <vm>'` points to port `8000` for Hermes api_server. If not, set `share port <vm> 8000`.
3. Generate the exe.dev token for the real VM hostname/name, then test public `/health` with both `Authorization: Bearer <API_SERVER_KEY>` and `X-Exedev-Authorization: Bearer <exe.dev token>`.
4. Patch pathway-web Production and Preview env maps. For Vercel, Preview encrypted envs can be pulled and parsed; Production sensitive envs may pull as empty by design.
5. Patch Vercel maps carefully. The Vercel CLI can be treacherous for JSON map envs: if `vercel env add` via stdin or `--value` appears to succeed but `env pull` shows `""` for Preview/readable vars, do not redeploy that empty value. Use the Vercel API env object IDs and PATCH value-only payloads when needed. For sensitive Production vars, omit `key` in PATCH bodies or Vercel rejects with “cannot change the key of a Sensitive Environment Variable.”
6. Redeploy pathway-web after env changes. Existing serverless functions do not pick up changed env values until redeployed. Use the correct Vercel scope/team (e.g. `--scope pathway-intelligence`) when redeploying an existing production deployment; otherwise the CLI may look in the wrong personal context and fail to find the deployment.
7. For Production encrypted/sensitive envs, `vercel env pull --environment=production` may return empty values by design even after `vercel env ls` shows the keys were created. Do not treat an empty pulled sensitive Production value alone as proof the env update failed; verify readable Preview maps, `vercel env ls`, redeploy, and route/VM probes.
8. Probe `/api/patty/mobile/chat` without auth; `401 Authentication required` is a useful route-liveness check, not a failure.

## Mobile approval UX for Hermes tool consent

When the mobile app needs a way to approve Hermes approval prompts without enabling YOLO mode:

- Add `/approve` as a normal slash command option so users can type/select it.
- Also add a visible approval affordance while Patty is running, because the normal send button often morphs into Stop/Cancel during a run. The approval control must bypass the Stop behavior and send `/approve` through the same chat/composer pathway as a user message.
- Keep it scoped to one-off consent. Do not suggest YOLO as the default for production/customer-facing Patty.
- Verification: run the mobile app typecheck and tests after editing; if dependencies are stale, repair install state, but do not keep unrelated lockfile churn.

## Approval / consent prompts in mobile chat

When adding or debugging approval for Hermes dangerous-command/code-execution gates in Patty mobile:

1. Do not rely on the user knowing slash commands. Provide a visible approval affordance when approval is likely needed.
2. Add `/approve` to the slash-command menu as a fallback, but also surface an explicit button/pill in the chat UI.
3. The approval affordance must not depend only on `thread.isRunning`; some approval failures surface as assistant/error text after the run stops. Show it when the latest assistant text matches approval/consent language such as `/approve`, pending tool/command/code request, `BLOCKED: execute_code`, or dangerous command approval.
4. The button should send `/approve` through the same composer/runtime path used for normal chat, but bypass the running-state send button because that button usually becomes Stop/Cancel during active runs.
5. Keep the UI explicit and legible, e.g. “Approve code” plus a short subtitle like “Sends /approve for the pending request.”
6. Verify with `npm run typecheck` and the mobile test suite after editing. If dependency installation dirties `package-lock.json` without a real dependency change, revert that noise before reporting.

## Common Pitfalls

- Seeing correct `chat_conversations.user_id` and still assuming the app is logged in wrong. That proves the opposite.
- Fixing transcript persistence only. Persistence is not enough; Hermes must receive current actor context.
- Trusting business-scoped memory for user identity. Business memory can describe the restaurant; it must not define who the current mobile user is.
- Replaying conversation history into async runs without also supplying authoritative current actor context.
- Hiding approval behind `/approve` only. The user expects the mobile app to show an actionable approval control when consent is needed.
- Showing approval only while the run is active. Approval prompts can persist as assistant/error text after `thread.isRunning` becomes false.
- Updating the Patty VM/Doppler side but forgetting pathway-web `PATTY_HERMES_DIRECT_URLS`, `PATTY_HERMES_DIRECT_KEYS`, and `EXEDEV_VM_TOKENS`; mobile will still be unable to route to the VM.
- Repointing a mobile-routed business VM's primary exe.dev share from API port `8000` to dashboard port `9119` for dashboard access. Mobile direct-Hermes API calls then hit the dashboard and return HTTP 405. Restore the share to `8000` for chat and expose dashboard separately.
- Showing a mobile `/approve` UI only while `thread.isRunning` is true. Hermes approval text can arrive as an assistant/error message after run state changes; show the approval affordance when the latest assistant text matches approval/consent/`BLOCKED: execute_code` language too.
- Letting non-superadmin mobile context use only `businessId` from `/api/user/context`. That hides VM-enabled secondary businesses. `/api/user/context` should expose the authorized `businesses` list and mobile should filter that list by `/api/patty/vm-businesses`.
- Wiring pathway-web to the scripted VM hostname without verifying exe.dev's real hostname and share port. Wrong hostnames fail DNS; wrong share ports can return exe.dev shell HTML or 503 instead of Hermes JSON.
- Letting Vercel CLI write empty JSON map env values while reporting success. Verify readable Preview maps after updates before redeploying Production.

## Handoff Evidence

When reporting the finding, include:

- The exact files inspected.
- The exact user_id/email observed for the failing turn, if safe to share.
- Whether the transcript row was correct.
- Whether the Hermes forwarded message included authenticated actor context.
- Whether memory/profile scope was business-only or user-namespaced.

## References

- `references/mobile-identity-shared-memory.md` — concrete debugging example where Patty mobile authenticated Akash correctly but answered with Adarsh due to missing actor-context injection and shared business-scoped memory.
- `references/mobile-identity-bleed.md` — original identity-focused runbook for Akash/Adarsh-style cross-user identity bleed, now absorbed under this broader debugging skill.
- `references/green-collective-will-identity.md` — emergency VM identity remediation example for correcting active `USER.md`/`SOUL.md` state.
- `references/mobile-branch-baseline.md` — checklist for deciding whether a stale mobile worktree is missing main changes that matter before debugging or patching Patty mobile.
- `references/mobile-direct-vm-env-verification.md` — concise runbook for verifying per-business Hermes VM routing through pathway-web env maps, Vercel redeploy scope, production encrypted env pitfalls, and unauthenticated mobile route liveness.
- `references/mobile-approval-and-business-visibility.md` — mobile `/approve` affordance rules, Hermes approval prompt detection, non-superadmin VM-enabled business visibility fix, and 405 diagnosis when dashboard shares steal the API URL.
