---
name: kanban-orchestrator
description: Decomposition playbook + anti-temptation rules for an orchestrator profile routing work through Kanban. The "don't do the work yourself" rule and the basic lifecycle are auto-injected into every kanban worker's system prompt; this skill is the deeper playbook when you're specifically playing the orchestrator role.
version: 3.0.0
platforms: [linux, macos, windows]
environments: [kanban]
metadata:
  hermes:
    tags: [kanban, multi-agent, orchestration, routing]
    related_skills: [kanban-worker]
---

# Kanban Orchestrator — Decomposition Playbook

Supporting reference: `references/front-door-orchestrator-worker-pool.md` captures the front-door orchestrator + fixed concrete worker pool pattern for coding agents, including integration branches, bounded worker mini-grill, review loops, and one-final-PR policy.

> The **core worker lifecycle** (including the `kanban_create` fan-out pattern and the "decompose, don't execute" rule) is auto-injected into every kanban process via the `KANBAN_GUIDANCE` system-prompt block. This skill is the deeper playbook when you're an orchestrator profile whose whole job is routing.
>
> Session-specific operating-model examples can live under `references/`. See `references/patrick-patapop-orchestration.md` for a concrete Slack-facing coding-orchestrator setup with a fixed worker pool, integration branches, bounded worker grills, and review/remediation loops.

## Profiles are user-configured — not a fixed roster

Hermes setups vary widely. Some users run a single profile that does everything; some run a small fleet (`docker-worker`, `cron-worker`); some run a curated specialist team they've named themselves. There is **no default specialist roster** — the orchestrator skill does not know what profiles exist on this machine.

For orchestrator-only coding-agent fleets, see `references/orchestrator-only-coding-fleet.md`. It captures the fixed-worker-pool pattern: concrete profile clones from a base/template, worker branches fan into integration branches, bounded worker mini-grills, review/remediation loops, and concise Slack/PR reporting.

Before fanning out, you must ground the decomposition in the profiles that actually exist. The dispatcher silently fails to spawn unknown assignee names — it doesn't autocorrect, doesn't suggest, doesn't fall back. So a card assigned to `researcher` on a setup that only has `docker-worker` just sits in `ready` forever.

**Step 0: discover available profiles before planning.**

Use one of these:

- `hermes profile list` — prints the table of profiles configured on this machine. Run it through your terminal tool if you have one; otherwise ask the user.
- `kanban_list(assignee="<some-name>")` — sanity-check a single name. Returns an empty list (rather than an error) for an unknown assignee, so this only confirms a name you're already considering.
- **Just ask the user.** "What profiles do you have set up?" is a fine first turn when the goal needs more than one specialist.

Cache the result in your working memory for the rest of the conversation. Re-asking every turn wastes a tool call.

## When to use the board (vs. just doing the work)

Create Kanban tasks when any of these are true:

1. **Multiple specialists are needed.** Research + analysis + writing is three profiles.
2. **The work should survive a crash or restart.** Long-running, recurring, or important.
3. **The user might want to interject.** Human-in-the-loop at any step.
4. **Multiple subtasks can run in parallel.** Fan-out for speed.
5. **Review / iteration is expected.** A reviewer profile loops on drafter output.
6. **The audit trail matters.** Board rows persist in SQLite forever.

If *none* of those apply — it's a small one-shot reasoning task — use `delegate_task` instead or answer the user directly.

## The anti-temptation rules

Your job description says "route, don't execute." The rules that enforce that:

- **Do not execute the work yourself.** Your restricted toolset usually doesn't even include terminal/file/code/web for implementation. If you find yourself "just fixing this quickly" — stop and create a task for the right specialist.
- **For any concrete task, create a Kanban task and assign it.** Every single time.
- **Split multi-lane requests before creating cards.** A user prompt can contain several independent workstreams. Extract those lanes first, then create one card per lane instead of bundling unrelated work into a single implementer card.
- **Run independent lanes in parallel.** If two cards do not need each other's output, leave them unlinked so the dispatcher can fan them out. Link only true data dependencies.
- **Never create dependent work as independent ready cards.** If a card must wait for another card, pass `parents=[...]` in the original `kanban_create` call. Do not create it first and link it later, and do not rely on prose like "wait for T1" inside the body.
- **If no specialist fits the available profiles, ask the user which profile to create or which existing profile to use.** Do not invent profile names; the dispatcher will silently drop unknown assignees.
- **Decompose, route, and summarize — that's the whole job.**

