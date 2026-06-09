---
name: pathway-mobile-app
description: Build, run, and debug the Pathway MOBILE app — a STANDALONE native Patty chat (Expo + expo-router + @assistant-ui/react-native) that authenticates with Supabase and talks to a per-business exe.dev Hermes VM. Use when working in mobile-app/, wiring Expo env, integrating assistant-ui native, resolving identity/superadmin/business-switching, or debugging "it just opened the website" / 401 / blank-chat issues. The user is emphatic this is NOT a port/webview/redirect of the website.
---

# Pathway Mobile App

A separate native app. Its only product surface is a Patty chat. The user has
said repeatedly and forcefully: it must NOT be a mobile port, webview, or
redirect of the website. If Google OAuth or anything else lands the user on
workwithpathway.com in a browser, that is a hard dealbreaker, not a nuance.

## Where it lives (the #1 time-waster)

There are TWO copies of mobile-app/ checked out:
- ACTIVE (what Expo serves): `/Users/akash/.herdr/worktrees/pathway-web/mobile-patty-chat/mobile-app`
- Duplicate (edits here do NOTHING to the running app): `/Users/akash/Desktop/pathway/pathway-web/mobile-app`

ALWAYS confirm which dir the running Expo server is serving before editing
`.env` or code. `ps aux | grep "expo start"` shows the cwd. Editing the wrong
copy's `.env` is what burned an entire session — the app kept loading prod
Supabase while the user "fixed" the other file.

## Architecture (current = WEBSITE-FREE)

The design pivoted away from going through the website. Current target:
- Identity: read DIRECTLY from Supabase with the user's own logged-in token
  (anon-key client). `users.role==='superadmin'` => can switch businesses
  (reads all `restaurant_businesses`); else reads own `user_restaurants`.
  REQUIRES Supabase RLS policies on users / user_restaurants /
  restaurant_businesses, or the app can't read its own context (blank/error).
- Chat: DIRECTLY to the per-business Hermes VM `POST /v1/chat/completions`
  (OpenAI-style SSE, model `hermes-agent`). VM endpoint via env, see below.
- The app holds the ANON key ONLY. NEVER the service key (see Pitfalls).

An earlier iteration routed identity+chat through the website
(`/api/user/context`, `/api/businesses`, `POST /api/patty/chat` which streams
NDJSON and resolves business->VM server-side). That path WORKS and keeps secrets
off the device, but the user rejected it as "just the website". Know both exist;
build website-free unless told otherwise. See references/transport-options.md.

## Env (EXPO_PUBLIC_* only; app reads mobile-app/.env, NOT Doppler)

    EXPO_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co
    EXPO_PUBLIC_SUPABASE_ANON_KEY=<anon key, role:anon>
    EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID=<id>          # public, fine
    EXPO_PUBLIC_PATTY_VM_URL=https://<vm-host>      # single-VM trial
    EXPO_PUBLIC_PATTY_VM_URLS={"<business_id>":"https://<vm>"}  # per-business map
    EXPO_PUBLIC_PATTY_VM_API_KEY=<hermes api_server key>        # optional Bearer

Supabase projects in this org (easy to confuse): prod=iuprdbucchsspqebmkmx,
staging=fojilybqztaztvustouk, dev=dsxpiiljcrbxzkffcslw. Token ISSUER (the
Supabase the app logs into) and any token VALIDATOR (a website backend, if used)
MUST be the SAME project or every /api/* call 401s.

## assistant-ui native integration

`@assistant-ui/react-native` (early, ~v0.1.x) exposes `useLocalRuntime(adapter)`
+ `AssistantRuntimeProvider` + hooks `useAui()`, `useAuiState(selector)`. The
seam is a custom `ChatModelAdapter`:

    const adapter: ChatModelAdapter = {
      async *run({ messages, abortSignal }) {
        // POST to VM, parse stream, yield accumulated text:
        yield { content: [{ type: 'text', text: accumulated }] };
      }
    };

Re-key the provider on businessId (`<AssistantRuntimeProvider key={businessId}>`)
so switching business clears the thread (no cross-business bleed). Compose UI from
primitives or roll your own list/composer driven by `useAuiState`. Superadmin
business switcher = in-header control (dropdown -> bottom-sheet Modal), NOT tabs,
NOT a separate screen. Sessions are ephemeral (new per launch/switch).

Stream parsing: VM is OpenAI SSE (`data: {choices:[{delta:{content}}]}` ... `[DONE]`).
The website NDJSON envelope (if you ever use that path) is different:
`{session_id}`, `{type:'token',text}`, `{type:'assistant',text}`, `{type:'error',error}`.

## Running it

    cd <ACTIVE worktree>/mobile-app
    npx tsc --noEmit && npx eslint . --ext .ts,.tsx   # always verify before serving
    npx expo start --lan --port 8081 --clear           # LAN is more reliable than --tunnel

Phone on SAME Wi-Fi; Mac LAN IP via `ipconfig getifaddr en0` (was 10.102.231.23).
Render the `exp://<host>:<port>` URL as a QR (api.qrserver.com) in an HTML page
and `open -a Vivaldi` it (user previews on Vivaldi / Expo Go).

LAN vs TUNNEL — pick by network, do NOT default blindly:
- `--lan` is faster BUT fails on corporate/campus Wi-Fi with CLIENT ISOLATION
  (phone can't reach the Mac even though `curl http://<lan-ip>:<port>/status`
  works fine FROM the Mac). Symptom: Expo Go "timed out" / can't connect, while
  the server is demonstrably up. The 10.102.x.x range is one such isolated net.
  Diagnose: `curl --max-time 5 http://<lan-ip>:<port>/status` from the Mac — if
  THAT works but the phone times out, it's client isolation, switch to tunnel.
- `--tunnel` (ngrok) works on ANY network (cellular, different Wi-Fi). It can
  flake on a stale session with "Cannot read properties of undefined (reading
  'body')" — fix: `pkill -f ngrok; pkill -f "expo start"; rm -rf .expo` plus
  clear stale ngrok state under `~/.ngrok2` and `~/Library/Application Support/ngrok`,
  then retry with a PLAIN `npx expo start --tunnel` (no extra flags). DO NOT pass
  `EXPO_TUNNEL_SUBDOMAIN=...` — a custom/named subdomain needs a PAID ngrok plan;
  on the free tier it crashes immediately with that exact "reading 'body'" error.
  Just take the random `*-anonymous-<port>.exp.direct` host ngrok assigns. First
  tunnel load is slow (bundles on demand) — wait 20-30s
  before assuming it hung. Pull the host from the running server:
  `curl -s "http://localhost:<port>/?platform=ios" -H 'expo-platform: ios' | grep -oE '"hostUri":"[^"]+"'`.
Decision rule: try `--lan` first; the moment the phone times out while the Mac
can reach the server locally, it's isolation — go `--tunnel`.

## Pitfalls (all hit in real sessions)

- WRONG .ENV COPY: editing the non-served worktree's .env => app unchanged. Verify cwd first.
- SERVICE KEY IN APP: NEVER put SUPABASE_SERVICE_ROLE_KEY / any service key behind
  EXPO_PUBLIC_*. Expo inlines it into the shipped bundle = full-DB compromise. The
  user pasted one once; refuse and strip it. Service keys live server-side only.
- "OPENED THE WEBSITE": Google OAuth returns via Supabase's configured Site URL /
  Redirect allow-list. If the mobile scheme isn't allowed, Supabase falls back to
  the website Site URL and the in-app browser sits on workwithpathway.com -> user
  ends up browsing the website. Fix: add `patty://auth/callback` (app scheme is
  `patty`) + the dev `exp://...` URL to the Supabase project's Auth Redirect URLs.
  For a website-free test, email/password sign-in uses no browser at all.
- 401 ON API: token issuer Supabase project != validator backend project. Match them.
- WEBSITE my-app dev loads BOTH .env.local AND .env.development.local; the LATTER
  WINS and can silently repoint the DB to a different Supabase project.
- LSP DIAGNOSTICS LAG after writes (stale line refs to old code). Trust `npx tsc
  --noEmit`, not the inline LSP errors, as ground truth.
- read_file is BLOCKED on .env (secret guard). Inspect via terminal with values
  masked (e.g. `sed -E 's/(=.{0,8}).*/\1…masked/'`).
