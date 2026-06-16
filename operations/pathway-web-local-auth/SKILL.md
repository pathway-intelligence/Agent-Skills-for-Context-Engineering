---
name: pathway-web-local-auth
description: Use when setting up or troubleshooting pathway-web local auth/login redirects, especially Supabase Google OAuth, localhost versus 127.0.0.1, worktree .env.local wiring, and unexpected redirects to workwithpathway.com.
license: UNLICENSED
---

# pathway-web-local-auth

Use this for Pathway web local login/auth problems: Google OAuth redirect loops, password reset/recovery links landing on production, `.env.local` symlink mistakes, and Next dev server origin mismatches.

## Rules before touching anything

1. Verify exact repo and app directory. Next commands usually run from `<repo>/my-app`.
2. Do not blindly symlink `.env.local` from another worktree. Inspect URL-bearing variables first while masking secrets:
   - `NEXT_PUBLIC_SITE_URL`
   - `NEXT_PUBLIC_APP_URL`
   - `GOOGLE_REDIRECT_URI`
   - `NEXT_PUBLIC_SUPABASE_URL`
3. If a source env contains deployed URLs like `workwithpathway.com`, do not mutate that shared source env. Break the symlink and create a private per-worktree `.env.local` with local-hostile URL vars removed or overridden.
4. Restart the Next dev server after env changes; env is read at startup.
5. Use `localhost`, not `127.0.0.1`, for this user unless specifically asked otherwise. OAuth allow-lists treat them as different origins.

## Supabase Google OAuth model

Google OAuth is mediated by Supabase:

1. The app calls `supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo } })`.
2. Supabase returns an authorize URL containing `redirect_to`.
3. Browser goes to Supabase, then Google.
4. Google returns to Supabase.
5. Supabase redirects to the app callback only if that exact callback is allowed. If not, it can fall back to Supabase Auth Site URL, e.g. `workwithpathway.com`.

## Debug sequence for “localhost redirects to workwithpathway”

1. Inspect local env. If `NEXT_PUBLIC_SITE_URL` or `NEXT_PUBLIC_APP_URL` points to workwithpathway, fix local env first.
2. Inspect `src/app/login/actions.js` for `redirectTo` construction. Localhost must use `http`, not default to `https` when `x-forwarded-proto` is absent.
3. Generate the Supabase OAuth URL directly and inspect its `redirect_to` query param:
   - If it already contains `workwithpathway.com`, the app/env is sending poison.
   - If it contains `http://localhost:<port>/auth/callback?...` but the browser still lands on prod after Google, Supabase allow-list/Site URL fallback is the culprit.
4. Compare against known working local envs/ports. In Pathway web, existing Patty local envs commonly use `http://localhost:8081`; if `localhost:3007` fails, try `localhost:8081` before deeper changes.
5. Verify with `curl -I http://localhost:<port>/login` and hand off the localhost URL only after HTTP 200.

## Durable local fix pattern

- Private per-worktree `.env.local`.
- Prefer existing known-good local origin when available:
  - `NEXT_PUBLIC_SITE_URL=http://localhost:8081`
  - `NEXT_PUBLIC_APP_URL=http://localhost:8081`
- Start dev server on the same origin:
  - `npm run dev -- --hostname localhost --port 8081`
- Supabase Auth redirect allow-list must include the exact callback:
  - `http://localhost:8081/auth/callback`
- Keep `127.0.0.1` out of handoffs unless the user explicitly wants it.

## References

- `references/localhost-oauth-redirects.md` — concise checklist and session-derived notes for diagnosing Pathway local auth redirects.
