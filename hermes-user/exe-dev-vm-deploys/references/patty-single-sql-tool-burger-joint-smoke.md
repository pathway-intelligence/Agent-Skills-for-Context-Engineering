# Patty single SQL read tool smoke deploy — Patty's Burger Joint

Use this reference when testing a Patty runtime change on one business VM before broader rollout.

## Scenario

A Patty runtime was reduced from many domain-specific read tools to one scoped SQL read tool, `run_sql_query`, with business workflows moved into skills. The smoke target was Patty's Burger Joint on exe.dev.

## Local verification pattern

1. Run unit tests with PyYAML available:

```bash
uv run --with pyyaml python -m unittest hermes-patty/tests/test_service.py
```

2. Verify generated tool catalog locally for the target business context:

```bash
uv run --with pyyaml python - <<'PY'
import os, sys, yaml
from pathlib import Path
root = Path.cwd()
sys.path.insert(0, str(root / 'hermes-patty/src'))
os.environ.update({
  'PATTY_BUSINESS_ID': '8a99d080-84ff-4f8a-a92a-e997e48f277e',
  'PATTY_BUSINESS_SLUG': 'patty-s-burger-joint',
  'PATTY_BUSINESS_NAME': "Patty's Burger Joint",
  'PATTY_USER_ID': '5557028e-07ff-4feb-a98f-cbec278bddd9',
  'PATTY_RESTAURANT_IDS': 'def3118f-594f-48ff-bfc3-bf83eb3afa09,fe66a5a2-1c3a-494d-9177-c760058c9571,db49392b-f497-47c4-8be3-128ce79337de',
  'HERMES_INTERNAL_API_KEY': 'secret',
  'HERMES_PROVIDER': 'custom',
  'HERMES_MODEL': 'dummy',
})
from hermes_patty.config import service_config
from hermes_patty.patty_tools import create_patty_tools
from hermes_patty.start import build_config_yaml
config = service_config(require_patty_scope=False)
tools = create_patty_tools(config)
print(config.patty_tool_groups)
print(list(tools.keys()))
print(yaml.safe_load(build_config_yaml(config))['mcp_servers']['patty']['tools']['include'])
PY
```

Expected:

```text
[]
['run_sql_query']
['run_sql_query']
```

## Tar-stream smoke deploy pattern

Use a preloaded checkout to avoid depending on VM-side git. Stream the working tree, atomically swap it into `/srv/patty/deploy-checkouts/patty`, then run the VM deploy script with `PATTY_SKIP_GIT=1` and a visible deploy commit marker.

```bash
remote='exedev@hermes-patty-pattys-burger-joint.exe.xyz'
new_dir='/srv/patty/deploy-checkouts/patty.new'
old_dir='/srv/patty/deploy-checkouts/patty'
backup_dir="/srv/patty/deploy-checkouts/patty.backup.$(date -u +%Y%m%d%H%M%S)"
ssh -o BatchMode=yes "$remote" "rm -rf '$new_dir' && mkdir -p '$new_dir'"
tar --no-xattrs \
  --exclude='.git' \
  --exclude='dish_matcher_env' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.pytest_cache' \
  --exclude='node_modules' \
  -czf - . | ssh -o BatchMode=yes "$remote" "tar -xzf - -C '$new_dir'"
ssh -o BatchMode=yes "$remote" "mv '$old_dir' '$backup_dir' && mv '$new_dir' '$old_dir'"
ssh -o BatchMode=yes "$remote" "cd '$old_dir' && PATTY_SKIP_GIT=1 PATTY_DEPLOY_COMMIT=<sha>-dirty ./hermes-patty/deploy/exe-dev/deploy-business.sh patty-s-burger-joint"
```

## Runtime verification

```bash
ssh -o BatchMode=yes exedev@hermes-patty-pattys-burger-joint.exe.xyz \
  'cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && curl -fsS http://127.0.0.1:8080/health && echo && curl -fsS http://127.0.0.1:8080/ready && echo && docker compose -p patty-s-burger-joint ps'
```

Verify tools inside the container:

```bash
ssh -o BatchMode=yes exedev@hermes-patty-pattys-burger-joint.exe.xyz \
  "cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && docker compose -p patty-s-burger-joint exec -T hermes-patty python -c 'from hermes_patty.config import service_config; from hermes_patty.patty_tools import create_patty_tools; c=service_config(require_patty_scope=False); print(c.patty_business_id); print(c.patty_tool_groups); print(list(create_patty_tools(c).keys()))'"
```

Exercise `run_sql_query` against the scoped DB:

```bash
ssh -o BatchMode=yes exedev@hermes-patty-pattys-burger-joint.exe.xyz "cd /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev && docker compose -p patty-s-burger-joint exec -T hermes-patty python - <<'PY'
import asyncio
from hermes_patty.config import service_config
from hermes_patty.patty_context import build_state
from hermes_patty.patty_tools import create_patty_tools
from patty_tools.request_context import set_request_state
async def main():
    c = service_config(require_patty_scope=False)
    set_request_state(build_state(c))
    tool = create_patty_tools(c)['run_sql_query']
    quote = chr(39)
    sql = 'select current_setting(' + quote + 'app.business_id' + quote + ', true) as business_id'
    result = await tool.handler({'sql': sql, 'max_rows': 5})
    print(result.get('is_error', False))
    print(result['content'][0]['text'])
asyncio.run(main())
PY"
```

Expected scoped result includes Burger Joint business id:

```text
False
"business_id": "8a99d080-84ff-4f8a-a92a-e997e48f277e"
```

## Pitfalls captured

- If `/ready` returns 503 with `gateway_status: http_401`, inspect container logs for `API server rejected invalid API key`. In this session the fix was making `service_config()` derive `HERMES_INTERNAL_API_KEY` from `API_SERVER_KEY` when the latter is the only business key present.
- Verify all expected compose services. The deploy script's `up -d --remove-orphans hermes-patty` can remove `hermes-dashboard` and `public-router` sidecars if they are not part of the compose target.
- Avoid shell quote fights when testing SQL literals over nested SSH/docker/python. Build `'app.business_id'` in Python with `chr(39)` or pass SQL through a safer fixture script.
