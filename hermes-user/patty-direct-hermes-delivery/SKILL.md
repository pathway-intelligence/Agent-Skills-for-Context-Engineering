---
name: patty-direct-hermes-delivery
description: Use when debugging or implementing Patty mobile/direct-Hermes VM chat transport, generated file artifacts, Supabase Storage delivery, or exe.dev reachability for business-scoped Patty deployments.
version: 1.0.0
author: Hermes
license: proprietary
---

# Patty Direct Hermes Delivery

## When to use

Use this for Patty work involving:

- pathway-web/mobile routes talking directly to a business-scoped Hermes VM on exe.dev.
- `Failed to reach Patty Hermes service`, `Upstream API error`, stale VM routing, or direct-Hermes auth failures.
- Patty-generated PDFs/files, `create_artifact`, `PATTY_ARTIFACT_EVENT`, mobile file cards, or Supabase Storage delivery.
- Deciding between VM-local files, mounted storage, and durable object storage.

## Core rule: separate the two kitchens

There are two separate classes of failure:

1. Transport reachability: pathway-web/mobile must reach the Hermes api_server on the VM.
2. File/artifact delivery: Patty-generated files must become durable app-readable artifacts.

Do not tell the user a file/artifact PR fixes an “unreachable” mobile error unless you verified the app reached the VM and received the artifact event. If the route cannot fetch the VM, artifact parsing never starts.

## Direct-Hermes mobile route

The mobile API route in pathway-web is typically:

- `my-app/src/app/api/patty/mobile/chat/route.js`

The critical upstream fetches are:

- `${baseUrl}/v1/runs` for async mode.
- `${baseUrl}/v1/chat/completions` for streaming mode.

The common user-facing transport error is:

- `Failed to reach Patty Hermes service`

That comes from the fetch catch block. Treat it as network/auth/routing until proven otherwise.

## Env contract

pathway-web/mobile direct-Hermes routing uses server-side env:

- `PATTY_HERMES_DIRECT_URLS`: JSON map, businessId -> VM base URL.
- `PATTY_HERMES_DIRECT_KEYS`: JSON map, businessId -> Hermes api_server key.
- `PATTY_HERMES_API_KEY`: optional shared fallback.
- `EXEDEV_VM_TOKENS`: JSON map, businessId -> exe.dev proxy token.
- `EXEDEV_VM_TOKEN`: optional shared fallback.

Headers to the VM should include:

- `Authorization: Bearer <Hermes API_SERVER_KEY>`
- `X-Exedev-Authorization: Bearer <exe.dev token>`
- session continuity headers where applicable, such as `X-Hermes-Session-Id` or `X-Hermes-Session-Key`.

Business IDs must match across URL/key/token maps. A VM can be healthy while the deployed app is unreachable because Vercel env is stale, missing, or keyed to the wrong business ID.

## VM-side verification

Before blaming app code, verify the VM:

- Docker publishes Hermes api_server as host `127.0.0.1:8000 -> container :8765`.
- Health/readiness may be separate on host `:8080`.
- VM-local checks:
  - `GET http://127.0.0.1:8080/health`
  - `GET http://127.0.0.1:8000/v1/models` with Hermes bearer key
- External checks:
  - `POST https://<vm-host>/v1/chat/completions`
  - `POST https://<vm-host>/v1/runs` when mobile async mode is enabled

Do not assume `/v1/runs` works just because `/v1/chat/completions` streams. Test the exact endpoint used by the app mode.

## Patty-generated files

Correct agent-facing file flow:

1. Patty generates the local file on the VM.
2. Patty calls `create_artifact(kind="file", path="/tmp/...")`.
3. Hermes emits/propagates the returned `PATTY_ARTIFACT_EVENT`.
4. pathway-web/mobile parses the event and renders a file card/download affordance.

Never expose `MEDIA:/tmp/...`, raw `/tmp` paths, signed URLs, `/var/data` paths, or upload plumbing to the user.

## Durable storage direction

Supabase Storage is object storage, not a POSIX filesystem. Avoid FUSE/rclone “mount it as a folder” approaches for Patty artifacts. They add fragile cache/race/mount lifecycle behavior and make create-only guarantees harder to reason about.

Preferred approach:

- `create_artifact` uploads VM-local files immediately to Supabase Storage.
- Scope object paths to the deployed business prefix, e.g. `patty-workspaces/{business_id}/artifacts/{session_id}/{artifact_id}.pdf`.
- Enforce create-only/no overwrite, max file size, allowed MIME types, and no cross-business paths in the tool/backend.
- Return artifact metadata/storage path. App-side APIs issue signed read URLs/cards.

## User communication

If the user is frustrated or asks for TL;DR, answer with the exact failing layer first:

- “Transport/env unreachable”
- “Artifact event contract”
- “Durable storage/signing”

Do not blend all three into a long essay unless asked. Keep it crisp, then offer the next verification step.

## References

- `references/direct-hermes-mobile-files.md` has a condensed runbook for the direct-Hermes mobile/files triage pattern from a real Patty debugging session.
