# Binding a keyboard knob/keys to control herdr

Goal: a VIA knob (encoder) cycles herdr workspaces/agents/tabs, and home-row keys
focus panes / split / etc. Verified working on this user's RK75 (June 2026).

## BEST APPROACH FIRST: herdr's native ctrl+b prefix keymap (use this!)

herdr is NOT CLI-only — it has a full tmux-style keybinding system with a `ctrl+b`
prefix, baked into the binary. This is the cleanest way to drive herdr from a
keyboard: a VIA macro sends `{KC_LCTL,KC_B}{KC_<key>}` (prefix chord, then the
action key) in ONE keypress. herdr's TUI intercepts the prefix directly, so it
works in any focused pane, terminal-agnostic, with no shell helpers, no skhd, no
sourcing, no focus fragility. Prefer this over everything below whenever the
action you want exists in the native keymap.

Extract the real keymap from the binary (do NOT guess the bindings):
```
HB=$(command -v herdr)
strings "$HB" | grep -E '^# .*= "prefix'        # commented defaults block
strings "$HB" | grep -oE 'prefix\+[a-z0-9?+]+' | sort -u
herdr config reset-keys --help                  # confirms keys live in config.toml
```
Keybindings are user-overridable in `~/.config/herdr/config.toml` under a `[keys]`
table; `herdr config reset-keys` backs up + removes custom ones. An empty/absent
`[keys]` table means the user is on defaults (below).

herdr DEFAULT keymap (prefix = `ctrl+b`), extracted from the binary June 2026:
```
?        help              s         settings
q        detach            o         open notification target
w        workspace picker  g         goto
shift+n  new workspace     shift+g   new worktree
shift+w  rename workspace  shift+d   close workspace
c        new tab           shift+t   rename tab
p        previous tab      n         next tab
1..9     switch tab        shift+x   close tab
h/j/k/l  focus pane left/down/up/right
tab      cycle pane next   shift+tab cycle pane prev
v        split vertical    -         split horizontal
x        close pane        z         zoom/fullscreen
e        edit scrollback   r         resize mode
b        toggle sidebar    shift+r   reload config
```
NOTE: there is NO confirmed single-key "next/previous workspace" in the defaults —
workspace nav is the picker (`prefix+w`), `goto` (`prefix+g`), or indexed
`prefix+1..9`. So a KNOB can cleanly cycle TABS natively (`prefix+n`/`prefix+p`)
but cannot natively "cycle workspaces" without the shell-helper or skhd fallback.

One-tap VIA macros for the native keymap (Option B — each key = prefix+action in
a single press). VIA macro chord syntax: `{KC_LCTL,KC_B}` presses the chord,
`{KC_H}` taps the next key. Examples:
```
{KC_LCTL,KC_B}{KC_H}            -> focus pane left   (prefix h)
{KC_LCTL,KC_B}{KC_MINS}         -> split horizontal  (prefix -)
{KC_LCTL,KC_B}{KC_LSFT}{KC_N}   -> new workspace     (prefix shift+n)
{KC_LCTL,KC_B}{KC_LSFT,KC_SLSH} -> help (prefix+?)   (? = shift+/)
{KC_LCTL,KC_B}                  -> bare prefix (escape hatch for unmapped actions)
```
Knob on the herdr layer: CW=`{KC_LCTL,KC_B}{KC_N}` (next tab), CCW=`{KC_LCTL,KC_B}{KC_P}`
(prev tab) — fully native, bulletproof, no helpers.

---

## FALLBACK: typing shell helper names (only if native keymap can't do it)

Use this only when the action you want isn't in herdr's native keymap (e.g. knob
that cycles WORKSPACES, which has no native single-key). It types helper names
into a focused herdr shell pane — fragile, see the caveat section at the bottom.

## Why helpers, not raw macros

herdr IDs are NOT durable (workspace ids like `w65346a4da2fa07`, pane ids `1-2`
compact when things close). A macro that hardcodes an id rots immediately. So the
helper RE-READS the live list every call via `herdr workspace list` /
`herdr pane list` and computes next/prev relative to the currently-focused one.

## The helper file (~/.herdr/bin/herdr-nav.sh)

Key functions (source from rc, then keyboard macros type `hw-next{KC_ENT}` etc.):

- `hw-next` / `hw-prev` — cycle workspaces. Reads `herdr workspace list`, parses
  `result.workspaces[]`, finds the one with `focused: true`, focuses the next/prev
  by index (wrapping), via `herdr workspace focus <id>`.
- `ha-next` / `ha-prev` — cycle only panes that have an `agent` set.
- `hp-next` / `hp-prev` — cycle panes (used for hjkl pane focus; herdr has no
  native directional focus over CLI, so left/up=prev, right/down=next).

Robustness notes baked in:
- `herdr * list` output `result` may be a LIST or a DICT with a `workspaces`/`panes`
  key — handle both: `r = d.get("result", d); ws = r["workspaces"] if isinstance(r,dict) and "workspaces" in r else r`.
- Parse with python3 piped from the herdr command; guard `json.load` in try/except
  so a transient error doesn't spew a traceback into the pane.

## VIA wiring

