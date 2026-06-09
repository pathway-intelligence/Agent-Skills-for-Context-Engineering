# Pathway Next dev smoke after `npm run build`

Use this when a Pathway `my-app` worktree has just run `npm run build` and the user wants the dev server/page smoke-checked.

## Symptom

After a successful production build, the already-running dev server can return 500s from stale or racing `.next` artifacts, commonly:

- `.next/server/pages/_app/build-manifest.json` ENOENT
- `.next/static/development/_buildManifest.js.tmp.*` ENOENT

Do not debug page code from that first 500 if tests/build passed. First prove the dev server is clean.

## Reliable cleanup/restart pattern

```bash
APP_DIR=/Users/akash/.herdr/worktrees/pathway-web/<worktree>/my-app
PORT=3001

for p in $(pgrep -f 'next dev|next-server' || true); do
  cwd=$(lsof -a -p "$p" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')
  if [ "$cwd" = "$APP_DIR" ]; then
    kill "$p" || true
  fi
done
sleep 2
rm -rf "$APP_DIR/.next"
```

If using a visible HERDR pane, do not assume `herdr pane run` replaces an existing command. Prefer:

```bash
herdr pane send-text <pane-id> $'\003'
sleep 2
herdr pane send-text <pane-id> "cd $APP_DIR && npx next dev -p $PORT"
herdr pane send-text <pane-id> $'\n'
```

Why `npx next dev -p $PORT`? It avoids Turbopack for deterministic smoke checks when Turbopack is racing its temp manifests. The normal project script may still be `next dev --turbopack`; this is a verification fallback, not a permanent package.json change.

## Verify

```bash
curl -s -o /dev/null -w '/home HTTP %{http_code}\n' "http://localhost:$PORT/home"
```

Only treat page-level app logic as suspect after the clean single-server restart still returns a real route error.