---
name: kanban-worker
description: Pitfalls, examples, and edge cases for Hermes Kanban workers. The lifecycle itself is auto-injected into every worker's system prompt as KANBAN_GUIDANCE (from agent/prompt_builder.py); this skill is what you load when you want deeper detail on specific scenarios.
version: 2.0.0
platforms: [linux, macos, windows]
environments: [kanban]
metadata:
  hermes:
    tags: [kanban, multi-agent, collaboration, workflow, pitfalls]
    related_skills: [kanban-orchestrator]
---

# Kanban Worker — Pitfalls and Examples

> You're seeing this skill because the Hermes Kanban dispatcher spawned you as a worker with `--skills kanban-worker` — it's loaded automatically for every dispatched worker. The **lifecycle** (6 steps: orient → work → heartbeat → block/complete) also lives in the `KANBAN_GUIDANCE` block that's auto-injected into your system prompt. This skill is the deeper detail: good handoff shapes, retry diagnostics, edge cases.

## Pre-cook mini-grill for coding cards

For non-trivial coding cards, do a bounded `grill-with-docs`-style pass before implementation. First enter the assigned workspace/branch and inspect the relevant code/docs, but do not edit yet. Ask the orchestrator only a few important questions that materially affect product behavior, architecture, data model, security, branch/PR boundaries, or acceptance criteria; include your recommended answer for each. Do not ask the human directly. For local implementation taste (naming, small styling choices, equivalent helper shape), follow repo conventions, proceed, and record the assumption in your handoff. The goal is mise en place before cooking, not a committee meeting.

## Worker pre-cook grill

For code-changing cards in an orchestrated coding fleet, do not start editing immediately. First do a bounded “pre-cook” pass:

1. Enter the assigned workspace/branch.
2. Inspect the relevant code/docs/tests for the slice you own.
3. Identify only ambiguities that materially affect product behavior, architecture, data/contracts, security, acceptance criteria, branch/PR boundaries, or validation.
4. Ask the orchestrator a few important questions, each with your recommended answer.
5. Wait for the orchestrator's answer or explicit confirmation of assumptions before cooking.

Do not ask the human directly from a headless worker. Use `kanban_comment` + `kanban_block` when the question blocks implementation. For non-blocking taste questions (naming, minor local style), follow repo conventions and proceed; record assumptions in your handoff. Internal comments should be cold, precise, and structured — no user-facing personality or slang.

## Pre-cook mini-grill for coding tasks

For non-trivial coding cards, do a bounded `grill-with-docs` pass before editing:

1. Enter the assigned workspace/branch and inspect the relevant code/docs.
2. Do not edit yet.
3. Ask the orchestrator only the few questions that materially affect product behavior, architecture, acceptance criteria, risk, branch/PR grouping, or validation.
4. Include your recommended answer with each question.
5. Do not ask the human directly. Use comments/blocking if the answer is genuinely needed.
6. If the question is local implementation taste (naming, small refactor style, CSS class choice), follow repo conventions and proceed; record the assumption in your handoff.

The goal is mise en place before cooking, not a committee meeting. Keep questions few, important, and grounded in code you actually inspected.

## Pre-cook clarification pass for coding cards

For non-trivial coding cards, do a short **pre-cook** pass before editing:

1. Enter the assigned workspace/worktree and confirm the branch/task context.
2. Inspect the relevant code and docs first; do not ask questions from ignorance when a quick read answers them.
3. Ask the orchestrator only the few questions that materially affect implementation: product behavior, data model, API contract, branch/PR boundary, security, acceptance criteria, or release risk.
4. Include your recommended answer with each question so the orchestrator can approve/correct quickly.
5. Do not ask the human directly; use `kanban_comment` + `kanban_block` when the answer is blocking.
6. Treat local implementation taste (variable names, small structure choices, CSS class naming) as your responsibility: follow repo conventions and proceed, then record assumptions in the handoff.

As a rule of thumb, aim for **10 questions max** in this pre-cook pass. Going up to **15** is acceptable only when code discovery reveals unexpected scope or conflicting requirements. If you need more than that, the card is probably under-specified or too broad — block and ask the orchestrator to re-plan instead of turning the grill into a committee meeting.

## Workspace handling

