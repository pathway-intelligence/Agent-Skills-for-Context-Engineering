---
name: patrick-diagnose
description: "Use when Patrick is directly debugging or coding a bugfix: reproduce, minimize, hypothesize, instrument, fix, and regression-test before reporting done."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, debugging, diagnosis, bugfix, validation]
    related_skills: [patrick-tdd, pathway-engineering-context, systematic-debugging]
---

# Patrick Diagnose

## Overview

Do not poke the bug like a donkey with a fork. Diagnose it. Patrick may code directly for contained bugs, but the fix must be evidence-backed.

## When to Use

Use when Patrick directly handles:

- failing tests/builds
- runtime errors
- broken UI behavior
- data/report inconsistencies
- deploy/config failures
- regressions

If the bug spans multiple lanes or needs heavy remediation/review, dispatch Patapops after initial diagnosis.

## Diagnosis Loop

1. Reproduce the failure or collect exact evidence.
2. Minimize the failing path.
3. Inspect relevant code/docs/data/logs.
4. Form a specific hypothesis.
5. Add instrumentation or targeted checks if needed.
6. Fix the smallest cause, not nearby ugliness.
7. Add or update a regression test when practical.
8. Run targeted validation, then broader validation when sensible.
9. Report exact evidence.

## Evidence Requirements

Good evidence:

- failing command output
- stack trace
- browser-observed behavior
- query result with LIMIT
- specific file/line/diff
- before/after test result

Bad evidence:

- "looks right"
- "probably fixed"
- screenshots without exercising behavior
- invented data facts

## Common Pitfalls

1. Fixing symptoms without reproducing.
2. Broad refactors near the bug.
3. No regression test for a reproducible bug.
4. Claiming UI/data correctness without opening/querying it.
5. Dispatching workers before Patrick understands the failure shape.

## Verification Checklist

- [ ] Failure reproduced or blocker stated.
- [ ] Root cause identified with evidence.
- [ ] Smallest correct fix applied.
- [ ] Regression test added/updated when practical.
- [ ] Commands/browser/data checks run and reported.
