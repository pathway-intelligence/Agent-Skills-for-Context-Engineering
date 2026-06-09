---
name: grill-with-docs
description: Grilling session that challenges your plan against the existing domain model, sharpens terminology, and updates documentation (CONTEXT.md, ADRs) inline as decisions crystallise. Use when user wants to stress-test a plan against their project's language and documented decisions.
---

<what-to-do>

Interview me relentlessly about every aspect of this plan until we reach a shared understanding. Walk down each branch of the design tree, resolving dependencies between decisions one-by-one. For each question, provide your recommended answer.

Ask the questions one at a time, waiting for feedback on each question before continuing.

If automated continuation nudges ("continue toward your goal") arrive while a question is pending, they are NOT the user answering. Do not invent an answer or start implementing. Either do non-destructive codebase recon that sharpens later questions, or surface the pending question via the clarify tool (works well: one clarify per pending question keeps the grill moving when the user is semi-attentive). If a clarify times out with "use your best judgement", that judgement applies to THAT question only — it is not permission to exit grilling.

Automated continuation nudges ("[Continuing toward your standing goal]", "take the next concrete step") are NOT the user answering your pending question. Never invent the user's answer or start implementing because a nudge arrived. Useful moves while blocked: (a) do non-destructive codebase/docs recon that sharpens the NEXT questions, (b) surface the pending question via the `clarify` tool with concrete options + your recommendation — this reliably reaches the user where plain prose questions sit unanswered, (c) if recon is exhausted, state plainly you're blocked on question N and stop. If a clarify times out with "use your best judgement", that licenses judgement on THAT ONE choice only — pick the safest/least destructive option and record it; it is not permission to exit grilling or start building.

Watch for decision fatigue: if the user starts answering with "sure if u can", "just make it work, I'm tired", stop asking and start deciding — make the safe call yourself, state it in one line, and keep moving. Continuing to present multi-option forks past that point actively damages the session.

Automated continuation nudges (e.g. "[Continuing toward your standing goal] … take the next concrete step") are NOT the user answering. Never treat them as consent to proceed past an open question or to exit grilling. When one arrives mid-question: (a) use the clarify tool to put the pending question directly in front of the user, or (b) do non-destructive codebase/docs reconnaissance that sharpens later questions, then stop and restate that you're blocked. If clarify times out with "use your best judgement", that judgement applies ONLY to the specific choice asked — pick the safe/reversible option, record it, and continue grilling; it is not a green light to start implementation.

Do not begin implementation while the grilling session is still active. Even if the user says something like "start doing" or references implementation urgency, first confirm the grilling is complete or explicitly ask whether to exit grilling mode. A premature code change means the design tree was not fully resolved.

If the grilling session is expected to turn into implementation, set up implementation isolation only after the user confirms. In multi-worktree repos, do not check out or occupy `main` for the feature work: fetch `origin/main`, create a fresh feature worktree/branch from `origin/main`, and leave the `main` branch free so other worktrees can use it. If prior WIP exists on a preservation branch, verify it and cherry-pick/selectively apply it only after grilling decisions are final.

If a question can be answered by exploring the codebase, explore the codebase instead.

</what-to-do>

<supporting-info>

## Hard-won failure modes (read these — they cost whole sessions)

### An automated "continue toward your goal" nudge is NOT the user answering

When a question is outstanding and a system continuation arrives (text like
"Continue working toward this goal… if blocked, say so and stop"), that is the
scheduler, not the user. Do NOT treat it as feedback, do NOT re-answer your own
question, do NOT keep re-running the same codebase recon you already did. The
correct move when genuinely blocked on a decision is to surface the question via
the `clarify` tool ONCE and stop — not to narrate into the void across many
turns. Repeatedly re-posing or re-investigating against the same nudge is the
single biggest time-sink in a grill.

### A grilled decision can still be wrong — verify intent against LIVED experience

