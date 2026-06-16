---
name: pathway-web-local-dev
description: Use when setting up, running, or troubleshooting pathway-web locally, especially worktree env wiring, local Next dev servers, Supabase auth redirects, and localhost login issues.
license: UNLICENSED
---

# pathway-web-local-dev

Use this for Pathway web local development problems: starting the Next app, wiring `.env.local` in Herdr worktrees, diagnosing localhost login redirects, and keeping local auth behavior from accidentally using production URLs.

## Operating principles

- Verify the exact worktree and app directory before changing anything: `git rev-parse --show-toplevel` and use `<repo>/my-app` for Next commands.
- Do not copy secret env files into worktrees. Prefer symlinking `.env.local` to an existing trusted local env file, then verify the symlink target with `ls -l`.
- After changing or symlinking env files, restart the Next dev server. Next reads env at startup; a live server will keep stale values.
- Verify the live route with an HTTP check before handing off: `curl -I http://127.0.0.1:<port>/<route>`.
- Do not commit env files, symlinks, package-lock churn, or generated local artifacts unless explicitly asked.

## Local auth redirect debugging

When login on localhost redirects to `workwithpathway.com`, check these in order:

1. Inspect `.env.local` without dumping secrets. Show only URL/SITE/REDIRECT/SUPABASE key names and mask keys/tokens.
2. Look for prod URL variables, especially:
   - `NEXT_PUBLIC_SITE_URL`
   - `NEXT_PUBLIC_APP_URL`
   - OAuth redirect URI variables
3. Inspect `src/app/login/actions.js` for `redirectTo` construction.
4. Inspect `src/app/auth/callback/route.js` for final `NextResponse.redirect` destinations.
5. Remember Supabase email templates may ignore `redirectTo` when they use `{{ .SiteURL }}` directly.

Common root causes:

- A local worktree `.env.local` is symlinked to a prod-ish env containing `NEXT_PUBLIC_SITE_URL=http://workwithpathway.com`.
- Supabase Auth Site URL / email template uses `{{ .SiteURL }}`, so password reset, recovery, and invite links go to the dashboard-configured site URL rather than localhost.
- Google OAuth redirect code derives protocol from request headers but defaults to `https`; on localhost this can create bad local callback URLs when `x-forwarded-proto` is absent.
- Supabase redirect allow-list is missing `http://127.0.0.1:<port>/auth/callback` and/or `http://localhost:<port>/auth/callback`.

## Fix pattern

For local-only development:

- Use local URL env values where possible:
  - `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:<port>`
  - `NEXT_PUBLIC_APP_URL=http://127.0.0.1:<port>`
- Add local callback URLs to Supabase Auth redirect allow-list:
  - `http://127.0.0.1:<port>/auth/callback`
  - `http://localhost:<port>/auth/callback`
- If fixing code, make local protocol explicit rather than defaulting to `https` for every missing `x-forwarded-proto` header.
- Restart the dev server and verify `/login`, `/auth/callback`, and the target page return HTTP 200.

## References

- `references/local-auth-redirects.md` — concise notes from a localhost login redirect investigation, including exact files and failure mode.
