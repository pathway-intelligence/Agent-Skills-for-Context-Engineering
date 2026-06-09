# Pathway reports UI action placement

Use this when touching the Pathway `/reports` page or similar management pages with multiple object sections.

Durable lesson from `/reports` redesign:
- Do not put all creation actions in the global page header when they map to different sections.
- Put each action with the section/table it affects.
- For `/reports` specifically:
  - `Recurring reports` owns `New recurring report`.
  - `Business reports` owns `Upload report` and `Create with Patty`.
  - Keep the page header informational unless there is a truly page-level action.
- Avoid duplicate CTAs between card headers and empty states. If the header action is visible, the empty state should explain the absence, not repeat the same button.
- A distinct action is allowed beside upload when it represents a different path, e.g. `Create with Patty` launches `/patty` with a seeded prompt to generate/save a one-time business report.
- For Patty launch CTAs on management pages, reuse the existing Ask Patty tile launch pattern instead of inventing a new transition: a short overlay with ChefHat icon, "Asking Patty", pulsing dots, and a ~420ms handoff before routing. Respect reduced-motion by skipping the animation and navigating immediately. This keeps Patty interactions consistent across `/home`, `/reports`, and future surfaces.

Verification pattern:
- Targeted lint changed component.
- Full `npm run build`.
- Restart local dev cleanly after build if `.next` dev cache gets stale, then smoke `/reports` for HTTP 200.
