# HERDR pane control — verified CLI reference

The `herdr` binary (`/opt/homebrew/bin/herdr`) is the supported way to drive
panes. It wraps the socket API at `$HERDR_SOCKET_PATH`. Top-level groups:
`workspace`, `worktree`, `tab`, `agent`, `pane`, `wait`, `session`, `integration`.
Run `herdr pane --help` to re-confirm; the set below was verified working.

## `herdr pane` subcommands (verified)

```
herdr pane list   [--workspace <workspace_id>]
herdr pane get    <pane_id>
herdr pane rename <pane_id> <label>|--clear
herdr pane read   <pane_id> [--source visible|recent|recent-unwrapped]
                            [--lines N] [--format text|ansi] [--ansi]
herdr pane split  <pane_id> --direction right|down
                            [--cwd PATH] [--focus] [--no-focus]
herdr pane close  <pane_id>
herdr pane send-text <pane_id> <text>
herdr pane send-keys <pane_id> <key> [key ...]
herdr pane run    <pane_id> <command>
herdr pane report-agent / report-metadata <pane_id> ...   # state reporting
```

## split returns a NEW pane id (id-namespace gotcha)

`$HERDR_PANE_ID` is `p_NN` (e.g. `p_85`). But `herdr pane split` returns a
workspace-scoped id. Example output:

```json
{"id":"cli:pane:split","result":{"pane":{
  "pane_id":"w653601bff258526-2",
  "cwd":".../my-app","tab_id":"w653601bff258526:1",
  "workspace_id":"w653601bff258526","focused":false}, "type":"pane_info"}}
```

Use `result.pane.pane_id` (`w653...-2`) for every follow-up `run`/`read`/`close`.
Do NOT reuse `$HERDR_PANE_ID` for the new pane.

## Canonical recipe: pane below → run a web dev server → open in browser

```bash
# 1. split a pane below the current one, in the project dir, without stealing focus
herdr pane split "$HERDR_PANE_ID" --direction down --cwd /path/to/my-app --no-focus
#    -> capture NEW_ID from result.pane.pane_id

# 2. install deps if a fresh worktree has no node_modules, then start dev
herdr pane run "$NEW_ID" "npm install"
herdr pane run "$NEW_ID" "npm run dev"

# 3. poll the pane for the Ready line + ACTUAL port (it hops if 3000 is busy)
sleep 12
herdr pane read "$NEW_ID" --source visible --lines 18
#    Next.js/Vite print e.g. "Local: http://localhost:3002" — read it, don't assume 3000

# 4. open the real URL in the user's browser
open -a Vivaldi "http://localhost:3002/<route>"
```

Notes:
- Git worktrees often have NO `node_modules` and NO `.env.local`; `npm run dev`
  still boots but app code falls through to hardcoded env fallbacks (useful for
  "where does X point when unconfigured" tracing).
- Next.js multi-lockfile warning (root lockfile + my-app lockfile) is cosmetic.
- `herdr pane run` returns immediately; long processes keep running in the pane.
  Use `herdr pane read` to scrape their output rather than blocking.