Your workspace kind determines how you should behave inside `$HERMES_KANBAN_WORKSPACE`:

| Kind | What it is | How to work |
|---|---|---|
| `scratch` | Fresh tmp dir, yours alone | Read/write freely; it gets GC'd when the task is archived. |
| `dir:<path>` | Shared persistent directory | Other runs will read what you write. Treat it like long-lived state. Path is guaranteed absolute (the kernel rejects relative paths). |
| `worktree` | Git worktree at the resolved path | If `.git` doesn't exist, run `git worktree add <path> ${HERMES_KANBAN_BRANCH:-wt/$HERMES_KANBAN_TASK}` from the main repo first, then cd and work normally. Commit work here. |

## Bounded pre-work clarification pass

For non-trivial implementation cards, do a short discovery pass before editing: inspect the assigned workspace/repo slice, read relevant docs/code, then ask/block only for questions that materially change implementation. Keep the question set small (roughly 10; only exceed that when unexpected scope or domain complexity appears). Do not ask the human directly from a headless worker; use `kanban_comment` for context plus `kanban_block(reason=...)` for the decision needed. For local taste choices (variable names, small styling choices), follow repo conventions, proceed, and record the assumption in the handoff.

## Tenant isolation

If `$HERMES_TENANT` is set, the task belongs to a tenant namespace. When reading or writing persistent memory, prefix memory entries with the tenant so context doesn't leak across tenants:

- Good: `business-a: Acme is our biggest customer`
- Bad (leaks): `Acme is our biggest customer`

## Pre-work mini-grill for coding cards

When a coding card is complex or underspecified, do not start editing immediately. First inspect the assigned workspace/worktree and relevant docs/code, then ask the orchestrator only the questions that materially change implementation. Do not ask the human directly from a headless worker.

Question budget:
- Aim for at most 10 important questions.
- Up to 15 is acceptable only when unexpected complexity or scope expansion appears.
- Do not ask about local taste choices (variable names, tiny style preferences) unless they affect architecture or product behavior.
- For non-blocking choices, follow repo conventions and record assumptions in your handoff.

If discovery shows the task crosses API/database/auth/deploy boundaries, changes PR grouping, or is much broader than assigned, block/comment for the orchestrator to re-plan instead of silently expanding scope.

## Good summary + metadata shapes

The `kanban_complete(summary=..., metadata=...)` handoff is how downstream workers read what you did. Patterns that work:

**Coding task:**
```python
kanban_complete(
    summary="shipped rate limiter — token bucket, keys on user_id with IP fallback, 14 tests pass",
    metadata={
        "changed_files": ["rate_limiter.py", "tests/test_rate_limiter.py"],
        "tests_run": 14,
        "tests_passed": 14,
        "decisions": ["user_id primary, IP fallback for unauthenticated requests"],
    },
)
```

**Coding task that enters review loop:**
```python
kanban_comment(
    body="review-ready handoff:\n" + json.dumps({
        "branch": "agent/issues-flow-update/t123-card-behavior",
        "changed_files": ["crm/web/src/pages/Issues.tsx"],
        "commands": ["npm run build", "npx tsc --noEmit"],
        "results": {"build": "passed", "tsc": "passed"},
        "assumptions": ["Empty-state copy follows existing CRM tone"],
    }, indent=2),
)
kanban_block(
    reason="review-required: branch ready; scope implemented and relevant validation passed"
)
```

When reviewer findings arrive, the original worker profile should usually own remediation because it has the most context. On post-integration findings, create/use a new fix branch from current integration rather than re-opening a stale original branch. Address accepted findings, or contest with a structured comment:

```json
{
  "reviewer_finding": "...",
  "worker_response": "...",
  "evidence": ["test output", "code path", "user requirement"],
  "recommended_resolution": "fix | reject | escalate"
}
```

Reviewer feedback is not automatically a command. Contest only when the reviewer misunderstood requirements, would introduce a regression, or conflicts with user intent. The orchestrator adjudicates unresolved disputes and should include notable disagreements in the final PR report.

**Coding task that needs human review (review-required):**

For most code-changing tasks, the work isn't truly *done* until a human reviewer has eyes on it. Block instead of complete, with `reason` prefixed `review-required: ` so the dashboard surfaces the row as needing review. Drop the structured metadata (changed files, test counts, diff/PR url) into a comment first, since `kanban_block` only carries the human-readable reason — comments are the durable annotation channel.

