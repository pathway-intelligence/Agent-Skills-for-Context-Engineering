# Patrick Inspector Profile Lens Notes

## Context

A Patrick dashboard inspector was added as a Hermes dashboard plugin. The first pass registered the plugin and exposed root Patrick runtime state, but the user correctly pointed out that it was not useful enough for different profiles. The fix was to make the inspector profile-aware.

## Durable Lessons

- A dashboard runtime inspector should treat profiles as first-class entities, not as loose docs in one flat list.
- `default` lives at `HERMES_HOME/`; named profiles live at `HERMES_HOME/profiles/<name>/`.
- The useful comparison fields per profile are:
  - docs: `SOUL.md`, `SYSTEM.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `profile.yaml`, `config.yaml`, memory docs when present;
  - sanitized config;
  - skill summary/count from that profile's own `skills/` tree;
  - enabled toolsets and resolved tool count from that profile config;
  - model/config/plugin/MCP quality levers for that profile.

## Implementation Pattern

Backend shape:

```python
def _profile_dir(home: Path, name: str) -> Path:
    return home if name == "default" else home / "profiles" / name


def _profile_summary(home: Path, name: str) -> dict[str, Any]:
    root = _profile_dir(home, name)
    profile_yaml = _load_yaml(root / "profile.yaml")
    config = _sanitize(_load_yaml(root / "config.yaml"))
    skills = _collect_skills(root)
    docs = []
    for filename in (
        "SOUL.md", "SYSTEM.md", "AGENTS.md", "CLAUDE.md", "README.md",
        "profile.yaml", "config.yaml", "memories/MEMORY.md", "memories/USER.md",
    ):
        row = _doc(root / filename, kind="profile-file", profile=name)
        if row:
            docs.append(row)
    return {
        "name": name,
        "path": str(root),
        "description": str(profile_yaml.get("description") or "") if profile_yaml else "",
        "config": config,
        "quality": _quality(config, root) if config else [],
        "toolsets": _collect_toolsets(config) if config else empty_toolset_payload,
        "skills": skills,
        "docs": docs,
        "doc_count": len(docs),
        "exists": root.exists(),
    }
```

Frontend shape:

- Add profile selector/cards near the top of the page.
- Keep global snapshot metadata, but scope the docs/tools/skills/config tabs to the selected profile.
- Display counts on each profile card: docs, skills, enabled/resolved tools.

## Live Verification Example

Through an SSH tunnel to a VM-local dashboard:

```bash
ssh -f -N -L 127.0.0.1:9919:127.0.0.1:9119 \
  -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes \
  exedev@hermes-patrick.exe.xyz
```

Then query the plugin API using the dashboard session token from `/`:

```python
import json, re, urllib.request
base = 'http://127.0.0.1:9919'
html = urllib.request.urlopen(base + '/').read().decode('utf-8', 'replace')
token = re.search(r'__HERMES_SESSION_TOKEN__=*** html).group(1)
req = urllib.request.Request(
    base + '/api/plugins/patrick-inspector/snapshot',
    headers={'X-Hermes-Session-Token': token},
)
data = json.load(urllib.request.urlopen(req))
print([(p['name'], p['doc_count'], p['skills']['count'], p['toolsets']['enabled_tool_count'])
       for p in data['profile_summaries']])
```

Expected shape from Patrick production at the time of implementation:

```text
[('default', 4, 89, 21),
 ('patapop-1', 4, 100, 35),
 ('patapop-2', 3, 100, 35),
 ('patapop-3', 3, 100, 35),
 ('patapop-base', 3, 100, 35),
 ('patapop-reviewer', 3, 96, 34)]
```

Counts will drift as skills/config change; the durable invariant is that profile summaries exist and differ by profile.

## Operator UX Lesson

When the user asks "what about different profiles", do not defend the current implementation. Add the profile lens and verify real profile data. The user is asking for operational observability, not a description of how profiles technically exist.

When the user asks why they cannot see "all plugins" or a Pathway fleet tab, assume dashboard-scope confusion before assuming missing code. Local Hermes (`localhost:9119`, usually `~/.hermes`) and Patrick VM through an SSH tunnel (`localhost:9919`, usually `/var/data/hermes`) have separate plugin registries. Check `/api/status` and `/api/dashboard/plugins` for the exact dashboard the user is viewing, then install/copy the plugin into that `HERMES_HOME/plugins` if the goal is to see it there.
