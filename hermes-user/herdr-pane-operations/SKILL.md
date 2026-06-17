---
name: herdr-pane-operations
description: Use herdr CLI to control panes when running inside a herdr-managed terminal, especially when the user says to use the pane below or corrects with “herdr”.
version: 1.0.0
author: Hermes
license: UNLICENSED
metadata:
  hermes:
    tags: [herdr, terminal, panes, multiplexer]
---

# Herdr Pane Operations

Use when `HERDR_ENV=1` and the task involves controlling or reading another terminal pane. Trigger phrases include “herdr”, “use my pane below”, “pane below”, “that pane”, “run it in the other pane”, or the user correcting you with “herdr bro”.

## Rule

If herdr is available, use the `herdr` CLI instead of macOS visual `computer_use` for terminal panes. Visual screenshots are slower, noisier, and easier to aim at the wrong pane.

## Workflow

1. Confirm herdr:

```bash
echo "$HERDR_ENV"
command -v herdr
```

2. Discover panes:

```bash
herdr pane list > /tmp/herdr-panes.json
python3 - <<'PY'
import json
j=json.load(open('/tmp/herdr-panes.json'))
for p in j['result']['panes']:
    if p.get('focused') or p.get('agent') or 'patricia' in p.get('cwd',''):
        print(p['pane_id'], p.get('focused'), p.get('agent'), p.get('agent_status'), p.get('cwd'), p.get('foreground_cwd'))
PY
```

3. Read candidate panes before acting:

```bash
herdr pane read <pane-id> --source recent-unwrapped --lines 80
```

4. Run commands in the intended shell pane:

```bash
herdr pane run <pane-id> 'bash /tmp/script.sh'
herdr wait output <pane-id> --match 'Done.' --timeout 180000
herdr pane read <pane-id> --source recent-unwrapped --lines 120
```

## Pitfalls

- Pane IDs are not durable. Re-run `herdr pane list` after panes close or split; do not reuse stale IDs.
- Do not assume the visually focused terminal is the requested pane. Use `focused=true`, cwd, foreground cwd, and recent output to identify it.
- For complex multi-line shell, write a script file first, then `herdr pane run <pane> 'bash /tmp/script.sh'`. This avoids quote explosions when sending text through herdr.
- If the user explicitly says “herdr bro”, stop using `computer_use` for that terminal task and switch to this workflow immediately.
