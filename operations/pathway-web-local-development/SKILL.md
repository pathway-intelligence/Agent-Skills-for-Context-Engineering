---
name: pathway-web-local-development
description: "Use when setting up, running, or troubleshooting pathway-web locally: Herdr worktrees, .env.local wiring, Next dev servers, localhost versus 127.0.0.1, Supabase Google OAuth redirects, and login/recovery redirect bugs."
license: UNLICENSED
---

# pathway-web-local-development

Use this for Pathway web local development problems, especially when the user asks to start a local server, symlink/copy env files, debug login redirects, or make localhost auth behave like the deployed app without accidentally using production URLs.

## Operating principles

- Verify the exact worktree and app directory before changing anything: `git rev-parse --show-toplevel`; Next commands usually run from `<repo>/my-app`.
- Do not blindly symlink `.env.local` from another worktree. First inspect URL-bearing variables while masking secrets: `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_APP_URL`, `GOOGLE_REDIRECT_URI`, OAuth redirect variables, Supabase URL/redirect settings.
- If a candidate env contains deployed/prod URLs such as `workwithpathway.com`, it can make localhost auth fall back to production. In that case, do not mutate the shared source env. Break the symlink and create a private per-worktree `.env.local` copied from the source with only the local-hostile URL variables removed or overridden.
- Restart the Next dev server after any env change; Next reads env at startup.
- Use the host the user intends to open. If the user says localhost, run and verify `http://localhost:<port>`, not `127.0.0.1`. OAuth allow-lists treat `localhost` and `127.0.0.1` as different origins.
- Do not commit env files, symlinks, package-lock churn, node_modules, or local artifacts unless explicitly asked.

## Local auth redirect debugging

When login on localhost redirects to `workwithpathway.com`, check in this order:

1. Inspect `.env.local` without dumping secrets. Print only URL/SITE/REDIRECT/SUPABASE-related keys and mask keys/tokens.
2. Look for prod URL variables, especially `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_APP_URL`, and Google/OAuth redirect URI variables.
3. Inspect `src/app/login/actions.js` for `signInWithOAuth` and `redirectTo` construction.
4. Inspect `src/app/auth/callback/route.js` for the final `NextResponse.redirect` destinations.
5. Check whether Supabase email templates use `{{ .SiteURL }}` directly; if so, reset/recovery/invite links are governed by Supabase Auth Site URL, not only by local env.

## Supabase Google OAuth model

Google OAuth is mediated by Supabase:

1. The local app calls `supabase.auth.signInWithOAuth({ provider: 'google', options: { redirectTo } })`.
2. Supabase returns an authorize URL.
3. Browser goes to Supabase, then Google.
4. Google returns to Supabase.
5. Supabase redirects back to the app callback only if the exact `redirectTo` origin/path is allowed.

If Supabase rejects or ignores the callback URL, it can fall back to the Supabase Auth Site URL. That is why a local app can unexpectedly land on `workwithpathway.com`.

## Common root causes

- Local `.env.local` is symlinked to a prod-ish env containing `NEXT_PUBLIC_SITE_URL=http://workwithpathway.com`.
- Supabase Auth Site URL or templates use `{{ .SiteURL }}`, sending recovery links to the dashboard-configured site URL rather than localhost.
- The app derives OAuth protocol from headers and defaults to `https`; on localhost this can produce `https://localhost:<port>/auth/callback` when the dev server is plain HTTP.
- Supabase redirect allow-list lacks the exact local callback, e.g. `http://localhost:<port>/auth/callback`.

## Fix pattern

For local-only development:

- Prefer a local private `.env.local` over a symlink when the source env contains deployed URL variables.
- Remove or override local-hostile URL variables:
  - `NEXT_PUBLIC_SITE_URL=http://localhost:<port>` or omit if not needed.
  - `NEXT_PUBLIC_APP_URL=http://localhost:<port>` or omit if not needed.
- Add exact local callback URLs in Supabase Auth redirect allow-list:
  - `http://localhost:<port>/auth/callback`
  - `http://127.0.0.1:<port>/auth/callback` only if the user actually opens that host.
- If patching code, make local protocol explicit rather than defaulting every missing `x-forwarded-proto` to `https`.
- Restart the dev server and verify `/login`, `/auth/callback`, and the target route return HTTP 200 on the intended host.

## Session-derived reference

See `references/local-auth-env-redirects.md` for a concise incident checklist based on a Pathway web localhost OAuth redirect issue involving a copied/symlinked prod-ish env.
