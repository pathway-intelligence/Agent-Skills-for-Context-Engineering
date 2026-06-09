# Reaching an auth-gated endpoint the user is already logged into

Scenario: user asks you to fetch something from a URL that returns 401 to a bare
curl (the app checks a session cookie server-side), but the user IS logged in to
that site in their desktop browser. This is common for Next.js/Supabase apps on
`localhost`, Vercel-protected previews, internal dashboards, etc.

## Decision order (cheapest / least-secret-handling first)

1. **Just drive the logged-in browser.** If `computer_use` capture works, this
   is the cleanest path — no secrets touched. Capture → find button → click.
   If captures are 0x0, see the screencapture+coordinate fallback in SKILL.md.

2. **Read the page's DOM via AppleScript JS** (Chromium browsers). No cookies,
   no Keychain. Needs browser Settings → Privacy → Apple Events → "Allow
   JavaScript from Apple Events" ON (off by default; ask user to flip).

3. **Have the USER click the button / paste the result.** One-click for them,
   zero secret handling. Often the fastest end-to-end.

4. **LAST RESORT — decrypt the browser cookie and replay the request.** Works,
   but requires a macOS Keychain password prompt that ONLY THE USER may answer.
   Recipe below. Do NOT pursue this if (1)-(3) are viable.

## Vercel deployment protection (separate from app auth)
A `*-<hash>-<team>.vercel.app` preview URL behind Vercel Authentication returns
HTTP 401 with a `<script type=text/llms.txt>` block listing bypass options
(vercel CLI `vercel curl`, Vercel MCP, Trusted Sources OIDC, or a
Protection-Bypass token appended as
`?x-vercel-set-bypass-cookie=true&x-vercel-protection-bypass=<TOKEN>`).
The browser HANGS on these because it's stuck redirecting to Vercel SSO. Curl
shows the real 401 instantly — reach for curl on `/api/*` endpoints, not the
browser. If the user controls the project, the simplest move is to run it on
`localhost` instead, which drops Vercel's gate (but then the APP's own auth still
applies — back to the decision order above).

## Chromium-family cookie decryption on macOS (Vivaldi / Chrome / Brave / Edge)

Cookies in `~/Library/Application Support/<Browser>/Default/Cookies` (SQLite)
have `encrypted_value` blobs prefixed `v10`/`v11`. Decryption:
  - Key = `PBKDF2-HMAC-SHA1(keychainPassword, salt="saltysalt", iter=1003, len=16)`
  - Cipher = AES-128-CBC, IV = 16 spaces (0x20), NO auto-padding (strip PKCS7
    manually).
  - `keychainPassword` = `security find-generic-password -ws "<Browser> Safe Storage"`
    (e.g. `"Vivaldi Safe Storage"`, `"Chrome Safe Storage"`). THIS triggers the
    Keychain prompt.
  - **32-BYTE PREFIX — strip it. (Corrected; do NOT trust older guidance that
    said macOS has no prefix.)** After PKCS7-unpadding, modern Chromium v10/v11
    cookies on macOS PREPEND a 32-byte SHA-256 domain-hash to the plaintext.
    The real value starts AFTER those 32 bytes — so `return out.slice(32)`.
    SYMPTOM if you skip the strip: decryption "succeeds" (no error, plausible
    byte length) and curl replay returns **401 Unauthorized** — looks like an
    auth/cookie-scope problem but is actually a malformed cookie value. CONFIRM
    by dumping the first ~48 decrypted bytes: you'll see 32 bytes of binary junk
    then a readable marker (e.g. Supabase `base64-eyJhbGci...`). Slicing 32
    flipped 401 → 200 in practice. (Behavior varies by Chromium version/build;
    if `slice(32)` ever yields garbage, test WITHOUT the strip — but default to
    stripping on current macOS Vivaldi/Chrome.)

Node implementation note (no extra installs needed on modern setups):
  - Read the SQLite via the **`sqlite3` CLI** (`/usr/bin/sqlite3`) emitting
    `name || char(9) || hex(encrypted_value)`, OR via Node 22+ built-in
    `node:sqlite` (`import { DatabaseSync } from 'node:sqlite'`).
  - Decrypt with built-in `node:crypto` (`pbkdf2Sync`, `createDecipheriv`).
  - COPY the Cookies DB to /tmp first — the browser locks the live file.
  - Replay: `curl -sS -i -H @- "<URL>"` with stdin `Cookie: name=val; name2=val2\n`.
  - Supabase auth lives in cookies named `sb-<projectref>-auth-token.0/.1`.

## HARD STOP — the Keychain prompt

`security find-generic-password -ws "<Browser> Safe Storage"` pops a macOS dialog:
  "security wants to use your confidential information stored in '<Browser> Safe
   Storage'... enter the 'login' keychain password" [Always Allow | Deny | Allow]

- **NEVER type the user's keychain/login password.** Hard rule.
- **NEVER click Allow/Always Allow on a credential prompt yourself.**
- The `security` call BLOCKS (and your terminal command times out, exit 124)
  until the user interacts. A 90s timeout on that command == the dialog is
  waiting on screen. Screenshot to confirm, then hand the decision to the user:
  either they approve it, or (better) fall back to decision step (1)-(3).
