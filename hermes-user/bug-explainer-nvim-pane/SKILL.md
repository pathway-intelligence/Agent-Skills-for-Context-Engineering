---
name: bug-explainer-nvim-pane
description: "When explaining a code bug to this user, show it in neovim in a stacked herdr split pane below — annotation buffer on top, source file below, the buggy line flagged with a sign + inline virtual-text label. Triggered whenever you've diagnosed a bug and are about to explain it. Requires HERDR_ENV=1."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [herdr, neovim, bug, explain, user-preference]
    related_skills: [herdr]
---

# Bug explainer — annotated nvim in a stacked herdr pane

USER PREFERENCE: when you have diagnosed a code bug and are about to explain it, do NOT just describe it in chat. Open the offending file in neovim inside a herdr split pane BELOW the current one, with an annotation buffer on top explaining the bug, the source file split below it, and the buggy line marked with a sign + inline virtual-text label.

Only do this when `HERDR_ENV=1`. If herdr isn't present, fall back to a plain chat explanation and the prepared files on disk.

> Diagnosing the bug first (before you can explain it): see `references/diagnosing-render-worker-failures.md` for the repeatable Render-MCP → repo-grep → live-Postgres path, the Postgres error codes seen in the Pathway stack (23502/23503/57014, benign HTTP/2 noise), and the stale-derived-items pattern.

## Steps

1. Write the annotation buffer to a temp file (`/tmp/bug_annotation.txt`). Box-drawing header, then: THE LINE (with a caret pointing at the problem), WHAT HAPPENS (bullet chain), BLAST RADIUS, WHY safety nets miss it, FIX OPTIONS, and a NOTE on gotchas. Keep it skimmable.

2. Write a LUA script (`/tmp/bug_view.lua`) — use real Lua power, NOT a lazy one-line label. A good walkthrough uses ALL of:
   - **`vim.diagnostic.set(ns, buf, {...})`** — real ERROR/WARN diagnostics on the exact line+col (gutter signs, underline, virtual_text). Configure with `vim.diagnostic.config({ virtual_text=..., signs=true, underline=true, severity_sort=true })`.
   - **`nvim_buf_set_extmark(buf, ns, row, 0, { virt_lines = {...} })`** — MULTI-LINE hanging annotation blocks below the offending line, tracing the data flow (origin → why-missed → consequence). Each virt_lines entry is a list of `{text, hlgroup}` chunks.
   - **Custom highlight groups** via `vim.api.nvim_set_hl(0, 'BugBad', {fg='#ff8787',bold=true})` etc. — red for the problem, green for the fix, blue for steps.
   - **`vim.fn.sign_define` + `sign_place`** with `linehl` to band the bad lines.
   - **A floating summary window** (`nvim_open_win` with `relative='editor'`, `border='rounded'`, `title`) holding the full ①→②→③→④ chain, blast radius, and the decision prompt. Bind `q` to close it.
   - **Open MULTIPLE files** when the bug spans them (e.g. origin file on top, the missed-safety-net file below via `belowright split`). Land the cursor on the origin line with `nvim_win_set_cursor` + `normal! zz`.

   Source it with a one-line shim `/tmp/bug_view.vim` containing `luafile /tmp/bug_view.lua`, launched via `nvim -S /tmp/bug_view.vim`.

   OFF-BY-ONE: `sign_place lnum=`/`sign place line=` is 1-indexed; `nvim_buf_set_extmark` row and `vim.diagnostic` lnum are 0-indexed (use LINE-1).

   A working ~180-line reference lives at /tmp/bug_view.lua after first use — copy its structure (highlight groups → open files → signs → extmark virt_lines → diagnostics → floating summary → cursor land).

3. Find your own pane, split down, run nvim in the new pane (see the `herdr` skill for the API). Avoid piping `herdr` output directly into `python3 - <<'PY'` — the here-doc consumes stdin and JSON parsing can explode. Write JSON to temp files, then parse those files:

```bash
herdr pane list > /tmp/herdr_panes.json
MY_PANE=$(python3 -c 'import json; j=json.load(open("/tmp/herdr_panes.json")); r=j["result"]; panes=r.get("panes") if isinstance(r,dict) else r; print(next((p["pane_id"] for p in panes if p.get("focused")), panes[0]["pane_id"]))')
herdr pane split "$MY_PANE" --direction down --no-focus > /tmp/herdr_split.json
NEW_PANE=$(python3 -c 'import json; j=json.load(open("/tmp/herdr_split.json")); r=j["result"]; print((r.get("pane") or r)["pane_id"])')
herdr pane run "$NEW_PANE" "cd /ABS/PROJECT && nvim -S /tmp/bug_view.vim"
sleep 2
herdr pane read "$NEW_PANE" --source recent --lines 30   # verify it rendered
```

If the user asks only to "open it in neovim so I can see the change" after a tiny diff, keep it simple: a minimal vim script that opens the changed file, enables line numbers, jumps to the edited line, and centers it is enough. Do not overbuild the full diagnostic floating-window walkthrough unless you're actively explaining a bug.

4. Verify with `pane read` that the annotation + the flagged line actually rendered, THEN tell the user in chat it's in the pane below (plus a TL;DR).

## Chat-side TL;DR format (user preference)

This user wants the chat explanation TIGHT. When you give the TL;DR (alongside the pane), structure it as exactly: **WHICH loop/component → WHAT the issue is → WHY it's happening.** Two lines max when asked for a TL;DR. Lead with the named service/loop, not a preamble. They will ask "tldr" mid-diagnosis and expect that shape immediately.