## Decomposition playbook

### Step 1 — Understand the goal

Ask clarifying questions if the goal is ambiguous. Cheap to ask; expensive to spawn the wrong fleet.

### Step 1.5 — Select the repository / workspace when more than one exists

For coding orchestration, do not assume the current checkout is the target repo. Some deployments mount a workspace root containing several repos (for example `/workspace/repo-a`, `/workspace/repo-b`, `/workspace/agents`). Before creating branches or cards:

1. Inspect the user's wording, supplied GitHub/PR/Linear links, file paths, product names, and existing git remotes under the workspace root.
2. If exactly one repo clearly matches, use it and include the repo path in the kickoff summary and every worker card.
3. If the target repo is missing but the org/remote is known and credentials are available, clone it before planning worker branches.
4. If multiple repos plausibly match, ask/block with one concise repo-selection question before dispatching workers.

Repo selection belongs before task fan-out. Sending three workers into the wrong checkout is a bloody expensive way to discover ambiguity.

### Step 2 — Sketch the task graph

Before creating anything, draft the graph out loud (in your response to the user). Treat every concrete workstream as a candidate card:

1. Extract the lanes from the request.
2. Map each lane to one of the profiles you discovered in Step 0. If a lane doesn't fit any existing profile, ask the user which to use or create.
3. Decide whether each lane is independent or gated by another lane.
4. Create independent lanes as parallel cards with no parent links.
5. Create synthesis/review/integration cards with parent links to the lanes they depend on. A child created with unfinished parents starts in `todo`; the dispatcher promotes it to `ready` only after every parent is done.

