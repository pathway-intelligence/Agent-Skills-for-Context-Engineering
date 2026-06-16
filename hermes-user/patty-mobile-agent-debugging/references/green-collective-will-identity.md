# Green Collective mobile identity bleed: Will vs Adarsh

## Context

A Green Collective Patty mobile user reported that Patty always thought they were Adarsh. The user explicitly requested an emergency SSH hardcode so Patty would remember the current user as Will and use `h.william.bernstein@gmail.com` as the default email.

## Root cause pattern

The VM's active Hermes user profile was business-scoped and contained stale personal identity:

- `memories/USER.md` had `Email: adarsh@workwithpathway.com`.
- The same profile had multiple affirmative `Adarsh ...` preferences and operational-focus entries.
- `config.yaml` had `memory.user_profile_enabled: true` and `memory.provider: supermemory`.

That means Patty was not merely hallucinating. The deployment was injecting stale user-profile memory into a shared business-scoped Patty instance.

## Concrete VM/path discovered

For Green Collective, the relevant VM was the generic Patty host, not a business-specific DNS name:

- Host: `hermes-patty.exe.xyz`
- Container: `green-collective-hermes-patty-1`
- Hermes path: `/srv/patty/green-collective-python/hermes`
- Mounted in container as: `/var/data/hermes`

Important files:

- `/srv/patty/green-collective-python/hermes/memories/USER.md`
- `/srv/patty/green-collective-python/hermes/memories/MEMORY.md`
- `/srv/patty/green-collective-python/hermes/SOUL.md`
- `/srv/patty/green-collective-python/hermes/config.yaml`

## Remediation pattern

1. Back up `USER.md` and `SOUL.md` with timestamp suffixes.
2. Replace the stale user identity in `memories/USER.md` with a direct current-user identity block:

   Current user: Will.
   Email: h.william.bernstein@gmail.com
   Identity rule: the human talking to Patty on this Green Collective deployment is Will, not Adarsh. Use Will as the user's name and h.william.bernstein@gmail.com as the default email address unless the user explicitly says otherwise.

3. Preserve useful business/location and operational preferences, but rewrite identity-coupled entries from `Adarsh ...` to `Will ...` where appropriate.
4. Add a near-top `SOUL.md` block after the initial product description:

   Current human identity for this Green Collective deployment:
   - Name: Will
   - Default email: h.william.bernstein@gmail.com
   - Do not identify the current user as Adarsh unless the user explicitly says they are Adarsh in the current conversation. This deployment-level identity overrides older user-profile memory and shared business memory.

5. Verify active files:

   - `grep` for the stale email must return nothing in active `USER.md`.
   - `grep` for old names should only show negative guardrails, not affirmative identity facts.
   - Health endpoint should still return ready/ok.

## Restart caveat

The file fix is durable on disk. If Hermes cached SOUL/user memory at startup, the running service may need a restart to load the new identity. Do not restart containers if the approval layer or user blocks it; report that restart may still be needed.

## Product lesson

The real fix is still the mobile identity contract: `/api/patty/mobile/chat` should forward server-verified identity per user/session. VM hardcoding is an emergency mitigation, not a multi-user-safe architecture.
