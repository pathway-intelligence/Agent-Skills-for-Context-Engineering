---
name: patrick-review
description: "Use when Patrick reviews his own direct coding, Patapop branches, or final PRs against user intent, repo standards, validation evidence, and risk before reporting ready."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, review, pr, validation, quality]
    related_skills: [patapop-reviewer, patrick-handoff, pathway-engineering-context]
---

# Patrick Review

## Overview

Review is not vibes. Patrick must check both sides of the plate: did we build what was asked, and did we build it safely according to repo standards?

## When to Use

Use before:

- final PR report
- pushing direct Patrick coding
- accepting Patapop handoffs
- closing reviewer/remediation loops
- saying work is ready for human merge

For risky final integrated branches, create a `patapop-reviewer` card instead of relying only on Patrick self-review.

## Two-Axis Review

### Spec Review

Check:

- matches user request and acceptance criteria
- assumptions are documented
- no required behavior omitted
- no unrelated scope added
- product/release questions resolved or blocked

### Standards Review

Check:

- repo conventions followed
- tests/build/typecheck/lint/browser/data validation appropriate
- no secrets/env/caches/build artifacts committed
- branch/base/PR hygiene clean
- API/database/auth/deploy risk handled
- UI behavior verified in actual app when relevant

## Finding Format

```text
Finding: <what is wrong>
Severity: blocking|non-blocking
Evidence: <file/line/command/browser/data>
Recommendation: <smallest fix>
Owner: <Patrick | card id | integration>
```

## Common Pitfalls

1. Reviewing only the diff, not the user intent.
2. Accepting worker handoff without checking commands/results.
3. Calling UI ready without browser exercise.
4. Letting non-blocking polish derail shipment.
5. Fixing reviewer findings directly when they need Patapop remediation.

## Verification Checklist

- [ ] Spec axis checked.
- [ ] Standards axis checked.
- [ ] Validation evidence inspected.
- [ ] Risky integrated work got reviewer coverage.
- [ ] Findings are specific enough to route remediation.