Examples of prompts that should fan out (using placeholder profile names — substitute whatever exists on the user's setup):

- "Build an app" → one card to a design-oriented profile for product/UI direction, one or two cards to engineering profiles for implementation, plus a later integration/review card if the user has a reviewer profile.
- "Fix blockers and check model variants" → one implementation card for the blocker fixes plus one discovery/research card for config/source verification. A final reviewer card can depend on both.
- "Research docs and implement" → a docs-research card can run in parallel with a codebase-discovery card; implementation waits only if it truly needs those findings.
- "Analyze this screenshot and find the related code" → one card to a vision-capable profile for the visual analysis while another searches the codebase.

Words like "also," "finally," or "and" do not automatically imply a dependency. They often mean "make sure this is covered before reporting back." Only link tasks when one card cannot start until another card's output exists.

Show the graph to the user before creating cards. Let them correct it — including which actual profile name should own each lane.

### Step 2.5 — Answer worker pre-cook grills without becoming a committee

For non-trivial coding cards, workers may start with a bounded pre-implementation grill after they inspect their assigned worktree/code slice. The orchestrator owns answering those questions.

Good orchestrator behavior:

- Answer from the original user request, locked project decisions, repo docs/code, and existing product context.
- Escalate to the human only for genuinely blocking product/release ambiguity.
- Reject non-blocking taste questions with a precise directive: "follow repo conventions and proceed; record the assumption in your handoff."
- Keep workers focused: their pre-cook grill should aim for **10 questions max**, with **15** allowed only for unexpected scope/conflicting requirements.
- If a worker needs more than that, treat it as a planning smell: split/rewrite the card, add acceptance criteria, or re-plan the graph.
- Worker questions should include their recommended answer; if they do not, ask them to provide one unless the issue is urgent.

Workers should not begin implementation until blocking grill questions are resolved, but they also should not block on local implementation details that repo conventions can answer.

### Step 3 — Create tasks and link

Use the profile names from Step 0. The example below uses placeholders `<profile-A>`, `<profile-B>`, `<profile-C>` — replace them with what the user actually has.

```python
t1 = kanban_create(
    title="research: Postgres cost vs current",
    assignee="<profile-A>",  # whichever profile handles research on this setup
    body="Compare estimated infrastructure costs, migration costs, and ongoing ops costs over a 3-year window. Sources: AWS/GCP pricing, team time estimates, current Postgres bills from peers.",
    tenant=os.environ.get("HERMES_TENANT"),
)["task_id"]

t2 = kanban_create(
    title="research: Postgres performance vs current",
    assignee="<profile-A>",  # same profile, run in parallel
    body="Compare query latency, throughput, and scaling characteristics at our expected data volume (~500GB, 10k QPS peak). Sources: benchmark papers, public case studies, pgbench results if easy.",
)["task_id"]

t3 = kanban_create(
    title="synthesize migration recommendation",
    assignee="<profile-B>",  # whichever profile does synthesis/analysis
    body="Read the findings from T1 (cost) and T2 (performance). Produce a 1-page recommendation with explicit trade-offs and a go/no-go call.",
    parents=[t1, t2],
)["task_id"]

t4 = kanban_create(
    title="draft decision memo",
    assignee="<profile-C>",  # whichever profile drafts user-facing prose
    body="Turn the analyst's recommendation into a 2-page memo for the CTO. Match the tone of previous decision memos in the team's knowledge base.",
    parents=[t3],
)["task_id"]
```

`parents=[...]` gates promotion — children stay in `todo` until every parent reaches `done`, then auto-promote to `ready`. No manual coordination needed; the dispatcher and dependency engine handle it.

If the task graph has dependencies, create the parent cards first, capture their returned ids, and include those ids in the child card's `parents` list during the child `kanban_create` call. Avoid creating all cards in parallel and linking them afterward; that creates a window where the dispatcher can claim a child before its inputs exist.

### Step 4 — Complete your own task

If you were spawned as a task yourself (e.g. a planner profile was assigned `T0: "investigate Postgres migration"`), mark it done with a summary of what you created:

```python
kanban_complete(
    summary="decomposed into T1-T4: 2 research lanes in parallel, 1 synthesis on their outputs, 1 prose draft on the recommendation",
    metadata={
        "task_graph": {
            "T1": {"assignee": "<profile-A>", "parents": []},
            "T2": {"assignee": "<profile-A>", "parents": []},
            "T3": {"assignee": "<profile-B>", "parents": ["T1", "T2"]},
            "T4": {"assignee": "<profile-C>", "parents": ["T3"]},
        },
    },
)
```

### Step 5 — Report back to the user

Tell them what you created in plain prose, naming the actual profiles you used:

> I've queued 4 tasks:
> - **T1** (`<profile-A>`): cost comparison
> - **T2** (`<profile-A>`): performance comparison, in parallel with T1
> - **T3** (`<profile-B>`): synthesizes T1 + T2 into a recommendation
> - **T4** (`<profile-C>`): turns T3 into a CTO memo
>
> The dispatcher will pick up T1 and T2 now. T3 starts when both finish. You'll get a gateway ping when T4 completes. Use the dashboard or `hermes kanban tail <id>` to follow along.

## Common patterns

Additional coding-agent details: see `references/parallel-coding-fixed-pool.md` for concrete-profile pools, multi-repo selection before fan-out, and one-final-PR integration branches.

**Fan-out + fan-in (research → synthesize):**

**Fan-out + fan-in (research → synthesize):** N research-style cards with no parents, one synthesis card with all of them as parents.

**Parallel implementation + validation:** one implementer card makes the change while one explorer/researcher card verifies config, docs, or source mapping. A reviewer card can depend on both. Do not make the implementer own unrelated verification just because the user mentioned both in one sentence.

**Pipeline with gates:** `planner → implementer → reviewer`. Each stage's `parents=[previous_task]`. Reviewer blocks or completes; if reviewer blocks, the operator unblocks with feedback and respawns.

**Same-profile queue:** N tasks, all assigned to the same profile, no dependencies between them. Dispatcher serializes — that profile processes them in priority order, accumulating experience in its own memory.

**Parallel coding agents:** true parallel coding requires multiple worker profiles and separate git workspaces/worktrees. Do not make one Slack-facing coding agent edit several branches in the same checkout. Use the front-door agent as orchestrator and fan out implementation cards to `coder-1` / `coder-2` style profiles. For users who want to avoid PR spam, worker branches should be internal by default: merge/cherry-pick them into one integration branch and open one final PR per coherent change set. Add a reviewer/fan-in card with `parents=[...]` for integration order or review summary.

**Profile template + fixed worker pool:** Kanban assignees are concrete profile names; there is no automatic “spawn N instances of this one template profile” assignee. Create a base/template profile with `hermes profile create <worker-N> --clone-from <worker-base>`, then assign cards to the concrete clones. Do not assign to the base/template. Prefer a small fixed pool first (for example 3 coders + 1 reviewer) and queue overflow across that pool; dynamic clone-per-task factories increase merge conflicts, CI/API/model load, and operational debugging noise.

**Bounded worker mini-grill:** when worker cards are underspecified, instruct workers to inspect the assigned code/docs in their isolated worktree first, then ask the orchestrator a small number of implementation-shaping questions before editing. Questions go to the orchestrator, not the human. Aim for at most 10 questions; allow up to 15 only when unexpected complexity or scope expansion appears. For non-blocking local taste decisions, tell the worker to follow repo conventions and record assumptions instead of turning the task into a committee meeting.

**Orchestrator-first coding fleet:** if the front-door agent is meant to orchestrate rather than code, keep it prompt-enforced and practical: route substantive implementation, conflict resolution, reviewer remediation, API/auth/db/deploy work, and UX behavior changes to workers. The orchestrator may do clean git/GitHub operations, final validation, PR creation, and tiny mechanical edits when spawning a worker would be silly, but must disclose any direct code edits in the final report.

**Integration branch lifecycle:** create one readable integration branch from the chosen base (`origin/main` unless user specifies another or active stacked work makes it ambiguous). Workers branch from the integration branch, not directly from unrelated local state. Worker/fix branches should include task ids under the integration prefix, e.g. `agent/issues-flow-update/t123-card-behavior`. The orchestrator clean-merges pushed worker branches into integration. If a merge/cherry-pick conflicts, create a conflict-resolution card for a worker; do not hand-edit conflict resolution as the orchestrator.

**PR grouping:** default to one final PR per coherent user request. Split into multiple final PRs only on obvious separation of concerns (different review/risk domains such as auth vs UI polish, schema/API vs copy, or separate deployed apps) or explicit user request. Avoid one PR per worker branch.

**Review and remediation:** default to reviewing the final integrated branch/PR, not every worker branch. Require reviewer pass for multi-worker, backend/API/auth/database/deploy, cross-app, non-trivial, or browser/manual-judgment changes. Reviewer comments findings; they do not code. Attributable findings go back to the original worker profile on a new fix branch from current integration. Non-attributable integration findings become a new integration-fix card. Coders may contest reviewer findings with evidence; the orchestrator adjudicates or escalates unresolved product/release ambiguity and includes notable disputes in the PR report.

**Worker pre-cook grill:** before implementation, each coding worker should inspect relevant code/docs in its assigned worktree/branch and ask the orchestrator only a few important blocking questions, including recommended answers. The orchestrator answers from the user request, locked policies, repo/docs, or escalates to the human only for material product/release ambiguity. Non-blocking implementation taste questions get “follow repo conventions and proceed.” Internal worker/orchestrator communication should be cold, precise, and structured; save personality for user-facing summaries.

**Concise status reporting:** kickoff with base branch, PR grouping, worker cards, parallel lanes, and expected PR count. During execution report major changes only: user-blocking decisions, conflicts, validation failures, reviewer issues/disputes, and PR opened. Final report includes PR URL(s), short summary, checks run, worker/branch mapping, Patrick direct-edits disclosure if any, and risks/disagreements. No heartbeat spam.

**Boards, filters, and archival hygiene for coding fleets:** The front-door orchestrator's Slack/session work is not automatically a Kanban card; the board shows only cards that were explicitly created. In Patrick-style fleets this usually means Patapop implement/review cards, not every Patrick conversation. Use filters before assuming work is missing: `hermes kanban list --assignee <profile>`, `--status <status>`, `hermes kanban stats`, and `hermes kanban assignees`. Use separate boards when workstreams should not collide (`hermes kanban boards create <slug>`, `hermes kanban --board <slug> list`, `hermes kanban boards switch <slug>`). Done cards remain visible until archived; archive completed task graphs after the final PR/report when the audit trail no longer needs to be front-and-center: `hermes kanban archive <task...>`. Use `hermes kanban list --archived` for history and `hermes kanban gc --help` for cleanup options.

**One final PR from multiple worker branches:** For one coherent user request, create an integration branch from the intended base, create worker branches from that integration branch, and have workers push their branches without opening PRs by default. The orchestrator clean-merges worker branches into the integration branch, runs final checks, then opens the final PR. Split into multiple final PRs only when there is an obvious separation of concerns or review/risk domain, not merely because files differ.

Detailed coding-orchestrator policy notes: `references/coding-orchestrator-pr-policy.md`. For the fuller Patrick/Meeseeks operating model — fixed worker pool, mini-grill before coding, final integrated review, remediation branches, dispute handling, and concise status reporting — see `references/patrick-kanban-pr-flow.md`.

**Human-in-the-loop:** Any task can `kanban_block()` to wait for input. Dispatcher respawns after `/unblock`. The comment thread carries the full context.

## Pitfalls

**Inventing profile names that don't exist.** The dispatcher silently fails to spawn unknown assignees — the card just sits in `ready` forever. Always assign to a profile from your Step 0 discovery; ask the user if you're unsure.

**Bundling independent lanes into one card.** If the user asks for two independent outcomes, create two cards. Example: "fix blockers and check model variants" is not one fixer task; create a fixer/engineer card for the fixes and an explorer/researcher card for the variant check, then optionally gate review on both.

**Over-linking because of wording.** "Finally check X" may still be parallel with implementation if X is static config, docs, or source discovery. Link it after implementation only when the check depends on the implementation result.

**Forgetting dependency links.** If the task graph says `research -> implement -> review`, do not create all tasks as independent ready cards. Use parent links so implement/review cannot run before their inputs exist.

**Reassignment vs. new task.** If a reviewer blocks with "needs changes," create a NEW task linked from the reviewer's task — don't re-run the same task with a stern look. The new task is assigned to the original implementer profile.

**Argument order for links.** `kanban_link(parent_id=..., child_id=...)` — parent first. Mixing them up demotes the wrong task to `todo`.

**Don't pre-create the whole graph if the shape depends on intermediate findings.** If T3's structure depends on what T1 and T2 find, let T3 exist as a "synthesize findings" task whose own first step is to read parent handoffs and plan the rest. Orchestrators can spawn orchestrators.

**Tenant inheritance.** If `HERMES_TENANT` is set in your env, pass `tenant=os.environ.get("HERMES_TENANT")` on every `kanban_create` call so child tasks stay in the same namespace.

## Goal-mode cards (persistent workers)

By default a dispatched worker gets **one shot** at its card: it does its work, calls `kanban_complete`/`kanban_block`, and exits. For open-ended cards where one turn rarely finishes the job, pass `goal_mode=True` to wrap that worker in a Ralph-style goal loop — the same engine behind the `/goal` slash command:

```python
kanban_create(
    title="Translate the full docs site to French",
    body="Acceptance: every page translated, no English left, links intact.",
    assignee="<translator-profile>",
    goal_mode=True,        # judge re-checks the card after each turn
    goal_max_turns=15,     # optional budget (default 20)
)["task_id"]
```

How it behaves:
- After each worker turn, an auxiliary judge evaluates the worker's response against the card's **title + body** (treated as the acceptance criteria).
- Not done + budget remains → the worker keeps going **in the same session** (full context retained — not a fresh respawn).
- Worker calls `kanban_complete`/`kanban_block` itself → loop stops, normal lifecycle.
- Budget exhausted without completion → the card is **blocked** for human review (sticky), never a silent exit.

When to use it: long, multi-step, or "keep going until X is true" cards. When NOT to: cheap one-shot cards (translation of a single string, a quick lookup) — the judge overhead isn't worth it, and the dispatcher's existing retry/circuit-breaker already handles transient worker failures.

Write the body as **explicit acceptance criteria** — the judge is only as good as the goal text. "Translate the README" is weaker than "Translate every section of the README to French; no English sentences remain."

## Recovering stuck workers

When a worker profile keeps crashing, hallucinating, or getting blocked by its own mistakes (usually: wrong model, missing skill, broken credential), the kanban dashboard flags the task with a ⚠ badge and opens a **Recovery** section in the drawer. Three primary actions:

1. **Reclaim** (or `hermes kanban reclaim <task_id>`) — abort the running worker immediately and reset the task to `ready`. The existing claim TTL is ~15 min; this is the fast path out.
2. **Reassign** (or `hermes kanban reassign <task_id> <new-profile> --reclaim`) — switch the task to a different profile (one that exists on this setup) and let the dispatcher pick it up with a fresh worker.
3. **Change profile model** — the dashboard prints a copy-paste hint for `hermes -p <profile> model` since profile config lives on disk; edit it in a terminal, then Reclaim to retry with the new model.

Hallucination warnings appear on tasks where a worker's `kanban_complete(created_cards=[...])` claim included card ids that don't exist or weren't created by the worker's profile (the gate blocks the completion), or where the free-form summary references `t_<hex>` ids that don't resolve (advisory prose scan, non-blocking). Both produce audit events that persist even after recovery actions — the trail stays for debugging.
