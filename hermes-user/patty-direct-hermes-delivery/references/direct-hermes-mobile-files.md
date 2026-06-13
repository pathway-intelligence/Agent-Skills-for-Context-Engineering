# Direct Hermes mobile files/reachability session notes

## What happened

A Patty PDF/file delivery fix was made in the `patty/` repo, but the user still saw “unreachable” in mobile. The important correction was that the file/artifact contract and the mobile VM transport are separate.

## Correct PR class

Patty file contract PR shape:

- Repo: `pathway-intelligence/patty`
- Area: `hermes-patty/skills/patty-pdf-reports/SKILL.md` and tests
- Fix class: generated reports must call `create_artifact(kind="file", path="/tmp/...")` and emit `PATTY_ARTIFACT_EVENT`; no `MEDIA:/tmp` paths in user-visible responses.

## The unreachable layer

The user-facing error came from pathway-web/mobile route code before artifact parsing:

- Route: `my-app/src/app/api/patty/mobile/chat/route.js`
- Upstream fetches:
  - async: `${baseUrl}/v1/runs`
  - streaming: `${baseUrl}/v1/chat/completions`
- Catch response:
  - `{ error: 'Failed to reach Patty Hermes service' }`

Treat this as direct-Hermes transport/env: URL map, Hermes api key, exe.dev token, business ID mismatch, stale deployment env, or exact endpoint mismatch.

## Verification pattern

1. Confirm VM health and port mapping over SSH:
   - container publishes host `127.0.0.1:8000` to container `8765`
   - health on host `8080` may be separate
2. VM-local probe:
   - `GET http://127.0.0.1:8000/v1/models` with `Authorization: Bearer <API_SERVER_KEY>`
3. External probe:
   - `POST https://<vm>/v1/chat/completions` with both Hermes bearer and `X-Exedev-Authorization`
4. If mobile uses async mode, probe `/v1/runs` separately.
5. Then inspect deployed Vercel env maps and business ID keys.

## Supabase Storage decision

The user asked whether to mount the business Supabase folder on the VM and make it append-only. The correct durable lesson:

- Supabase Storage is object storage, not a real folder/filesystem.
- Avoid FUSE/rclone mounts for Patty artifacts.
- Use create-only business-prefixed object uploads from `create_artifact` instead.

Object path pattern:

`patty-workspaces/{business_id}/artifacts/{session_id}/{artifact_id}.pdf`

Enforce in tool/backend:

- business prefix only
- create-only/no overwrite
- max file size
- allowed MIME types
- no raw `/tmp`, `MEDIA:/`, signed URL, or `/var/data` exposure in chat text

## Communication lesson

When the user asks for TL;DR or is clearly frustrated, answer with the layer in one or two lines first. Example:

“Unreachable is the mobile route failing to fetch the VM (`/v1/runs` or `/v1/chat/completions`). The artifact PR only fixes how Patty reports files after the VM has been reached.”
