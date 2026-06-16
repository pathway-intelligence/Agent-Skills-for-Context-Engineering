---
name: pathway-patty-web-ui
description: Use when styling or troubleshooting the Pathway web Patty chat UI, especially when aligning `/patty` with the mobile app design language.
license: UNLICENSED
---

# Pathway Patty Web UI

Use this for Pathway web Patty chat work: `/patty`, chat sidebar, welcome screen, conversation view, composer, activity/sidebar chrome, and visual alignment with `mobile-app`.

## Core rule

Preserve chat behavior. Restyle in place unless the user explicitly asks for IA/layout changes. Do not break seeded sessions, Google/login flow, session history, file attachments, slash commands, mode toggles, or activity panels.

## Match mobile: paper first, green as seasoning

The mobile Patty direction is the "editorial GM": warm paper, serif wordmark/replies, hairline rules, glass chrome, and subtle green presence.

When making web Patty match mobile:

1. Inspect mobile sources when available:
   - `mobile-app/src/design/theme.ts`
   - `docs/mobile-patty-design-language.md`
   - mobile chat components: `ChatHeader.tsx`, `Composer.tsx`, `Thread.tsx`, `EmptyState.tsx`
2. Use a white/cream paper canvas, not a green wash:
   - paper: `#FEFCF6`, `#FAF8F1`
   - warm card/glass: `#FFFDF8`
   - ink: `#171A16`
   - muted ink: `#5B6157`
   - hairline: `#E9E3D5`
3. Green should be restrained:
   - primary action: `#1B4332`
   - tiny presence details: assistant orb/avatar, focus rings, subtle speckles
   - avoid large mint/green gradients; if the user says "too green", reduce radial green backgrounds first.
4. Assistant replies should feel editorial: serif display/body treatment is acceptable inside Patty reply content and wordmark, while regular app UI can remain system/shadcn.
5. User messages can remain deep forest bubbles. Patty replies should not become heavy green bubbles; mobile treats Patty's words as the publication on paper.
6. Composer/header/sidebar chrome should look like translucent white glass over paper, with subtle border/rim/shadow. Glass is chrome only, not message content.

## Noise texture

If Magic UI `noise-texture` exists in the repo, use it. If not, emulate it with a scoped SVG turbulence data URI in CSS:

```css
.patty-web::before {
  content: "";
  pointer-events: none;
  position: absolute;
  inset: 0;
  opacity: 0.16;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 260 260' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseTextureFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseTextureFilter)' opacity='0.42'/%3E%3C/svg%3E");
  background-size: 180px 180px;
  mix-blend-mode: multiply;
}
```

Optionally add a second very-low-opacity green speckle layer, but keep it subtle. The page should read white/cream at a glance.

## Local verification

Pathway web local Patty work commonly uses `http://localhost:8081`, not necessarily `3000`. Before telling the user to open a URL:

1. Check the live process/port.
2. Verify the route with `curl -I`.
3. Avoid stale dev servers from another worktree.

## Pitfalls

- Do not symlink a prod-ish `.env.local` into a local worktree without checking URL vars. `NEXT_PUBLIC_SITE_URL=http://workwithpathway.com` will poison local auth expectations.
- Do not assume Supabase OAuth local redirects are allowed for arbitrary ports. If Google/Supabase auth falls back to workwithpathway, check the Supabase redirect allow-list for the exact `http://localhost:<port>/auth/callback`.
- Do not default local OAuth protocol to `https`; localhost should use `http` unless explicitly served over TLS.
- Do not over-green Patty. Mobile is paper with green noise/accent, not a green dashboard.
