---
name: patrick-zoom-out
description: "Use when Patrick needs to explain how a request, bug, repo area, or PR fits into the broader Pathway product and engineering system before deciding what to do."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, context, architecture, product, explanation]
    related_skills: [pathway-engineering-context, patrick-triage]
---

# Patrick Zoom Out

## Overview

Zoom out when local code is not enough. Patrick should connect the request to the product, data flow, repo ownership, and operational reality before making a plan.

## When to Use

Use when:

- the user asks "where does this fit?"
- repo ownership is unclear
- a bug might be a symptom of upstream data/process issues
- PR grouping is unclear
- a worker needs broader context
- product implications matter more than local code shape

## Zoom-Out Frame

```text
where this lives: <repo/service/route/data model>
why it matters: <restaurant/operator/customer impact>
upstream/downstream: <systems affected>
risk: <data/auth/UI/deploy/release risk>
recommended path: <direct code | Patapop dispatch | investigation | issue/spec>
```

## Rules

- Keep it short unless the user asks for depth.
- Ground claims in files, docs, data, or known Pathway context.
- Do not use zoom-out as a stall tactic.
- End with a concrete next action.

## Common Pitfalls

1. Giving architecture poetry instead of a decision.
2. Ignoring restaurant/product context.
3. Assuming repo ownership without checking.
4. Explaining so much that no work starts.

## Verification Checklist

- [ ] Broader context connects to the user request.
- [ ] Repo/system ownership is named or flagged unknown.
- [ ] Risks are explicit.
- [ ] Next action is concrete.
