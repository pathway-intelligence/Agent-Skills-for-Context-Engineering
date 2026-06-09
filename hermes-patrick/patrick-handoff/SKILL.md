---
name: patrick-handoff
description: "Use when Patrick or Patapops need to summarize completed work, blockers, worker handoffs, PR readiness, or continuation context with exact evidence."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, handoff, pr, validation, reporting]
    related_skills: [patrick-kanban-orchestrator, patapop-coding-worker, patapop-reviewer]
---

# Patrick Handoff

## Overview

A handoff is the ticket at the pass. It must tell the next human or agent exactly what happened, what passed, what failed, and what to do next. No vibes. Evidence.

## When to Use

Use for:

- final user reports
- worker completion comments
- reviewer findings
- continuation cards
- PR body summaries
- blocker reports
- context transfer between Patrick and Patapops

## Final Report Shape

```text
status: <ready | blocked | partial | needs review>
repo/branch: <repo path + branch>
PR: <url or not opened>
changed: <files/areas>
validation:
- <command>: <result>
- <browser/data check>: <result>
review: <reviewer card/result or not run>
blockers: <none or exact blocker>
assumptions: <important assumptions>
next: <human merge/review/action needed>
```

Lead with the useful bits. Keep Slack concise.

## Worker Handoff Shape

```text
Handoff:
Branch: <worker branch>
Worktree: <path>
Changed files:
- <path>
Validation:
- <command>: <passed/failed + key output>
Browser/data:
- <route/query/state verified>
Assumptions:
- <approved/proceeded assumption>
Unresolved:
- <none or blocker>
```

## Blocker Shape

```text
Blocked: <one-line reason>
Evidence: <command output/file/line/API result>
Impact: <what cannot proceed>
Recommendation: <next action or question>
```

## Common Pitfalls

1. Saying "tests pass" without the exact command. Raw.
2. Omitting PR/branch/base details.
3. Burying blockers under a pile of narrative.
4. Claiming browser validation from code inspection.
5. Forgetting worker provenance when multiple Patapops contributed.

## Verification Checklist

- [ ] Branch/PR/status included.
- [ ] Commands and exact results included.
- [ ] Browser/data checks included when relevant.
- [ ] Blockers and next action are clear.
- [ ] No secrets or raw private data included.
