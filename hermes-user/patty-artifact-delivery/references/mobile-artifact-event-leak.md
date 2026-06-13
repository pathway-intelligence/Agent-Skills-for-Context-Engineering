# Mobile artifact event leak pattern

## Symptom

The mobile chat shows raw plumbing like:

```text
PATTY_ARTIFACT_EVENT: {"type":"artifact","artifact":{...}}
```

followed by normal prose such as “I generated the report and attached it above.”

## Diagnosis

If Patty emits the marker, Patty is probably doing the right backend/tool contract. The leak is usually in `pathway-web/mobile-app`: streamed token deltas are being rendered as visible narration before the final parser strips artifact markers.

Relevant mobile files:

- `mobile-app/src/lib/pattyStream.ts` — marker extraction and NDJSON parsing
- `mobile-app/src/hooks/usePattyRuntime.ts` — runtime loop that decides whether streamed events become working notes, final bubble text, or artifact chips
- `mobile-app/src/components/chat/messages.tsx` — artifact chip rendering
- `mobile-app/src/components/chat/DocumentViewer.tsx` — markdown/file viewer

## Fix pattern

Patch the mobile runtime, not just the parser:

1. Import/reuse the shared `extractPattyArtifactEvents` helper.
2. Keep a per-turn `seenArtifacts` set and `recordArtifactOnce()` helper to avoid duplicate chips when both stream and final output contain the same marker.
3. On explicit `event.type === 'artifact'`, record the chip and do not add anything to prose.
4. On `event.type === 'token'`, append to narration but watch for `PATTY_ARTIFACT_EVENT:`.
   - If marker JSON is incomplete, hide everything from the marker onward in live notes.
   - Once complete, extract artifacts, record/dedupe chips, and replace narration with cleaned text.
5. On `event.type === 'final'`, run extraction again and store only cleaned final text.
6. Before rendering the final bubble, run one final extraction pass over `(finalText ?? narration)`.

## Validation

- Existing `pattyStream` parser tests prove marker extraction, but the leak can still happen in runtime token handling. Run parser tests anyway, then typecheck the mobile app.
- If full typecheck is blocked by unrelated WIP errors, grep the typecheck output for the touched files and report the unrelated blockers precisely.
- If possible, manually trigger a short Markdown artifact report and verify the visible chat shows an artifact chip/viewer, not the raw marker.
