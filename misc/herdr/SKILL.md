---
name: herdr
description: "Control herdr from inside it. Manage workspaces and tabs, split panes, spawn agents, read output, and wait for state changes — all via CLI commands that talk to the running herdr instance over a local unix socket. Use when running inside herdr (HERDR_ENV=1)."
version: 1.0.0
author: ogulcancelik
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [herdr, terminal, panes, multiplexer]
---

# herdr — agent skill

before using this skill, check that `HERDR_ENV=1`. if it is not set to `1`, say you are not running inside a herdr-managed pane and stop. do not inspect or control the focused herdr pane from outside herdr.

you are running inside herdr, a terminal-native agent multiplexer. herdr gives you workspaces, tabs, and panes — each pane is a real terminal with its own shell, agent, server, or log stream — and you can control all of it from the cli via the `herdr` binary (on PATH; talks to the running instance over a local unix socket at $HERDR_SOCKET_PATH).

full upstream docs: https://github.com/ogulcancelik/herdr/blob/master/SKILL.md and https://herdr.dev/docs/socket-api/

## concepts

- **workspaces** are project contexts; ids look like `1`, `2` (or hashed like `w65346a4da2fa07`).
- **tabs** are subcontexts inside a workspace; ids look like `1:1`, `1:2`.
- **panes** are terminal splits inside a tab; ids look like `1-1`, `1-2` (or `<workspace>-N`). the focused pane is yours.
- **agent_status**: `idle`, `working`, `blocked`, `done`, `unknown`. `done` = finished but you haven't looked at that pane yet.

IMPORTANT: ids compact when things close. do not treat them as durable. re-read ids from `pane list` / `workspace list` / split responses when you need a current id.

## discover yourself

```bash
herdr pane list          # json; the pane with "focused": true is YOURS
herdr workspace list
herdr tab list --workspace 1
```

## split a pane and run a command (the core move)

```bash
# split DOWN, keep focus on yourself, capture the new pane id
NEW_PANE=$(herdr pane split <MY_PANE> --direction down --no-focus \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')
herdr pane run "$NEW_PANE" "npm run dev"
```

For multi-line shell logic, do not pipe `herdr ... | python3 - <<'PY' ... PY`: the heredoc becomes Python's stdin, so the JSON pipe is empty while the split may still happen, leaving an orphan pane. Use `python3 -c` for piped JSON, or write the herdr output to a temp file and parse that. If capture fails after a split, immediately run `herdr pane list` and inspect the current workspace for a newly-created idle pane before splitting again.

`--direction` = `down` | `right` | `up` | `left`. Always pass `--no-focus` unless you intend to steal the user's focus. New pane id is at `result.pane.pane_id`.

## read another pane

```bash
herdr pane read 1-3 --source recent --lines 40
# --source visible | recent | recent-unwrapped ; --format ansi for TUI snapshots
```

## wait for output / agent status

```bash
herdr wait output 1-3 --match "ready on port 3000" --timeout 30000
herdr wait output 1-3 --match "server.*ready" --regex --timeout 30000
herdr wait agent-status 1-1 --status done --timeout 60000
```

times out → exit code 1.

## send text / keys

```bash
herdr pane send-text 1-1 "hello"   # no Enter
herdr pane send-keys 1-1 Enter
herdr pane run 1-1 "echo hello"    # text + Enter in one request
```

If `herdr pane send-keys <pane> Ctrl-C` returns `invalid_key`, send the raw interrupt character instead:

```bash
herdr pane send-text <pane> $'\003'
```

Use this for restarting a visible dev-server pane without stealing focus; verify with `pane read` afterward.

## tab / workspace management

```bash
herdr tab create --workspace 1 --label "logs"
herdr tab focus 1:2
herdr workspace create --cwd /path/to/project --label "api" --no-focus
herdr pane close 1-3
```

## escalate a worktree into its own workspace (git + PR flow)

When a fix deserves isolation (branch + PR), spin up a dedicated workspace off the parent repo rather than working in-place. herdr stores worktrees under `~/.herdr/worktrees/<repo>/<name>`:

```bash
cd /path/to/parent-repo
git fetch origin --quiet
git worktree add -b fix/<class-name> ~/.herdr/worktrees/<repo>/<name> origin/main
# create a workspace pointed AT the worktree, don't steal focus
herdr workspace create --cwd ~/.herdr/worktrees/<repo>/<name> --label "<name>" --no-focus \
  | python3 -c 'import sys,json;d=json.load(sys.stdin)["result"];print(d["workspace"]["workspace_id"], d["root_pane"]["pane_id"])'
# then `pane run` your editor/commands in that root pane; make the fix, commit, push, gh pr create
```

`workspace create` returns `result.workspace`, `result.tab`, `result.root_pane`. Edit/commit in the worktree path so the parent checkout stays clean.

NOTE: herdr CANNOT move an existing pane between workspaces. To "move" a view, relaunch it (`pane run`) in the target workspace's pane and `pane close` the old one.

## pitfalls

- herdr is NOT tmux. There is NO prefix key (no Ctrl+B, no Ctrl+A) and NO
  built-in keybinding table to "map." Control is exclusively via the `herdr`
  CLI over the socket. If a user asks to make a key "a Ctrl+B prefix activator"
  or "map the inbuilt keybindings," correct the premise first — they're
  thinking of tmux. To give them keyboard control, wire keys/knob to the CLI
  helpers (see `references/external-keybindings.md`), ideally via skhd global
  hotkeys, not a fictional prefix layer.
