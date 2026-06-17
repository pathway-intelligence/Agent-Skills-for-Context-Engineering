# Patricia/Hermes dashboard plugin packaging notes

Session-derived pattern for moving local Hermes dashboard plugins into the Patricia repo/runtime.

## Runtime placement

Hermes loads user dashboard plugins from `$HERMES_HOME/plugins/<plugin-name>/dashboard/`. If a project repo bundles plugins under something like `hermes-patricia/plugins/<plugin-name>`, add startup logic to copy those directories into `$HERMES_HOME/plugins` before launching Hermes.

Minimal Python shape:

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

Call it inside the wrapper's `prepare_hermes_home()` before writing config and starting `hermes gateway run`.

## Git tracking trap

Many repos ignore `dist/`. Hermes dashboard plugin manifests often reference `dashboard/dist/index.js` and `dashboard/dist/style.css`, so a copied plugin can look complete locally while shipping without browser assets.

Verify with:

```bash
git status --short --untracked-files=all
git check-ignore -v hermes-patricia/plugins/*/dashboard/dist/index.js || true
```

If needed, force-add only plugin dist artifacts:

```bash
git add -f hermes-patricia/plugins/*/dashboard/dist/index.js \
  hermes-patricia/plugins/*/dashboard/dist/style.css
```

## Secrets and deployment boundary

Keep secrets out of the repo:

- `LINEAR_API_KEY` belongs in the runtime env for Linear-backed plugins.
- exe.dev SSH keys belong on the operator's machine or provisioned runtime, not in plugin config.
- Tunnel commands can be committed as templates/config if they do not embed secrets.

These plugins are for a local/Patricia Hermes runtime. Do not pitch them as directly Vercel-deployable. A Vercel dashboard should be a separate app with server-side routes, proper auth, and managed secrets.

## Verification checklist

- `python -m py_compile` all plugin `plugin_api.py` files and wrapper startup file.
- `node --check` all plugin `dashboard/dist/index.js` files.
- Smoke-test bundled plugin installation into a temp `$HERMES_HOME/plugins`.
- If verifying mounted API with curl, include the dashboard's `X-Hermes-Session-Token`; raw unauthenticated curl can correctly return 401.
