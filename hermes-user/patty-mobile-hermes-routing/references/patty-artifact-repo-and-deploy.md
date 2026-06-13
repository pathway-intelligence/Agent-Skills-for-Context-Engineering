# Patty artifact repo/deploy pitfalls

Use this when a Patty mobile chat artifact shows raw protocol plumbing such as:

```text
PATTY_ARTIFACT_EVENT: {...}
MEDIA:/tmp/report.pdf
MEDIA:/var/data/hermes/report.pdf
artifact upload service is momentarily unreachable
```

## Correct ownership

There are two different codebases involved:

- `pathway-web`: mobile app and Pathway web/mobile gateway (`mobile-app`, `my-app/src/app/api/patty/mobile/*`). Patch this when parsing/visualizing NDJSON events, conversation UI, or gateway translation is wrong.
- `patty`: Hermes Patty VM/profile, skills, tools, and exe.dev deployment (`hermes-patty`). Patch this when Patty is producing wrong artifact instructions, raw `MEDIA:` paths, or needs `create_artifact` behavior.

Do not search all Pathway PRs for "artifact" and blindly patch the first match. If the user says `patty/ repo`, use `pathway-intelligence/patty` and its PRs.

## Raw MEDIA paths

`MEDIA:/...` is not a mobile artifact. It is adapter plumbing for channels that know how to upload local files. Patty mobile cannot fetch VM-local paths like `/tmp/...` or `/var/data/...`.

For generated PDFs/files in Hermes Patty:

1. Generate the file under `/tmp/...` or another VM-local path.
2. Call `create_artifact` with `kind: "file"`, `title`, and `path`.
3. Let `create_artifact` upload the file and return a `PATTY_ARTIFACT_EVENT: ...` line with a real artifact payload.
4. Emit that returned event line exactly, plus at most one short sentence.
5. Never show raw `MEDIA:`, `/tmp`, `/var/data`, signed URLs, or upload-failure stack/plumbing in normal chat text.

The durable fix may be a skill prompt update (`hermes-patty/skills/patty-pdf-reports/SKILL.md`) as much as code: old instructions that say to print/return `MEDIA:/tmp/...pdf` will make Patty repeat the wrong pattern.

## exe.dev deploy pattern

`hermes-patty/deploy/exe-dev/deploy-business.sh` expects to run on the business VM where `/srv/patty/doppler-tokens/<business>.token` and `vm-shared.token` exist. Running it locally usually fails with missing token files.

Preferred laptop deploy to an existing VM:

```bash
./hermes-patty/deploy/exe-dev/create-business-vm.sh <business> \
  --skip-create \
  --reuse-tokens \
  --ref origin/<branch>
```

If Doppler API auth is unavailable locally but VM tokens already exist, SSH to the VM and run the deploy script there:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@hermes-patty-<business>.exe.xyz \
  'bash -lc "cd /srv/patty/deploy-checkouts/patty 2>/dev/null || true; /srv/patty/deploy-checkouts/patty/hermes-patty/deploy/exe-dev/deploy-business.sh <business> origin/<branch>"'
```

For E+ROSE, the canonical deploy business key is `erose` in the create script, while the registry slug is `e-rose`.

## Validation

For `hermes-patty` changes, create/use a Python 3.11 venv if the system Python is too new for pinned dependencies, then run:

```bash
python3.11 -m venv /tmp/patty-hermes-test-venv311
/tmp/patty-hermes-test-venv311/bin/pip install -r hermes-patty/requirements.txt pytest
/tmp/patty-hermes-test-venv311/bin/python -m pytest hermes-patty/tests
```

Treat Python-version failures as setup noise; the reusable lesson is to use a supported Python such as 3.11 for this repo.