macros array:
```
0: hp-prev{KC_ENT}
1: hp-next{KC_ENT}
2: hw-next{KC_ENT}
3: hw-prev{KC_ENT}
4: ha-next{KC_ENT}
5: herdr tab create{KC_ENT}
6: herdr workspace create --no-focus{KC_ENT}
7: herdr pane split --direction down --no-focus{KC_ENT}
8: herdr pane read --source recent --lines 40{KC_ENT}
9: herdr pane close{KC_ENT}
10: herdr pane list{KC_ENT}
```
encoder (knob) on the herdr layer: `["MACRO(2)","MACRO(3)"]` (CW=hw-next, CCW=hw-prev).

## rc wiring (bash)

Append to `.bash_profile` AND `.bashrc` (login shells read `.bash_profile` on macOS):
```
# herdr knob/key navigation helpers
[ -f ~/.herdr/bin/herdr-nav.sh ] && source ~/.herdr/bin/herdr-nav.sh
```
Then `source ~/.bash_profile` or open a fresh terminal.

## "The knob did nothing" debugging (this actually happened)

Symptom: spinning the knob just printed `hw-prev` / `hw-next` as text. Diagnosis:
the keyboard macro typed the helper name + Enter correctly (keyboard half WORKED),
but the shell that received it hadn't sourced herdr-nav.sh, so bash treated
`hw-next` as an unknown command and echoed noise. NOT a code bug. Fix: source the
helpers (or open a fresh shell). Verify the helper works directly first:
`bash -lc 'source ~/.herdr/bin/herdr-nav.sh; _hw_ids; _hw_current; hw-next; echo $?'`
— if that lists workspaces and exits 0, the keymap/shell wiring is the only issue.

## The structural fragility (and the clean fix — skhd global hotkeys)

Typing into the focused pane collides with vim, mid-running commands, or a busy
agent pane. Even after sourcing the helpers, the knob STILL just types text — for
some users that's the dealbreaker ("the wheel is typing it here, not scrolling").
The clean, structural fix: the knob sends an unused global chord; skhd catches it
system-wide and runs the helper SILENTLY regardless of focus.

Install + wire (macOS):
```
brew install koekeishiya/formulae/skhd
skhd --install-service && skhd --start-service
```
`~/.skhdrc` — map an obscure chord (Ctrl+Alt+Cmd+Shift + key, nothing else uses it)
to the helper. skhd runs commands via a shell, so source then call in one line:
```
ctrl + alt + cmd + shift - right : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hw-next'
ctrl + alt + cmd + shift - left  : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hw-prev'
ctrl + alt + cmd + shift - up    : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; ha-next'
ctrl + alt + cmd + shift - h     : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hp-prev'
ctrl + alt + cmd + shift - l     : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hp-next'
```
Reload after edits: `skhd --restart-service`.

Then the KEYBOARD half changes too (two halves — don't forget the second): repoint
the knob/keys in the .layout.json from typing the helper (`MACRO(2)`/`MACRO(3)`) to
SENDING the chord, e.g. encoder CW = `LCTL(LALT(LGUI(LSFT(KC_RGHT))))`, CCW =
`LCTL(LALT(LGUI(LSFT(KC_LEFT))))`. Re-flash. Now the wheel cycles workspaces from
ANY app and never vomits text into a pane.

CRITICAL skhd gotcha: skhd needs **Accessibility** permission (System Settings →
Privacy & Security → Accessibility) just like AeroSpace/Rectangle. Without it the
log shows `must be run with accessibility access! abort..` and hotkeys silently do
nothing. If skhd isn't listed, add /opt/homebrew/bin/skhd via the + button. Logs:
`/tmp/skhd_*.err.log`.

## Binding herdr actions that ship UNSET by default (config-first, then keyboard)

Some herdr actions have NO default key in the binary — confirmed for
`open_worktree` and `remove_worktree` (the commented defaults show
`open_worktree = ""   # optional, unset by default` and same for remove). If the
keyboard just sends some `prefix+X` chord for these, herdr ignores it because
there's no binding to match — the keyboard can't invent a binding herdr doesn't
have. ROOT-CAUSE FIX (not a band-aid): bind them in herdr's OWN config first, then
point the keyboard at the same chord. Add to `~/.config/herdr/config.toml`:
```
[keys]
open_worktree   = "prefix+shift+o"   # pick collision-free combos
remove_worktree = "prefix+shift+k"   # (opens a confirmation dialog)
```
Then `herdr server reload-config` — a clean apply returns
`{"diagnostics":[],"status":"applied"}`; non-empty diagnostics = your combo
collided or parsed wrong. Pick combos that don't clash with the defaults already
listed in this file (shift+g/w/d/n/t/x and plain o/w/g/etc are taken). new_worktree
DOES have a default (`prefix+shift+g`), so that one needs no config change. The
config edit is live in the TUI immediately (test before flashing); the keyboard
half still needs the layout re-flash.

## Macro-slot budget (RK75 = 16) — the silent flash-killer

Every herdr action you bind as a one-tap `{KC_LCTL,KC_B}{...}` macro consumes a
macro slot. The board has a FIXED count (RK75: 16). Overshoot and VIA refuses the
whole import with `incorrect number of macros` and the board keeps its old map.
Budget accordingly: one-shot mods (OSM) and bare layer-switch keycodes do NOT use
macro slots, so spend the 16 on the prefix+action sequences that genuinely need a
macro. Drop actions the user doesn't use (e.g. this user uses NO tabs — cut all
tab macros). Cap the array at exactly the board count and renumber MACRO(n) refs.
