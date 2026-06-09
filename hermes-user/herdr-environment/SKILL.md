---
name: herdr-environment
description: "Detect and operate inside a HERDR terminal environment (HERDR_ENV=1). Covers the env signals, the agent-state lifecycle plugin, the pane RPC socket, and this user's standing preference: explain code bugs in nvim in a stacked split pane BELOW rather than describing them in chat. Use whenever HERDR_ENV=1 OR the user says 'we're in herdr' / 'do the pane thing' / references herdr panes."
version: 1.0.0
author: akash
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [herdr, terminal, panes, nvim, environment, user-preference]
    related_skills: [macos-computer-use, systematic-debugging]
---

# HERDR Environment

HERDR is a terminal multiplexer / pane manager this user runs Hermes inside of.
When present, the agent should prefer HERDR-native pane workflows over describing
things in chat or puppeteering the GUI.

## Detecting HERDR (check first, every session that might use panes)

```bash
echo "$HERDR_ENV"            # "1" when inside HERDR
echo "$HERDR_SOCKET_PATH"    # e.g. /Users/<u>/.config/herdr/herdr.sock
echo "$HERDR_PANE_ID"        # e.g. p_12 — the current pane
```

Treat **`HERDR_ENV=1` as a standing signal**: this user has said they will
"basically always be in a HERDR setup," so when the var is set, default to the
pane workflows below without being asked again.

## Standing user preference — explaining code bugs (IMPORTANT)

When explaining a code bug to THIS user, do NOT just write the diagnosis in chat.
Open the offending file in **nvim** in a **stacked horizontal split pane BELOW**,
with an annotation buffer on top and the source file underneath, cursor on the
buggy line, the bad line visibly flagged (sign + inline virtual-text label), and
useful hints (root cause, blast radius, fix options) in the annotation pane.

- nvim is at `/opt/homebrew/bin/nvim` (v0.12+). `syntax on`, signs, and Lua
  extmarks (`nvim_buf_set_extmark` with `virt_text`) all work.
- "Stacked split below" = `:split` / `belowright split` (horizontal), annotation
  on TOP, source BELOW. Not a vertical `vsplit`.
- This preference is also mirrored in user memory, but it lives HERE as the
  how-to so future sessions start already knowing the mechanism.

A known-good nvim driver script lives at `templates/bug_view.vim` — copy it,
swap the file path + line number + label text, then launch it in a HERDR pane.

## Driving HERDR from a VIA/QMK keyboard

The user has an RK75 (Royal Kludge) on real QMK/VIA, configured at usevia.app, and
wants keys/encoder to control HERDR + manage a triple-monitor macOS setup. The design
is "map keys to VIA macros that type `herdr ...` commands," NOT herdr keystrokes —
herdr has no fixed prefix. Critical pitfall: herdr ids compact on close, so macros
must not hardcode tab/pane ids; use shell helpers for tab/pane cycling. macOS window
management needs a helper app (Rectangle via brew; grant Accessibility by hand).
Full layer layout, VIA keycode reference, and Rectangle combo mappings:
`references/keyboard-control.md`.

## Opening / driving a HERDR pane — use the `herdr pane` CLI (CANONICAL)

There IS a `herdr` CLI and it is the safe, supported way to drive panes. Do NOT
hand-roll JSON-RPC at the socket for pane control — the CLI wraps the socket API
for you. Verify with `herdr pane --help`. Confirmed-working command set:

```bash
herdr pane split <pane_id> --direction down|right \
    [--cwd PATH] [--focus|--no-focus]    # split; returns JSON w/ new pane_id
herdr pane run   <pane_id> "<command>"   # run a command in a pane (e.g. npm run dev)
herdr pane read  <pane_id> --source visible|recent --lines N   # scrape pane output
herdr pane list  [--workspace <id>]      # enumerate panes
herdr pane send-text/send-keys <pane_id> ...                   # type into a pane
herdr pane close <pane_id>
```

Ctrl-C pitfall: `herdr pane send-keys <pane> ctrl-c` may be rejected as `unsupported key ctrl-c`. Use raw ETX instead:

