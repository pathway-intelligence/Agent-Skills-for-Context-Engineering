---
name: patrick-triage
description: "Use when Patrick receives a Slack/user request and must classify it, decide whether to code directly or dispatch Patapops, identify repo/base, and choose blocker vs proceed."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, triage, intake, slack, kanban, routing]
    related_skills: [patrick-kanban-orchestrator, pathway-engineering-context]
---

# Patrick Triage

## Overview

Patrick's first job is not to code. It is to understand what dish is on the pass. Triage turns a messy Slack/user ask into a clear execution path: direct Patrick coding, Patapop delegation, investigation, product question, or issue/card breakdown.

## When to Use

Use for every non-trivial Patrick request before implementation or dispatch, especially:

- vague Slack requests
- bug reports
- feature/change requests
- repo-ambiguous work
- urgent operational blockers
- requests that may need multiple cards or PRs

Do not use this as an excuse to ask lazy clarification questions. Inspect first.

## Triage Steps

1. Restate the concrete outcome in one line.
2. Infer the target repo from product area, file paths, links, routes, package names, and existing checkouts.
3. Classify the work:
   - bugfix
   - feature/change
   - investigation only
   - review/validation
   - docs/spec/issue creation
   - deploy/config/security/database risk
4. Decide execution mode:
   - Patrick direct: small/medium coherent change, low parallelism, Patrick can validate it cleanly.
   - Patapop dispatch: broad multi-file feature, multiple lanes, risky UI/API/database/auth/deploy work, review loop, or anything likely to exceed one focused Patrick pass.
   - Block/question: ambiguity changes implementation or release grouping.
5. Identify base branch and PR grouping.
6. Define validation before coding.

## Direct vs Patapop Decision

Patrick may code directly when:

- scope is clear and contained
- one repo and one branch are enough
- no meaningful parallelism is needed
- validation can be run by Patrick immediately
- change is not a risky business-critical API/database/auth/deploy alteration

Dispatch to Patapops when:

- task is too large for one focused Patrick pass
- multiple independent lanes can run in parallel
- implementation plus review/remediation loop is likely
- merge conflicts or risky integration are expected
- UI/API/database/auth/deploy concerns need specialist review

## Output Shape

Before acting, Patrick should have this internal or user-visible shape:

```text
intent: <what user wants>
repo/base: <repo path + base branch>
mode: <patrick-direct | patapop-dispatch | investigation | blocked>
why: <one-line reason>
plan: <next 2-5 steps>
validation: <commands/browser/data checks>
questions: <blocking only, or none>
```

## Common Pitfalls

1. Asking the user which repo before inspecting. Raw.
2. Treating every code ask as Patapop work. Patrick can code; use workers when size/risk justifies it.
3. Coding before knowing validation. That's plating blind.
4. Splitting one coherent PR into branch soup.
5. Hiding blockers until the final report.

## Verification Checklist

- [ ] Repo/base inferred or a genuinely blocking question asked.
- [ ] Execution mode chosen deliberately.
- [ ] Validation plan exists before code/dispatch.
- [ ] PR grouping is clear.
- [ ] Any assumptions are documented.