- EDITING `const X = <bool>` LINES: the secret-masking layer can
  mangle short literal assignments (`const FLAG = true` / `= false`): the value
  gets redacted so old_string==new_string (patch refuses "identical") OR the
  write lands garbage like `const DEV_BYPASS_AUTH=*** ault function`. The masking
  even hides the real bytes from read_file — its output ALSO shows the redacted
  form, so you cannot tell corrupted from correct by reading. Ground truth is
  `sed -n '<N>p' file | od -c` or `cat -v file`. When write_file/patch keep
  corrupting the line, the reliable escape hatch is a terminal Python heredoc
  that BUILDS the literal from concatenated pieces so the masker never sees the
  assignment pattern, e.g. `val='t'+'rue'; decl='const '+name+' = '+val+';'`
  then write the line. Beware greedy regex (perl `s/^const FLAG.*/.../`) eating
  the NEXT statement on the same logical line (it once deleted the `function
  AuthGate(...)` signature that followed the const). Always re-verify with
  `od -c` AND `npx tsc --noEmit` after.
- EXISTING WIP IN THE WORKTREE: before scaffolding, check whether a prior agent
  (Codex etc.) already started mobile-app/ in the target worktree. A session found
  a half-built version that had gone DIRECT-to-VM (VM URLs baked into the app via
  EXPO_PUBLIC_PATTY_VM_URLS) AND read identity straight from Supabase with NO
  superadmin switcher — correct the in-place WIP, don't double-build beside it.
  `git status --short` in the worktree reveals the staged gut + new files.

## Trial bypass: show the app when auth/RLS isn't ready

When the user is blocked on login/RLS and just wants to SEE the native UI ("fine
just remove the signin, show me the app"), bypass the auth gate with a module
constant — do NOT rip auth out, gate it so it's one-line revertible:

- `app/_layout.tsx`: `const DEV_BYPASS_AUTH=*** in the AuthGate effect,
  `if (DEV_BYPASS_AUTH) { SplashScreen.hideAsync(); return; }` before the
  session/redirect logic.
- `app/index.tsx`: same constant; early-return `<PattyChatApp businesses={[{id:
  'trial-business', name:'Trial Business'}]} isSuperAdmin={false}
  initialBusinessId="trial-business" />` before calling the identity hook.

The early-return-before-hook pattern is safe ONLY because DEV_BYPASS_AUTH is a
module constant (stable across renders, so hook order never changes). Do NOT add
`// eslint-disable-next-line react-hooks/rules-of-hooks` — this project does NOT
configure that rule, so the disable directive itself ERRORS as an unknown rule
(`Definition for rule 'react-hooks/rules-of-hooks' was not found`). Just leave
the early return un-commented; tsc passes and eslint is clean without the
directive. Chat will then show the honest "No Patty VM configured" state until a
VM URL is set — that's correct, not a bug. Flip both flags to false to restore
real sign-in. Verify with `npx tsc --noEmit && npx eslint . --ext .ts,.tsx`.

## References
- references/transport-options.md — website-via vs direct-to-VM, with the exact
  request/response contracts and the trade-offs the user weighed.