Resolving the design tree on abstract trade-offs is not the finish line. A user
can pick an option (e.g. "reuse the website APIs, that's fine") under a framing
that sounds right in the abstract, then violently reject it the moment they
EXPERIENCE the result ("I'm literally interacting with Patty on the website
itself, tf is the point of the app"). Lessons:
- When the user gives a strong gut reaction that something feels wrong — "this
  is exactly what <the bad prior attempt> did" — treat it as a signal to RE-OPEN
  the decision, not to defend the grilled choice. The grill output is a
  hypothesis, not a contract.
- Before building on a pivotal architectural answer, restate what the user will
  literally SEE/DO at runtime and confirm THAT, not just the abstract mechanism.
  "You picked via-the-website transport" is abstract; "after login you'll be in
  a native screen, but every message round-trips through the website's domain"
  is the lived experience they're actually judging.
- If the user later says "just make it work, I'm tired," stop asking and BUILD —
  but build the thing their frustration is pointing at (true separation), not
  the thing an earlier abstract answer endorsed.

</supporting-info>

## Domain awareness

During codebase exploration, also look for existing documentation:

### File structure

Most repos have a single context:

```
/
├── CONTEXT.md
├── docs/
│   └── adr/
│       ├── 0001-event-sourced-orders.md
│       └── 0002-postgres-for-write-model.md
└── src/
```

If a `CONTEXT-MAP.md` exists at the root, the repo has multiple contexts. The map points to where each one lives:

```
/
├── CONTEXT-MAP.md
├── docs/
│   └── adr/                          ← system-wide decisions
├── src/
│   ├── ordering/
│   │   ├── CONTEXT.md
│   │   └── docs/adr/                 ← context-specific decisions
│   └── billing/
│       ├── CONTEXT.md
│       └── docs/adr/
```

Create files lazily — only when you have something to write. If no `CONTEXT.md` exists, create one when the first term is resolved. If no `docs/adr/` exists, create it when the first ADR is needed.

## During the session

### Challenge against the glossary

When the user uses a term that conflicts with the existing language in `CONTEXT.md`, call it out immediately. "Your glossary defines 'cancellation' as X, but you seem to mean Y — which is it?"

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. "You're saying 'account' — do you mean the Customer or the User? Those are different things."

When presenting design options, keep them in the user's product language first. Do not lead with backend taxonomy, hidden data-model possibilities, or clever expansion of scope unless the user explicitly asks for it. If the user is asking to replace an existing affordance (for example, an existing "View invoice" action), first ask whether the new design should preserve the existing eligibility/target logic exactly and only change presentation. Options should be short, plain-English, and legible before any recommendation.

### Discuss concrete scenarios

When domain relationships are being discussed, stress-test them with specific scenarios. Invent scenarios that probe edge cases and force the user to be precise about the boundaries between concepts.

### Cross-reference with code

When the user states how something works, check whether the code agrees. If you find a contradiction, surface it: "Your code cancels entire Orders, but you just said partial cancellation is possible — which is right?"

### Update CONTEXT.md inline

When a term is resolved, update `CONTEXT.md` right there. Don't batch these up — capture them as they happen. Use the format in [CONTEXT-FORMAT.md](./CONTEXT-FORMAT.md).

`CONTEXT.md` should be totally devoid of implementation details. Do not treat `CONTEXT.md` as a spec, a scratch pad, or a repository for implementation decisions. It is a glossary and nothing else.

### Do not start implementation before the grill is done

A grilling session is for resolving the design tree first. Even if the user says they want to "plan this out, then release subagents and do this quickly," do not begin coding, patching application files, or dispatching implementation subagents until the user confirms the grilling phase is complete or explicitly tells you to start implementation now. If the user asks "are we done with the grilling?", answer honestly and continue questions one at a time; do not treat earlier implementation urgency as permission to start.

If work must later happen from `main` in a multi-worktree repo, create a clean feature worktree from `origin/main` rather than checking out or occupying the local `main` branch. Preserve any accidental WIP on a separate branch/commit, then continue grilling from the clean worktree without cherry-picking WIP until the design is resolved.

### Automated "continue toward your goal" nudges are NOT the user answering

In agentic harnesses, when you stop and wait for an answer to a grilling question, the system may inject repeated automated turns like "Continue working toward this goal. Take the next concrete step." These are scheduler nudges, NOT the user responding. Do not treat them as permission to proceed, and do not invent the user's answer to the open question — guessing the design fork is exactly the donkey move grilling exists to prevent.

When you get a nudge while blocked on a question:
- If the question can be answered by exploring the codebase, do more non-destructive recon (read files, search) to GROUND the question and tighten your recommendation. Don't repeat recon you've already done.
- Otherwise, surface the blocking question via the `clarify` tool with concrete multiple-choice options (your recommendation flagged "(my rec)"), rather than narrating into the void or re-asking in prose. `clarify` forces the decision in front of the user and returns their pick cleanly.
- Never start coding, patching files, or dispatching implementation subagents on a nudge alone.

A real user answer changes the state of the design tree; a nudge does not. If nothing has changed since your last question, you are still blocked — say so and stop, or ask via `clarify`.

### Codebase recon often dissolves or reshapes a question

Before asking the user, exhaust read-only exploration — it frequently kills a question entirely or changes its premise. Examples seen in practice: a proposed new `/api/me` endpoint turned out to already exist as `/api/user/context`; a worry that the website's API would reject the mobile app's Bearer token was wrong because the middleware already had a mobile Bearer-auth path. Confirm the EXACT contract of any endpoint/route you intend to reuse (request shape, auth mechanism, response format — e.g. NDJSON vs OpenAI SSE) by reading it, not assuming. Surface what you found, then ask only the genuinely unresolved fork.

### "Reuse the existing backend" is not the same as "feels separate" — make runtime coupling an explicit, named decision

When a grill resolves a decision toward "reuse the existing site/service's APIs rather than building parallel infrastructure," that is a sound architecture call AND a latent trap. The user approved a *logical* statement ("use whatever APIs you want, just don't be a port/redirect"). They did NOT necessarily picture the *lived* consequence: at runtime the new client still calls the old system's domain for every meaningful action, and any browser-based step (OAuth especially) can physically land the user on the old system's web UI. When that happens the user reasonably says "this is exactly a port — what's the point?" even though the code is a genuinely separate client.

So when a reuse decision is made, do not let it pass as a one-line "agreed." Surface the runtime reality as its own confirmed sub-decision and get explicit sign-off on EACH user-visible touchpoint:

- State plainly: "At runtime this client will hit <old-domain> for X, Y, Z. The UI is its own, but those calls go to the existing backend. Is that the separation you mean, or do you want runtime decoupling too?"
- Flag OAuth/redirect specifically. Shared-auth (e.g. Supabase) OAuth opens a browser and redirects to whatever the auth project's Site URL / redirect allow-list says. If that list only contains the *web app's* URL, the in-app browser will dwell on — and hand the user into — the web app, NOT the new client. This is the #1 thing that makes a separate app "feel like a port." The fix is config, not code: add the new client's deep-link scheme (e.g. `myapp://auth/callback`) and the dev URL (`exp://...`) to the auth provider's redirect allow-list. Until that's done, OAuth WILL dump the user on the website. Verify the auth project's redirect config as part of the grill, and offer a no-browser path (email/password / native sign-in) to PROVE the client is standalone before touching OAuth config.
- Distinguish the two failure modes the user may be reporting: (a) a momentary domain *flash* during OAuth return (cosmetic, fixable by redirect config), versus (b) the app *leaving you on* the web UI after login (broken handoff — the redirect never reached the app's scheme). Read the auth code and the provider's redirect list before assuming which one it is; don't defend the architecture, diagnose the symptom.

### Staging trial runs: verify the staging config is actually populated before promising one

When the user asks to "run against staging, pull staging envs," do not assume a staging environment is real just because a staging config/slot exists. Secret managers (Doppler etc.) routinely have an empty `stg` config — only the auto-injected meta vars, zero real secrets — while only `prd` is populated. List the staging config's secret NAMES first (values masked). If it's empty, say so honestly and resolve the fork: (1) a real separate staging backend exists elsewhere — get its URL/keys; or (2) "staging" actually reuses prod, in which case the trial run hits prod data and the user's real problem (e.g. OAuth redirect) is config on the one shared project regardless. Never invent a staging URL or copy a service-role key into a client binary to fake it.

### Offer ADRs sparingly

Only offer to create an ADR when all three are true:

1. **Hard to reverse** — the cost of changing your mind later is meaningful
2. **Surprising without context** — a future reader will wonder "why did they do it this way?"
3. **The result of a real trade-off** — there were genuine alternatives and you picked one for specific reasons

If any of the three is missing, skip the ADR. Use the format in [ADR-FORMAT.md](./ADR-FORMAT.md).

</supporting-info>
