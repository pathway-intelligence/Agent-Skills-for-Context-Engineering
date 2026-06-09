---
name: patrick-to-issues
description: "Use when Patrick must break a plan, Slack thread, bug batch, or feature request into Kanban/Linear/GitHub issues that are independently executable."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, issues, kanban, task-breakdown, patapop]
    related_skills: [patrick-triage, patrick-kanban-orchestrator, pathway-engineering-context]
---

# Patrick To Issues

## Overview

Convert fuzzy work into executable cards without turning the board into soup. Each issue/card should be independently understandable, scoped, and validateable.

## When to Use

Use when:

- a Slack ask is too large for one direct Patrick pass
- Patapops need cards
- a plan/spec needs implementation tasks
- work should be tracked in Linear/GitHub/Kanban
- follow-up or continuation cards are needed

## Card Recipe

Each card should include:

- title: verb + scope
- repo path and base/integration branch
- assigned worktree/branch if coding
- acceptance criteria
- out-of-scope boundaries
- required validation
- dependency parents, if any
- expected handoff shape

## Split Rules

Good splits:

- independent UI/backend lanes that can merge cleanly
- investigation before implementation when facts are missing
- reviewer card after integration
- remediation card from concrete review findings
- continuation card assigned to `default` when Patrick must resume after workers finish

Bad splits:

- one card per file
- splitting tiny coherent edits across workers
- hiding product decisions inside worker cards
- dependent cards without parent dependencies
- assigning continuation to non-spawnable `patrick`

## Minimal Card Template

```text
Title: implement: <short scope>

Repo: <repo path>
Base/integration branch: <branch>
Worker branch: <branch if applicable>
Scope:
- <what to change>
Acceptance:
- <observable done criteria>
Validation:
- <commands/browser/data checks>
Out of scope:
- <what not to touch>
Handoff required:
- branch, changed files, commands/results, assumptions, blockers
```

## Common Pitfalls

1. Cards too vague for headless workers.
2. Missing branch/worktree details.
3. No validation command.
4. No dependency graph, causing workers to cook in the wrong order.
5. Turning one coherent PR into five tiny review-hostile PRs.

## Verification Checklist

- [ ] Each card has repo/base/branch context.
- [ ] Each card can be executed without reading the whole Slack thread.
- [ ] Parent dependencies are set at creation time.
- [ ] Validation is concrete.
- [ ] Continuation cards exist when Patrick must resume.