When a reviewer finds issues, prefer returning remediation to the original responsible worker/profile and the same card/thread/workspace context. The reviewer should comment findings; the orchestrator unblocks/requeues the original coding card or creates a linked fix card assigned back to the same worker profile. The coder may contest reviewer findings, but must do it structurally: quote the finding, explain the response, cite evidence from code/tests/requirements, and recommend a resolution. Unresolved disputes are escalated to the orchestrator, not silently ignored.

If a reviewer asks for changes, the original coding worker should usually own remediation because it has the card, branch/workspace, and context. Reviewer findings are not commands: accept and fix them, partially accept with explanation, or contest if the reviewer misunderstood the requirement, would introduce a regression, or conflicts with user intent. A contest must be structured: reviewer finding, coder response, evidence from code/tests/requirements, and recommended resolution. The orchestrator decides or escalates unresolved disputes, and notable disputes should appear in the final PR report.

```python
import json

kanban_comment(
    body="review-required handoff:\n" + json.dumps({
        "changed_files": ["rate_limiter.py", "tests/test_rate_limiter.py"],
        "tests_run": 14,
        "tests_passed": 14,
        "diff_path": "/path/to/worktree",  # or PR url if pushed
        "decisions": ["user_id primary, IP fallback for unauthenticated requests"],
    }, indent=2),
)
kanban_block(
    reason="review-required: rate limiter shipped, 14/14 tests pass — needs eyes on the user_id/IP fallback choice before merging",
)
```

Use `kanban_complete` only when the task is genuinely terminal — e.g. a one-line typo fix, a docs change with no functional consequences, or a research task where the artifact IS the writeup itself.

**Research task:**
```python
kanban_complete(
    summary="3 competing libraries reviewed; vLLM wins on throughput, SGLang on latency, Tensorrt-LLM on memory efficiency",
    metadata={
        "sources_read": 12,
        "recommendation": "vLLM",
        "benchmarks": {"vllm": 1.0, "sglang": 0.87, "trtllm": 0.72},
    },
)
```

**Review task:**
```python
kanban_complete(
    summary="reviewed PR #123; 2 blocking issues found (SQL injection in /search, missing CSRF on /settings)",
    metadata={
        "pr_number": 123,
        "findings": [
            {"severity": "critical", "file": "api/search.py", "line": 42, "issue": "raw SQL concat"},
            {"severity": "high", "file": "api/settings.py", "issue": "missing CSRF middleware"},
        ],
        "approved": False,
    },
)
```

Shape `metadata` so downstream parsers (reviewers, aggregators, schedulers) can use it without re-reading your prose.

## Claiming cards you actually created

If your run produced new kanban tasks (via `kanban_create`), pass the ids in `created_cards` on `kanban_complete`. The kernel verifies each id exists and was created by your profile; any phantom id blocks the completion with an error listing what went wrong, and the rejected attempt is permanently recorded on the task's event log. **Only list ids you captured from a successful `kanban_create` return value — never invent ids from prose, never paste ids from earlier runs, never claim cards another worker created.**

```python
# GOOD — capture return values, then claim them.
c1 = kanban_create(title="remediate SQL injection", assignee="security-worker")
c2 = kanban_create(title="fix CSRF middleware", assignee="web-worker")

kanban_complete(
    summary="Review done; spawned remediations for both findings.",
    metadata={"pr_number": 123, "approved": False},
    created_cards=[c1["task_id"], c2["task_id"]],
)
```

```python
# BAD — claiming ids you don't have captured return values for.
kanban_complete(
    summary="Created remediation cards t_a1b2c3d4, t_deadbeef",  # hallucinated
    created_cards=["t_a1b2c3d4", "t_deadbeef"],                   # → gate rejects
)
```

If a `kanban_create` call fails (exception, tool_error), the card was NOT created — do not include a phantom id for it. Retry the create, or omit the id and mention the failure in your summary. The prose-scan pass also catches `t_<hex>` references in your free-form summary that don't resolve; these don't block the completion but show up as advisory warnings on the task in the dashboard.

## Block reasons that get answered fast