- The grant is **per-invoking-process**, so a SECOND script run re-pops the
  prompt. If you'll run multiple `node`/`python` scripts that each call
  `security`, tell the user to click **Always Allow** (not just Allow) the first
  time, or consolidate into ONE script so the prompt fires once. A fresh prompt
  on the next run is normal, not a failure.

This whole path "succeeds" only because you're running on the user's already-
authenticated machine with filesystem + Keychain access. If the user framed the
task as a SECURITY TEST / "bypass via stealth," say so plainly: this is not an
auth bypass, it's riding the user's live local session (a host-compromise
scenario). The endpoint correctly enforcing 401 on an unauthenticated request is
the secure, expected result. The genuinely interesting test is per-tenant
authorization (IDOR): authenticated as user A, can you read a resource ID
belonging to tenant B? That's "are you logged in at all" vs "are you allowed THIS
record" — the bug that actually bites multi-tenant apps.

## Multi-window keystroke targeting gotcha (input "ok" but lands nowhere)
When captures are 0x0 (screencapture-only mode) you're driving blind, and cua
input targets a *specific* window/PID. If the user has MULTIPLE browser windows,
the cua-targeted one may NOT be the one showing the content you want. Symptom:
`key cmd+l` / `type <url>` / `key return` all return `ok: true` ("Pressed … on
pid …"), but a follow-up `screencapture` shows the URL never navigated — your
keystrokes went to the wrong window (or no focused field), so the address bar
never received them. `focus_app` reports "Targeted … without raising" but that
still doesn't guarantee the address field has keyboard focus.
Do NOT loop retyping the URL hoping it sticks. Fastest reliable exit when blind:
hand the last step to the user — "click the tab/window that has the order page,
click the button, and say 'now'." Your `screencapture` eyes work on whatever is
frontmost regardless of which window cua thinks it's targeting, so you can read
the result the instant it's on screen. Trying to win blind window/tab-focus
fights via background keystrokes wastes turns.

## Don't automate the button-click — the data is usually in the artifact you already have
When a "fetch the date/value behind this vendor link" task turns into a recurring
AUTOMATION request ("automate this across vendors"), resist building browser/UI
automation around clicking the link. The click is almost always the WRONG target:
  - The CTA on a confirmation/email page is a marketing/tracking redirect
    (Klaviyo/Shopify `_t/c/v3/...` → often just bounces to the store homepage) or
    a magic-link needing the vendor's OWN session. Cold curl of those links 301s
    to the homepage with no order data. So headless/off-device automation of the
    click does NOT work without injecting a valid per-vendor session — at which
    point it's authenticated automation with stored creds, not a "click."
  - The value you actually want (invoice/order/delivery date) is almost always
    ALREADY in the stored attachment/email you can read directly (the HTML/PDF
    the app saved). The right structural fix is data-extraction on that artifact
    — strengthen/add the per-vendor parser, or run an LLM date-extractor over the
    stored file and auto-resolve — NOT UI automation. UI/browser clicking is the
    ~5% last resort for vendors whose date genuinely lives ONLY behind a portal.
  - This mirrors the user's standing preference for root-cause structural fixes
    over symptom band-aids: "parser/extractor can't read the date" is the disease;
    "human (or bot) clicks the button to read it" is the symptom. Before writing
    code, query the data to see the real failure distribution (how many stuck
    jobs, which vendors) so you build against reality, not a guessed shape.
  - STRONGEST FORM OF THE LESSON (seen in practice): the value may already exist
    as STRUCTURED DATA in a sibling table — not just in the artifact, and
    certainly not behind the button. A pipeline held ~223 jobs in
    "needs_review:missing_invoice_date" waiting for a human to read/click for a
    date — yet that date was in `email_data.received_at` for 100% of them (the
    email-receipt timestamp, a fine proxy for order date on same-day
    confirmation emails). The whole click-the-button quest was unnecessary.
    GENERAL RULE: before building artifact-extraction OR UI automation to recover
    a missing field, run a quick DB query to check whether the field (or a clean
    proxy) is already populated elsewhere — a joined metadata table, a received/
    created timestamp, an email subject line. Query coverage first
    (`count(field) / count(*)` across the stuck set) to confirm it's universal,
    not anecdotal. If coverage is high, the fix is plumbing (fall back to that
    column at the point of failure, TAG the source for auditability) — cheaper,
    vendor-agnostic, and scales to N customers far better than per-vendor parsers
    or browser automation. Flag the proxy's caveat honestly (email date ≈ but ≠
    the literal document date) and tag the row's source so exact vs derived dates
    stay distinguishable.

## Playwright gotcha
`playwright --version` printing a version does NOT mean Playwright is usable.
A stray CLI shim can report a version while `require.resolve('playwright')`
fails (no package in node_modules) and `~/Library/Caches/ms-playwright` is empty
(no browser binaries downloaded). Verify with
`node -e "require.resolve('playwright')"` AND check the browser cache before
building a Playwright-based plan; a real install is `npm i playwright` +
`npx playwright install chromium` (~150MB). Don't assume it's there.
