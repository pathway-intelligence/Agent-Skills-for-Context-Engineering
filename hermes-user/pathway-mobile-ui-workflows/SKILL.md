---
name: pathway-mobile-ui-workflows
description: Use when implementing UI-visible changes in the Pathway/Patty Expo mobile app, especially chat shell, overlays, files, conversations, and native interaction surfaces.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [macos, linux]
metadata:
  hermes:
    tags: [pathway, patty, mobile, expo, react-native, ui, worktrees]
---

# Pathway Mobile UI Workflows

Use this for UI-visible work in `pathway-web/mobile-app`: Patty native chat, headers, overlays, files, conversations, composer, Expo routing, and React Native styling.

## Workflow

1. Confirm the requested base branch/worktree before editing.
   - Run `git status --short`, `git branch --show-current`, and `git worktree list`.
   - If the current source worktree is dirty, do not pile onto it. Create a sibling worktree and fresh branch from the requested base branch.
   - Example shape: `git worktree add /path/to/new-worktree -b feat/<new-branch> <requested-base-branch>`.

2. Inspect the real mobile components before coding.
   - Common chat shell files:
     - `mobile-app/app/index.tsx`
     - `mobile-app/src/components/chat/ChatHeader.tsx`
     - `mobile-app/src/components/overlays/ConversationsOverlay.tsx`
     - `mobile-app/src/components/overlays/FilesOverlay.tsx`
     - `mobile-app/src/components/icons/Iconoir.tsx`
   - Preserve existing providers and runtime wiring unless the task explicitly asks for routing/runtime changes.

3. Make the smallest UI change that matches the product request.
   - Prefer reusing existing overlays, haptics, icon primitives, theme tokens, and pressable components.
   - For menu/navigation requests, wire into existing state in `app/index.tsx` instead of inventing a parallel navigation system.
   - Keep the Patty mobile visual language restrained: shadcn/Radix-ish, green accent, clean native surfaces, no redundant badges or noisy status chrome.
   - For icon polish, first verify whether a real coherent icon family is already installed or acceptable to add. If the user asks for a themed set, prefer a consistent pack such as `lucide-react-native` over sprinkling bespoke SVGs into a misleading local wrapper. Only add custom SVG icons for genuinely product-specific shapes the pack cannot cover, and name/organize them honestly.
   - Food-coded icons should be immediately legible and subtle: `Hamburger` can be the top-left menu affordance, `ConciergeBell` can cue “order up” / new conversation, and `ReceiptText` can cue files/invoices. Keep stroke width, size, and color treatment consistent; do not mix random generic icons with food icons in the same visible cluster.
   - When the user wants to review icon shapes, generate a small local HTML/SVG preview with the exact icon paths or package icons at large and real app sizes (e.g. 32/24/18px), then open it in Vivaldi or the requested browser before finalizing/pushing. See `references/lucide-food-icons.md` for a known-good Patty mobile set.

4. Validate with real commands from `mobile-app/package.json`.
   - If dependencies are absent in a fresh worktree, run `npm ci` first; do not treat `tsc: command not found` as a durable project failure.
   - Run at minimum:
     - `npm run typecheck`
     - `npm run lint`
     - `npm test`
   - Do not pass Jest-only flags such as `--runInBand` to Vitest. Use plain `npm test` unless the package scripts document another Vitest-compatible option.

5. Handoff clearly.
   - Include worktree path, branch, changed files, commands run, and exact pass/fail results.
   - Do not claim visual behavior was verified in a simulator unless actually exercised in Expo/Xcode/device.

## Pitfalls

- Do not edit a dirty feature worktree when the user asked for a new worktree off that branch. Dirty state may be someone else’s half-cooked mise en place.
- Do not create new file/conversation storage or routing for UI-only menu changes; reuse `FilesOverlay`, `ConversationsOverlay`, and current session state.
- Artifact event leaks are a mobile runtime bug, not a Patty/reporting bug. If the UI shows raw `PATTY_ARTIFACT_EVENT: {...}`, patch the stream/runtime layer to parse markers from both final text and token deltas, hide incomplete marker JSON while it streams, record a document chip/artifact once complete, dedupe repeated artifacts, and strip the marker from bubbles/working notes.
- Do not commit unless explicitly authorized.
- Do not record transient fresh-worktree setup errors as project facts; capture the fix or retry pattern instead.
- Patty artifact events can arrive as streamed token text before final output. If `PATTY_ARTIFACT_EVENT: {...}` leaks into the visible mobile bubble or working notes, patch the mobile runtime rather than Patty: parse markers from both token deltas and final text, hide incomplete marker JSON while it streams, record/dedupe the artifact chip, and strip the marker from all visible prose.