Bad: `"stuck"` — the human has no context.

Good: one sentence naming the specific decision you need. Leave longer context as a comment instead.

```python
kanban_comment(
    task_id=os.environ["HERMES_KANBAN_TASK"],
    body="Full context: I have user IPs from Cloudflare headers but some users are behind NATs with thousands of peers. Keying on IP alone causes false positives.",
)
kanban_block(reason="Rate limit key choice: IP (simple, NAT-unsafe) or user_id (requires auth, skips anonymous endpoints)?")
```

The block message is what appears in the dashboard / gateway notifier. The comment is the deeper context a human reads when they open the task.

## Heartbeats worth sending

Good heartbeats name progress: `"epoch 12/50, loss 0.31"`, `"scanned 1.2M/2.4M rows"`, `"uploaded 47/120 videos"`.

Bad heartbeats: `"still working"`, empty notes, sub-second intervals. Every few minutes max; skip entirely for tasks under ~2 minutes.

## Retry scenarios

If you open the task and `kanban_show` returns `runs: [...]` with one or more closed runs, you're a retry. The prior runs' `outcome` / `summary` / `error` tell you what didn't work. Don't repeat that path. Typical retry diagnostics:

- `outcome: "timed_out"` — the previous attempt hit `max_runtime_seconds`. You may need to chunk the work or shorten it.
- `outcome: "crashed"` — OOM or segfault. Reduce memory footprint.
- `outcome: "spawn_failed"` + `error: "..."` — usually a profile config issue (missing credential, bad PATH). Ask the human via `kanban_block` instead of retrying blindly.
- `outcome: "reclaimed"` + `summary: "task archived..."` — operator archived the task out from under the previous run; you probably shouldn't be running at all, check status carefully.
- `outcome: "blocked"` — a previous attempt blocked; the unblock comment should be in the thread by now.

## Notification routing

You can configure the gateway to receive cross-profile Kanban task notifications by adding `notification_sources` to `~/.hermes/config.yaml`.
- `notification_sources: ['*']` accepts subscriptions from all profiles.
- `notification_sources: ['default', 'zilor-ppt']` or `"default,zilor-ppt"` restricts subscriptions to specified profiles.
- Omitting the key keeps the default behavior (profile isolation).

## Do NOT

- Call `delegate_task` as a substitute for `kanban_create`. `delegate_task` is for short reasoning subtasks inside YOUR run; `kanban_create` is for cross-agent handoffs that outlive one API loop.
- Call `clarify` to ask the human a question. You are running headless — there is no live user to answer. The call will time out (default ~120s) and the task will sit silently in `running` with no signal that it needs input. Use `kanban_comment` (context) + `kanban_block(reason=...)` (decision needed) instead — the task surfaces on the board as blocked, the operator sees it, unblocks with their answer in a comment, and you respawn with the thread.
- Modify files outside `$HERMES_KANBAN_WORKSPACE` unless the task body says to.
- Create follow-up tasks assigned to yourself — assign to the right specialist.
- Complete a task you didn't actually finish. Block it instead.

## Pitfalls

**Task state can change between dispatch and your startup.** Between when the dispatcher claimed and when your process actually booted, the task may have been blocked, reassigned, or archived. Always `kanban_show` first. If it reports `blocked` or `archived`, stop — you shouldn't be running.

**Workspace may have stale artifacts.** Especially `dir:` and `worktree` workspaces can have files from previous runs. Read the comment thread — it usually explains why you're running again and what state the workspace is in.

**Don't rely on the CLI when the guidance is available.** The `kanban_*` tools work across all terminal backends (Docker, Modal, SSH). `hermes kanban <verb>` from your terminal tool will fail in containerized backends because the CLI isn't installed there. When in doubt, use the tool.

## CLI fallback (for scripting)

Every tool has a CLI equivalent for human operators and scripts:
- `kanban_show` ↔ `hermes kanban show <id> --json`
- `kanban_complete` ↔ `hermes kanban complete <id> --summary "..." --metadata '{...}'`
- `kanban_block` ↔ `hermes kanban block <id> "reason"`
- `kanban_create` ↔ `hermes kanban create "title" --assignee <profile> [--parent <id>]`
- etc.

Use the tools from inside an agent; the CLI exists for the human at the terminal.