- If the user asks for a pane "here", "below", or says they "can't see" the pane you opened, target the CURRENTLY FOCUSED pane/tab, not the agent pane from another workspace/tab. In that explicit visibility case, split the focused pane in the requested direction and verify with `pane read`; it is better to make the pane visible where the user is looking than to preserve the usual background-agent targeting. Use `--no-focus` for background helpers, but omit it when the user explicitly wants the new pane opened here.
- Re-read pane ids before acting; never reuse an id across closes/splits.
- `pane list` JSON shape VARIES: `result` may be a LIST, or a DICT with a `panes` key. Handle both: `r = d["result"]; panes = r["panes"] if isinstance(r, dict) else r`. Same defensiveness for any list-returning command.
- The focused pane has `focused: true`. Your OWN agent pane is the one with `agent: "hermes"` — target splits off THAT (not the focused pane) so the user clicking into another pane doesn't redirect your splits.
- `pane read` prints TEXT, not json. Everything else (`pane list/get/split`, `workspace`, `tab`, `wait`) prints json.
- `pane send-keys` does not accept every human key spelling. In particular, `Ctrl-C` may return `invalid_key`. To interrupt a running process, use `herdr pane send-text <pane-id> $'\003'`, then verify with `pane read` before sending the next command. This is the clean way to restart visible dev servers without stealing focus.
- Always `--no-focus` on split/tab/workspace create so you don't yank the user's cursor — EXCEPT when the user explicitly says they cannot see the pane, asks to open it "here", or asks to make a pane visible. In that case, target the currently focused pane (not the agent pane), omit `--no-focus`, and verify with `pane read` so the split appears where they are looking.
- If the user says a dev server pane is "not loading" or they "don't see" a UI change, inspect the visible pane before editing more. A common Pathway case: the visible pane is repeatedly failing with `EADDRINUSE`, while a hidden/stale Next process still owns the intended port. Run `herdr pane read <visible-pane> --source recent --lines 40`, then `lsof -tiTCP:<port> -sTCP:LISTEN` and kill only that listener (use `kill -9` only if normal `kill` leaves the same PID listening). Then `herdr pane run <visible-pane> "npm run dev -- --port <port>"` and verify with both pane output (`Ready`) and `curl --max-time ...` against the route. Do not keep patching layout while the user is viewing an old/hung server.
- For Pathway/Next UI work, `ENOENT` spam under `.next/static/development` or `.next/server/app/...app-build-manifest.json` means the dev cache is corrupted while the visible pane is still running. Stop the visible pane with raw Ctrl-C (`herdr pane send-text <pane> $'\003'`), kill only the listener for that port if needed, remove that worktree's `.next`, restart in the visible pane, and verify `Ready` plus browser-visible output.
- When a UI change adds or swaps static assets (`public/*.mp4`, logos, posters), verify both runtime serving and git inclusion: `curl -I http://localhost:<port>/<asset>` and `git check-ignore -v <asset>`. Do not leave a working local preview that depends on an ignored asset; patch `.gitignore` or use the intended CDN/env path before reporting done.
- For interactive TUIs (nvim, REPLs), launch them with `pane run` in a real pane — do NOT try to run them in the agent's own sandboxed terminal (they get SIGTERM'd / aren't visible to the user).

## driving herdr from external keybindings (keyboards, skhd, hotkey daemons)

Wiring a VIA/QMK keyboard, knob, or hotkey daemon to herdr? Keyboard macros
can only TYPE text into a focused shell — they cannot read live state or hit
the socket, so NEVER hardcode ids (they compact). Pattern: write shell
helpers that re-read live state and focus next/prev, and have the macro type
the helper name. See `references/external-keybindings.md` for the known-good
helper set (hw-next/hw-prev workspace cycle, ha-next agent cycle, hp-next
pane cycle), VIA macro/encoder syntax, the zsh-vs-bash rc-sourcing gotcha,
and the skhd global-hotkey upgrade (the right fix when the user says the
typed-into-shell version is "ass"/terminal-dependent or sees keys typing
literal text instead of acting).

## recipe: restart a visible dev server whose port is owned by a stale hidden process

When the user says the page is "not loading" or "I don't see the pane" after UI changes, first verify whether their visible Herdr pane is actually serving the new code. A common failure is: the visible pane tries `npm run dev -- --port PORT`, prints `EADDRINUSE`, while an old hidden Next process still owns the port and serves stale/hung output.

```bash
# Read the visible pane for EADDRINUSE / stale startup logs
herdr pane read <VISIBLE_PANE> --source recent --lines 60

# Find and stop only the port owner
lsof -nP -iTCP:<PORT> -sTCP:LISTEN
kill <PID> || true
sleep 1
lsof -nP -iTCP:<PORT> -sTCP:LISTEN || true

# If the same PID remains after normal kill, it is a stuck dev server; SIGKILL only that PID.
kill -9 <PID>

# Start in the visible pane and verify readiness
herdr pane run <VISIBLE_PANE> "npm run dev -- --port <PORT>"
herdr pane read <VISIBLE_PANE> --source recent --lines 50
curl --max-time 30 -s -o /dev/null -w 'HTTP %{http_code} in %{time_total}s\n' http://localhost:<PORT>/<route>
```

Do not kill every `next dev` process on the machine; Pathway often has several worktrees running. Target the single port/PID and report the URL that is now live.

## recipe: run a server and wait until ready

```bash
NEW_PANE=$(herdr pane split <MY_PANE> --direction right --no-focus | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')
herdr pane run "$NEW_PANE" "npm run dev"
herdr wait output "$NEW_PANE" --match "ready" --timeout 30000
herdr pane read "$NEW_PANE" --source recent --lines 20
```