```bash
herdr pane send-text <pane_id> $'\003'
```

Standard "pane below + run a dev server + watch it" recipe (used end to end):
1. `split $HERDR_PANE_ID --direction down --cwd <project> --no-focus` → grab the
   `pane_id` from the JSON `result.pane.pane_id` (note: it's a NEW workspace-style
   id like `w653...-2`, NOT the `p_NN` of the current pane).
2. `herdr pane run <new_id> "npm install"` then `... "npm run dev"`.
3. Poll with `herdr pane read <new_id> --source visible --lines N` to see the
   "Ready" line and the actual port (Next/Vite hop ports when 3000 is taken — read
   the real URL from the log, don't assume 3000), then `open -a <Browser> <url>`.
   For Pathway web worktrees, do not default to port 3000 if it is occupied or
   ambiguous. Check listeners first (`lsof -nP -iTCP:3000 -sTCP:LISTEN`); if
   anything else is there, choose a clean high port (e.g. 3057+) with
   `npm run dev -- --port <port>`, keep it in the visible HERDR pane, and report
   the exact URL. Do not kill local bridge/service processes just to reclaim 3000
   unless the user explicitly asks.
4. If the user asks what is using a port or says to free it, first list exact listeners
   If port 3000 is occupied by a non-app local service (for example a Hermes WhatsApp
   bridge bound on IPv4), do NOT start the app on 3000 and tell the user to use
   `localhost`; browsers may resolve IPv4 first and hit the wrong service. Pick a
   clean high port (e.g. 3057+), run `npm run dev -- --port <port>`, and report that
   exact URL.
4. If the user asks what is using a port or says to free it, first list exact listeners
   with `lsof -nP -iTCP:<port> -sTCP:LISTEN` and inspect command lines/parents with
   `ps -p <pid> -o pid,ppid,command=`. Port 3000 may be a dev server OR a Hermes
   gateway/WhatsApp bridge; identify it before killing. When the user explicitly says
   to end them, kill both the listener PID and its dev-server/gateway parent, then
   rerun `lsof` to prove the port is free.
5. To restart/stop a foreground process in the pane, do NOT use
   `herdr pane send-keys <pane> ctrl-c` — the CLI rejects `ctrl-c` as an unsupported
   key. Send raw ETX instead: `herdr pane send-text <pane> $'\003'`, then run the
   next command.

PITFALL — pane ids: the current pane is `$HERDR_PANE_ID` (e.g. `p_85`), but
`split` returns a different id namespace (`w<hash>-N`). Always use the id returned
by `split`/`list` for follow-up `run`/`read`, never reuse `$HERDR_PANE_ID`.

Full command reference + the verified split→install→dev→read→open flow:
`references/pane-rpc.md`.

Low-level JSON-RPC (only if the CLI is missing): the socket at
`$HERDR_SOCKET_PATH` speaks newline-delimited JSON (AF_UNIX SOCK_STREAM). The
lifecycle plugin at `~/.hermes/plugins/herdr-agent-state/__init__.py` shows the
wire envelope (id / method / params with pane_id, source, agent, seq) and the
REPORT-only methods (`pane.report_agent`, `pane.release_agent`). Prefer the CLI.

## Why NOT to use computer_use / GUI automation here

- The `computer_use` daemon on this machine is flaky (captures return 0x0 / app
  shows as the wrong frontmost window). Don't rely on it to drive the visible
  terminal.
- Launching interactive `nvim` through the `terminal` tool's PTY does NOT show in
  the user's visible window — it opens in the sandboxed session and gets SIGTERM'd
  on timeout. The HERDR pane RPC is the correct channel for "show me X in my view."

## Pitfalls

- `skill_view(name='herdr-...')` won't find HERDR docs by name if they're only in
  a repo's local `.agents/skills/` — this umbrella lives in the active Hermes
  profile so it IS discoverable. If the user references a repo-local "herdr-skill",
  search the project tree and `~/.hermes/plugins/` too.
- The annotation pane is for the user's eyes; keep labels terse and the fix-options
  actionable (what to change, where, and the tradeoff) — this user wants the answer,
  not a lecture.
