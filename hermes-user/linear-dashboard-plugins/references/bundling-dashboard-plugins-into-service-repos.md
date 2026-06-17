# Bundling Hermes dashboard plugins into service repos

Use this when a user wants local/user Hermes dashboard plugins committed into a project repo so another runtime can install them.

## Pattern

1. Keep plugin source under the service wrapper, e.g. `hermes-patricia/plugins/<plugin-name>/dashboard/...`.
2. At runtime startup, copy bundled plugin directories into `$HERMES_HOME/plugins/<plugin-name>` before starting `hermes dashboard` or `hermes gateway run`.
3. Treat the repo copy as reviewable source; treat `$HERMES_HOME/plugins` as the runtime install target.
4. Restart the dashboard/gateway after plugin API changes because `plugin_api.py` routes are imported at startup.

## Startup install example

```python
import shutil
from pathlib import Path

def install_bundled_plugins(hermes_home: Path) -> None:
    source_dir = Path(__file__).resolve().parents[2] / "plugins"
    if not source_dir.is_dir():
        return
    plugins_dir = hermes_home / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    for source in sorted(source_dir.iterdir()):
        if not source.is_dir():
            continue
        target = plugins_dir / source.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
```

## Git pitfalls

- Many repos ignore `dist/`. Dashboard plugin manifests usually point at `dashboard/dist/index.js` and `dashboard/dist/style.css`, so ignored dist bundles must be explicitly included or the plugin ships raw.
- Prefer targeted force-adds over changing global ignore rules:

```bash
git add -f hermes-*/plugins/*/dashboard/dist/index.js hermes-*/plugins/*/dashboard/dist/style.css
```

## Verification

- `python -m py_compile` every `plugin_api.py` and any startup file touched.
- `node --check` every `dashboard/dist/index.js`.
- Smoke-test the startup copy into a temp `HERMES_HOME/plugins` and assert each manifest exists.
- If dashboard auth is enabled, raw curl to `/api/plugins/...` may return 401. Fetch the SPA, extract the injected session token, and call with `X-Hermes-Session-Token`, or verify through `SDK.fetchJSON` in-browser.

## Deployment guidance

Hermes dashboard plugins are not Vercel apps. If the plugin uses Python `plugin_api.py`, runtime env secrets, localhost probes, or SSH tunnels, deploy it inside the Hermes runtime/local dashboard. A hosted Vercel version should be a separate Next.js dashboard with server-side API routes, auth, and secret management.

## Tunneling guidance

For personal/local dashboards, prefer a foreground script for SSH tunnels over automatic UI-started tunnels. The script can use `~/.ssh/id_exe` by default and keep `ssh -N -L ...` in the foreground so `Ctrl-C` stops it. Avoid dashboard buttons that execute arbitrary shell commands unless the runtime is explicitly trusted and hardened.