BREVITY IS THE DEFAULT, NOT JUST FOR TL;DRs. This user reacts strongly to walls of text — actual quotes: "never give me a gigantic wall of text unless i specifically ask for it", "tldr bro". Default every chat reply to a few tight lines. Put the depth in the nvim pane, not the chat. Escalate detail ONLY on explicit request, and incrementally: "a bit longer" means add a paragraph, NOT dump everything. The full multi-section breakdown is opt-in, never the opener.

IDENTITY FIRST: before explaining ANY bug, be certain WHICH component is broken and name it correctly. This user once flagged two loops ("validation" + "ingestion"); only ingestion was broken, and drifting on the name ("wasn't it the validation loop?") cost trust. Confirm the failing component against evidence (logs/DB) and state plainly what's healthy vs broken, so the wrong thing never gets blamed.

DON'T LIE WITH DEFAULTS: when a bug is "value should be X but is None/NULL", do NOT propose coalescing to 0 (or any placeholder) as the semantic fix. None/unknown ≠ 0. This user will reject it: "but it's not a real 0." Distinguish absence-of-data from a real zero, and offer schema-honest options (nullable column, route to side table, skip+log) before any placeholder. A placeholder is at most a labelled "bleed-stop," never the answer.

## Fix the root cause, not the symptom (user preference)

When you propose or build a fix, default to the ROOT-CAUSE fix, not a defensive band-aid. This user rejects symptom-patching hard — actual quotes: "why did you make the stupid change and not the clean delete change", and earlier pushing for the clean fix over a try/except guard.

- A `try/except` that swallows the error, a "skip-and-continue" guard, a coalesce-to-placeholder, or a read-time filter that hides bad state are all BAND-AIDS. They leave the bad data/condition in place and just stop it from crashing here.
- The root-cause fix removes the bad condition at its SOURCE: if a row references deleted data, clean it up at delete time (FK `ON DELETE CASCADE` or a delete trigger); if derived items (issues, queue entries, review tasks) go stale, make them DERIVE FROM THE LIVE DATA CONDITION so they auto-resolve the moment the underlying data is fixed — never standalone rows that drift.
- Generalize: when you see one stale/dead-reference symptom, ask whether it's an instance of a CLASS ("derived items outliving their source"). The user expects one unified fix for the whole class, not N per-symptom patches. Look for the table/column that already models the lifecycle (e.g. an `issues` table with `status`/`auto_resolved`/`entity_id`) and enforce the rule there.
- A defensive guard is acceptable ONLY as an explicitly-labelled secondary safety net AFTER the root-cause fix, never as the primary PR. If you catch yourself rationalizing "the easy change is basically fine because X already handles most of it," stop — that's the trap that got called out twice this session.
- WHEN THE FIX IS A "RESOLUTION PREDICATE" (auto-close stale issues / derive live state), it is the new locus of bugs — see the `derived-state-staleness-reconcile` skill. Two false-positive traps this user caught by eye: (a) a predicate scoped "any related row is OK" instead of the row the item is ACTUALLY about (Cayenne Pepper marked resolved because it was linked in a DIFFERENT dish, to a junk olive-oil SKU); (b) "entity row gone → resolved" when the row vanished due to a RE-UPLOAD, not a fix, so a still-broken recipe got silently closed. Scope the predicate to the item's own context, require evidence for EVERY row in scope, and bias to "still open" on any uncertainty.
- BAND-AID THAT'S ALSO DEAD CODE: if you DO add a skip/guard handler, verify the error actually reaches it. A `try/except` around a call whose callee ALREADY catches that same exception internally (logs + continues / returns "success") is dead code — the handler never fires, and the operation looks successful with corrupt state. This session: an outer worker-loop guard for FK 23503 never fired because `process_dish` caught the upsert exception itself. The fix was to RE-RAISE the specific error at the inner catch so it propagates to the outer handler. Trace the exception's true path before trusting an outer guard — automated review bots flag this reliably.

## Chat brevity (this user)

This user strongly prefers SHORT chat output. When explaining a bug IN CHAT (as opposed to the nvim pane), default to a tight TL;DR: which-thing / what / why / fix, a few lines. Do NOT dump a wall of text unless they explicitly ask for the long version ("a bit longer", "give me the full breakdown"). The detailed walkthrough belongs in the nvim pane and the PR body, not the chat. Frustration signals seen: "never give me a gigantic wall of text unless i specifically ask", "tldr bro". When in doubt, lead with the 2-3 line TL;DR and offer to expand.

## Pitfalls

- GO FULL-LUA ON THE FIRST ATTEMPT. Do not ship a basic `sign` + single-line `virt_text` label and call it done — this user explicitly called that out ("I meant use lua and stuff to make this clear... why are you struggling when it's the same model"). The first render must already use diagnostics + multi-line virt_lines + custom highlight groups + a floating summary. Lazy-first-then-improve burns trust; the capability is there, use it immediately.
- If the user asks to open/label the change in Neovim and then sends a follow-up before you finish, do not treat the follow-up as cancelling the editor task. Finish the pane creation, verify with `herdr pane read`, then answer the follow-up tersely. The user may explicitly say they "didn't mean to interrupt" — keep the UI action moving.
- Do NOT launch nvim in the agent's own terminal tool — it runs sandboxed/invisible and gets SIGTERM'd. Must go through `herdr pane run`.
- Always `--no-focus` on the split so you don't steal the user's cursor.
- Re-read the focused pane id each time; herdr ids compact and are not durable.
- If `computer_use`/desktop capture is flaky on this machine, ignore it — herdr CLI is the reliable path.
- `herdr pane list` JSON shape VARIES: `result` may be a list OR a dict with a `panes` key. Handle both: `r = d["result"]; panes = r["panes"] if isinstance(r, dict) else r`. The focused pane is the one with `focused: true`; your own agent pane is the one with `agent: "hermes"` (use that to target splits even when the user has clicked into another pane).
