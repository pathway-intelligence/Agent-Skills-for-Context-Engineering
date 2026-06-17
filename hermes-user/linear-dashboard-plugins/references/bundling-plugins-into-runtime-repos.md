# Bundling dashboard plugins into Patricia/Hermes runtime repos

Use this when a locally working Hermes dashboard plugin needs to live inside a repo-owned Hermes runtime/container, such as Patricia's `hermes-patricia` wrapper.

## Key lesson

Committing plugin source under the repo is not enough if the runtime rewrites `HERMES_HOME` on startup. Hermes discovers user plugins from `$HERMES_HOME/plugins/<name>/dashboard/`, so the wrapper/container must install bundled plugins into that directory before launching Hermes.

## Repo layout

A reviewable bundled plugin should include:

- `<runtime>/plugins/<plugin-name>/CONTEXT.md` when useful
- `<runtime>/plugins/<plugin-name>/dashboard/manifest.json`
- `<runtime>/plugins/<plugin-name>/dashboard/plugin_api.py`
- `<runtime>/plugins/<plugin-name>/dashboard/dist/index.js`
- `<runtime>/plugins/<plugin-name>/dashboard/dist/style.css`

## Startup install pattern

Add this kind of logic to the Hermes wrapper before `hermes gateway run` / dashboard startup:

```python
import shutil
from pathlib import Path

def install_bundled_plugins(config):
    source_dir = Path(__file__).resolve().parents[2] / "plugins"
    if not source_dir.exists() or not source_dir.is_dir():
        return

    plugins_dir = config.hermes_home / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)
    for source in sorted(source_dir.iterdir()):
        if not source.is_dir():
            continue
        target = plugins_dir / source.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
```

Call it from `prepare_hermes_home()` before writing/launching the runtime that will scan plugins.

## Git pitfall: ignored dist bundles

Many repos ignore `dist/` globally. Hermes dashboard plugin manifests point at `dashboard/dist/index.js` and `dashboard/dist/style.css`, so missing dist files make the plugin ship raw.

Check and force-add plugin dist assets intentionally:

```bash
git check-ignore -v <runtime>/plugins/<name>/dashboard/dist/index.js || true
git add -f \
  <runtime>/plugins/<name>/dashboard/dist/index.js \
  <runtime>/plugins/<name>/dashboard/dist/style.css
```

Do not loosen global `.gitignore` just to ship plugin assets unless that broader change is desired.

## Verification checklist

- `python -m py_compile` every `plugin_api.py` and changed wrapper file.
- `node --check` every `dashboard/dist/index.js`.
- Run an installer smoke test with a temporary `HERMES_HOME` and verify each plugin manifest appears under `plugins/<name>/dashboard/manifest.json`.
- Restart the dashboard/runtime after adding or changing `plugin_api.py`.
- Verify `/api/dashboard/plugins` lists the plugin and `has_api: true`.
- Verify static files return 200 under `/dashboard-plugins/<name>/dist/...`.
- Verify plugin APIs with the dashboard session token (`X-Hermes-Session-Token`), not raw unauthenticated curl.

## Vercel deployment guidance

Hermes dashboard plugins with Python `plugin_api.py` routes are not Vercel pages. Deploy them with the Hermes runtime that mounts them: local dashboard, VM/container profile, or another Hermes process with the plugin installed.

If the user wants Vercel, build a separate web dashboard with server-side API routes, auth, and secret management. Never expose Linear/API keys in client JS, and do not point a public Vercel client directly at localhost/Hermes dashboard APIs.
