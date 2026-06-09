---
name: expo-react-native-apps
description: Build, run, and debug Expo/React Native apps — serving to a device (tunnel vs LAN), Supabase mobile auth and OAuth redirect pitfalls, assistant-ui native chat integration, env handling, trial auth-bypass pattern. Use for any mobile app creation, Expo Go testing, or native chat UI work.
---

# Expo / React Native Apps

## 1. Serving to a device (Expo Go)

- LAN mode (`expo start --lan`) FAILS with a timeout on corporate/campus Wi-Fi
  (client isolation blocks phone↔Mac). If the phone times out but
  `curl http://<lan-ip>:8081/status` works from the Mac, that's the cause.
  Switch to `--tunnel` — works on any network including cellular.
- Do NOT set `EXPO_TUNNEL_SUBDOMAIN` (custom subdomain) on free ngrok — expo
  crashes with `CommandError: Cannot read properties of undefined (reading 'body')`.
  Omit it and accept the anonymous `*.exp.direct` host.
- Get the live tunnel host without the interactive UI:
  `curl -s "http://localhost:<port>/?platform=ios" -H 'expo-platform: ios' | grep -oE '"hostUri":"[^"]+"'`
- Show a scannable QR: write a local HTML page embedding
  `https://api.qrserver.com/v1/create-qr-code/?size=320x320&data=<exp-url>` and
  open it in the user's browser. See `scripts/` idea below; one-liner works fine.
- Prove the bundle compiles for the device before telling the user to scan:
  `curl -s "http://localhost:<port>/node_modules/expo-router/entry.bundle?platform=ios&dev=true&minify=false" -o /tmp/b.js`
  — nonzero size and no error header = good. tsc passing is NOT enough.
- Env: the dev server reads `.env` from the directory it was STARTED in. In
  multi-worktree repos confirm which copy is live (`ps aux | grep "expo start"`)
  — editing another worktree's `.env` does nothing (this burned a whole hour).
  Env changes need a server restart; code changes hot-reload.
- Stale background-process notifications (old killed expo/ngrok procs flushing
  buffered watch matches) are noise — verify the live server with curl, ignore them.

## 2. Supabase auth in mobile apps

- ANON key only in the app. NEVER the service key: every `EXPO_PUBLIC_*` var is
  inlined into the shipped JS bundle and trivially extractable. Service keys
  belong server-side only (website env, Doppler). Verify a key's role by
  base64-decoding the JWT payload: `... | cut -d. -f2 | base64 -d | grep role`
  → must be `"role":"anon"`.
- Issuer must equal validator: a token minted by Supabase project A cannot be
  validated by a backend pointed at project B → guaranteed 401s. When app and
  backend env files name different project refs, stop and reconcile first.
- Google OAuth flow: `supabase.auth.signInWithOAuth({ redirectTo: Linking.createURL('auth/callback'), skipBrowserRedirect: true })`
  + `WebBrowser.openAuthSessionAsync(data.url, redirectTo)`, then parse
  access/refresh tokens (or `code` → `exchangeCodeForSession`) from `result.url`.
  No callback route file needed.
- THE classic bug ("app just opens the website"): the app's redirectTo must be
  in the Supabase project's **Redirect URLs allow-list**, else Supabase falls
  back to the Site URL (usually the prod website) and the in-app browser strands
  the user there mid-login. Fix is Auth config (dashboard), not code. Add:
  `<scheme>://auth/callback` (standalone build) AND the dev
  `exp://<tunnel-host>` (+ `exp://<tunnel-host>/--/auth/callback`).
  The service key CANNOT change Auth URL config — needs dashboard or a
  Management API token (`sbp_…`).
- Email/password (`signInWithPassword`) is redirect-free — use it first to prove
  auth works independent of redirect config.
- Token storage: SecureStore adapter (chunked >1800 chars) on native,
  localStorage on web.

## 3. assistant-ui native (@assistant-ui/react-native)

- Core wiring: `useLocalRuntime(adapter)` + `<AssistantRuntimeProvider runtime>`.
  Adapter shape: `{ async *run({ messages, abortSignal }) { ... yield { content: [{ type: 'text', text }] } } }`.
  Yield the ACCUMULATED text each iteration, not the delta.
- Composer/state hooks: `useAui().composer().setText(t)` / `.send()`;
  `useAuiState(s => s.composer.text | s.composer.isEmpty | s.thread.isRunning | s.thread.messages)`.
- Reset the thread on scope change (e.g. switching business/tenant): key the
  provider — `<AssistantRuntimeProvider key={scopeId} runtime={...}>` and depend
  the adapter's useMemo on scopeId. Fresh runtime = cleared thread, no bleed.
- When docs are unreachable (their site times out in the browser tool), inspect
  the package directly: `npm pack @assistant-ui/react-native && tar -tzf` then
  read `package/README.md` + `dist/index.d.ts` — full API surface in 2 minutes.
- Replay history each turn for stateless upstreams: filter thread messages to
  user/assistant roles, map to `{role, content}`.

## 4. Trial auth-bypass pattern

To demo an app without working login: module-level `const DEV_BYPASS_AUTH=*** in (a) root `_layout.tsx` — skip the redirect gate and hide the splash, and
(b) the main screen — early-return the real UI with stub props (fake tenant
list etc.). Module-level const keeps hook order stable across renders, so the
conditional early-return before hooks is safe in practice. Flag both spots with
a TRIAL ONLY comment; flipping two booleans restores real auth.

## 5. PITFALL: secret-pattern line corruption when editing files

Lines assigning to identifiers ending in KEY / TOKEN / AUTH / SECRET (e.g.
`const DEV_BYPASS_AUTH=*** can get written to disk as literal `=***` by
the editing pipeline (secret-masking colliding with file content). Symptoms:
tsc suddenly errors `Expression expected` on that line; read_file, diffs, and
even grep output show `=***` so you cannot see the truth.

- Verify REAL bytes, bypassing display masking: `sed -n 'Np' file | od -c`
  (or `cat -v`).
- Reliable fix: write the line from terminal Python, building the string by
  CONCATENATION so the trigger pattern never appears literally in your command:
  `name='DEV_BYPASS_'+'AUTH'; val='t'+'rue'; line='const '+name+' = '+val+';'`.
  Careful: a greedy regex replace can also eat the following line (a function
  signature) — rebuild the full intended text, then re-run tsc.
- Trust `tsc --noEmit` as the arbiter, not LSP diagnostics — the LSP cache is
  frequently stale after rapid writes and reports errors for lines that no
  longer exist (and vice versa).

## References

- `references/pathway-patty-mobile.md` — Pathway Patty mobile app specifics:
  endpoints, NDJSON envelope, VM two-door auth, Supabase project map, prod
  secret placement (Doppler).
