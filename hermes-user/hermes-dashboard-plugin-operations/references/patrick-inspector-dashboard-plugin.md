# Patrick Inspector Dashboard Plugin Session Notes

## Durable lesson

When adding the Patrick Inspector dashboard tab, static dashboard assets loaded while backend API routes returned 401/fell through. The root cause was not auth at first — the plugin directory lacked a real Hermes plugin entrypoint.

A Hermes dashboard plugin still needs:

- `plugin.yaml`
- `__init__.py`
- `register(...)` function, even if no hooks are registered
- `dashboard/manifest.json`
- `dashboard/dist/index.js`
- optional `dashboard/dist/style.css`
- optional `dashboard/plugin_api.py` exposing FastAPI `router`

No-op register for dashboard-only plugins:

```python
from __future__ import annotations


def register(*_args, **_kwargs) -> None:
    return None
```

## Verification pattern used

1. Syntax checks:

```bash
node --check plugins/<plugin>/dashboard/dist/index.js
python -m py_compile plugins/<plugin>/dashboard/plugin_api.py
```

2. Temporary dashboard smoke test:

```bash
TMP=/tmp/hermes-plugin-smoke
rm -rf "$TMP"
mkdir -p "$TMP/plugins"
cp -R plugins/<plugin> "$TMP/plugins/"
cat > "$TMP/config.yaml" <<'YAML'
provider: openai
model: gpt-5.5
plugins:
  enabled: [<plugin>]
YAML
HERMES_HOME="$TMP" hermes dashboard --host 127.0.0.1 --port 9137 --no-open --skip-build
```

3. Asset/tab checks:

```bash
curl -fsS http://127.0.0.1:9137/dashboard-plugins/<plugin>/manifest.json
curl -fsS http://127.0.0.1:9137/<tab-path> | head
```

4. API route check needs session token. Plain unauthenticated curl to `/api/plugins/<plugin>/...` can return 401 even when mounted correctly.

Extract the token from the dashboard shell and call with:

```bash
curl -fsS \
  -H "X-Hermes-Session-Token: $TOKEN" \
  http://127.0.0.1:9137/api/plugins/<plugin>/snapshot
```

## Production verification pattern

On the VM/local host running the dashboard:

```bash
curl -fsS http://127.0.0.1:<dashboard-port>/api/status
curl -fsS http://127.0.0.1:<dashboard-port>/dashboard-plugins/<plugin>/manifest.json
curl -fsS http://127.0.0.1:<dashboard-port>/<tab-path> | head
```

If the service wrapper regenerates `HERMES_HOME`, confirm the generated `config.yaml` includes the plugin and the plugin directory is bootstrapped into the runtime Hermes home.

## Pitfall

Do not hard-code a dashboard session token through env and assume it is the one served by a running process unless verified. The dashboard injects the real token into the SPA HTML; extract that token for smoke tests.
