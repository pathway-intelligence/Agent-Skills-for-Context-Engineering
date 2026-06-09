# Driving herdr from external keybindings (keyboard macros, hotkey daemons)

When wiring a physical keyboard (VIA/QMK macros), skhd, Karabiner, or any
hotkey daemon to control herdr, you hit one hard constraint:

**Keyboard macros type TEXT into the focused terminal — they cannot read
herdr's live state or talk to the socket directly.** So a macro that
hardcodes an id (e.g. `herdr tab focus 1:2`) ROTS the moment ids compact
(the skill warns ids are not durable). Don't hardcode ids in macros.

## The pattern: macro types a helper name, helper reads live state

Write small shell helpers that re-read herdr's live workspace/pane list
every invocation and focus next/prev relative to the currently-focused
one. The macro just types the helper name + Enter. Survives id compaction
because nothing is hardcoded.

Caveat to tell the user up front: knob/macro cycling only fires when a
SHELL pane is focused — it's typing a command, not a global OS hotkey.
For true global hotkeys you need an OS-level daemon (skhd) calling `herdr`.

## Known-good helper set (source from shell rc)

Save to `~/.herdr/bin/herdr-nav.sh`, then in `.zshrc`/`.bashrc`:
`[ -f ~/.herdr/bin/herdr-nav.sh ] && source ~/.herdr/bin/herdr-nav.sh`

Functions provided: `hw-next`/`hw-prev` (cycle workspaces),
`ha-next`/`ha-prev` (cycle agent panes), `hp-next`/`hp-prev` (cycle panes).

Each follows the same shape:
1. `herdr workspace list` (or `pane list`) piped to python3.
2. Defensive parse: `r = d.get("result", d); ws = r["workspaces"] if
   isinstance(r, dict) and "workspaces" in r else r` — result may be a
   LIST or a DICT with a key. Same defensiveness the main skill calls out.
3. Find the focused/active entry (`w.get("focused") or w.get("active")`),
   compute `(idx +/- 1) % n`, `herdr workspace focus <id>`.

`bash -n` the file before sourcing. macOS interactive panes often run zsh
even when `$SHELL` says bash — wire the source line into `.zshrc`,
`.bashrc`, AND `.bash_profile` so it works regardless of which rc loads.

## Upgrade: skhd global hotkeys (the structurally correct version)

The "macro types a helper name" approach is FRAGILE and users feel it: if
the focused pane is in vim, running a command, or busy with an agent, the
knob/key vomits `hw-prev` as literal text instead of doing anything. Symptom
the user reports: "the wheel is typing it here, not scrolling" / "didn't work
at all." (If the literal helper name shows as `command not found`, that shell
just hadn't sourced `herdr-nav.sh` — but even when sourced, typing-into-focus
is the wrong design.)

Correct fix — decouple the keyboard from the shell with an OS hotkey daemon:

1. `brew install koekeishiya/formulae/skhd`
2. The keyboard macro SENDS an obscure global combo instead of typing text.
   Use all four modifiers (Hyper) so nothing else grabs it. VIA macro combo
   syntax presses keys together: `{KC_LCTL,KC_LALT,KC_LGUI,KC_LSFT,KC_RGHT}`.
   (User insight, correct: a VIA macro can send a key COMBO directly — you do
   NOT need separate keycodes or LCTL(LALT(...)) nesting for a macro slot.)
3. `~/.skhdrc` maps each combo to the helper, run SILENTLY system-wide:
   ```
   ctrl + alt + cmd + shift - right : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hw-next'
   ctrl + alt + cmd + shift - left  : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; hw-prev'
   ctrl + alt + cmd + shift - up    : /bin/bash -lc 'source ~/.herdr/bin/herdr-nav.sh; ha-next'
   ```
4. `skhd --install-service && skhd --start-service`, then grant Accessibility
   (System Settings → Privacy & Security → Accessibility → skhd ON). Without
   it the log says `must be run with accessibility access! abort..` and no
   hotkeys fire. After granting, `skhd --restart-service`; a clean (empty)
   `/tmp/skhd_<user>.err.log` after restart = it's listening. NOTE: stale abort
   lines persist in the log from before permission was granted — truncate the
   log and restart to confirm, don't trust old lines.

Result: knob/keys cycle herdr workspaces from ANY app, never type into a pane,
never collide with vim or a running command. This is what to build when the
user complains the typed version is "ass" or terminal-dependent.

## VIA macro text syntax for the typed command

In the keymap JSON `macros` array, plain text is typed literally and
`{KC_ENT}` sends Enter. Example macro entries:
  "hw-next{KC_ENT}"
  "herdr pane split --direction down --no-focus{KC_ENT}"
Reference the macro from a layer key as `MACRO(n)` (n = index in array).
Encoders (knobs) take `[CW, CCW]` pairs per layer and accept `MACRO(n)`
directly, so a knob can cycle workspaces: `["MACRO(2)","MACRO(3)"]`.
