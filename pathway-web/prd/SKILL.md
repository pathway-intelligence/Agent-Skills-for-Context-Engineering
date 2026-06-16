---
name: prd
description: |
  Use when Adarsh asks for a PRD, product requirements doc, or spec
  document for a feature/module — especially "create the PRD as an
  HTML", "write up the requirements", or after a prototype ships and
  needs its requirements documented. Produces a single self-contained
  HTML file he reads in the browser. Not for customer-facing reports
  (use pdf-report) or implementation plans.
---

# prd

Generate a single-file HTML PRD at `docs/<feature>-prd.html`, then `open` it.
Reference example: `docs/labor-scheduling-prd.html`. Scaffold with all CSS and
section stubs: `template.html` in this skill directory.

## Ground rules

- **One self-contained file.** Inline CSS, no external assets, no JS. The
  template's CSS gives you: `.pill` (p0/p1/shipped/future), `.ac` (acceptance
  criteria box), `.flow` (user flow card), `.toc`, tables.
- **Product before features.** Problem and personas come first; a reader who
  stops after section 3 should still know why this exists.
- **Every workflow participant is a persona.** Walk the workflow end to end
  and ask who touches it at each step — staff/end-employees, not just the
  owner/GM buyer personas. Each toucher gets at least a read view and a
  feedback channel. (This was the corrected miss on the labor-scheduling PRD.)
- **Plain language.** No academic phrasing, no dressed-up titles, no
  meta-narration about prior drafts. Hypotheses framed as questions, not fact.
- **If the thing is built, the PRD must match the build.** Acceptance criteria
  are written against actual behavior so the doc doubles as a QA checklist.
  Read the implementation before writing them; don't spec from memory.

## Required sections, in order

| # | Section | What goes in it |
|---|---------|-----------------|
| — | Title + subtitle | Neutral title; subtitle = product area · date · where it ships (route) |
| — | Contents | Anchor links to all numbered sections |
| 1 | Problem | The pain in the user's world, why it's expensive, why this product layer |
| 2 | Who it's for | Table: persona → job to be done. Mark primary personas. All sides of the workflow |
| 3 | Goals and non-goals | Non-goals are deliberate exclusions with a word on why ("yet", "flows through X instead") |
| 4 | User flows | One `.flow` card per persona-job: heading, persona + frequency (+ time target if relevant), numbered steps incl. decision points and dead-ends |
| 5 | Functional requirements | Numbered 5.x, each with priority pill (P0/P1) + status pill (Shipped), behavior bullets, then an `.ac` acceptance-criteria box |
| 6 | Business rules | Cross-cutting math and state rules (formulas, lifecycle invariants, edge-case handling) |
| 7 | Data model | Table: entity → fields, with `<code>` field names and enum values |
| 8 | Scope and constraints | What's prototype-only: storage, auth, sample data, simulated pieces |
| 9 | Out of scope (future) | `.pill future` items, consciously deferred, with the highest-leverage next step called out |
| 10 | What success looks like | 3–5 observable outcomes in the user's world, not feature checklists |

## Acceptance criteria style

- Testable assertions, not restated features: "clearing a day's projected
  sales removes its labor % chip rather than showing 0%".
- At least one concrete numeric example per math-heavy requirement:
  "45h at $20/hr → $900 base + $50 OT premium".
- Cover the negative paths: invalid input rejected with specific message,
  state that must NOT change, things that must never block.
- 4–6 bullets per requirement. More means the requirement should split.

## Finish

1. `wc` sanity: every 5.x requirement has an `.ac` box; TOC anchors resolve.
2. `open docs/<feature>-prd.html` so it's on screen without being asked.
