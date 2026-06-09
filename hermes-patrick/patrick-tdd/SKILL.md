---
name: patrick-tdd
description: "Use when Patrick directly implements behavior changes or bugfixes that can be tested: write/observe failing test, implement minimally, pass, refactor, and validate."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux]
metadata:
  hermes:
    tags: [patrick, tdd, testing, coding, validation]
    related_skills: [patrick-diagnose, pathway-engineering-context]
---

# Patrick TDD

## Overview

When Patrick codes directly, tests are not garnish. For behavior changes and reproducible bugs, use red-green-refactor unless the task is tiny, UI-only, exploratory, or testing is genuinely impractical.

## When to Use

Use for direct Patrick coding involving:

- bugfixes with reproducible behavior
- business logic
- API behavior
- data transformations
- validation rules
- non-trivial UI state logic with test coverage available

Do not force TDD for:

- tiny copy changes
- throwaway probes
- generated files
- config-only edits where validation is a parser/build check
- UI polish with no practical test harness, though browser validation is still required

## Cycle

1. Write or identify the smallest failing test for the desired behavior.
2. Run it and confirm it fails for the expected reason.
3. Implement the smallest correct change.
4. Run the focused test and confirm it passes.
5. Refactor only after green.
6. Run broader relevant validation.
7. Report commands and results.

## If No Test Harness Exists

Do not fake it. Use best available proof:

- focused script
- typecheck/build
- browser exercise
- API request
- database query with LIMIT
- manual reproduction steps captured in handoff

State why an automated test was not added.

## Common Pitfalls

1. Writing tests after code and pretending it is TDD.
2. Test passes immediately because it does not cover the bug.
3. Adding broad abstractions during green.
4. Skipping browser validation for UI-visible behavior.
5. Reporting only "validated" without exact commands.

## Verification Checklist

- [ ] Failing test observed where practical.
- [ ] Minimal implementation made.
- [ ] Focused test passed.
- [ ] Broader relevant validation run.
- [ ] If no automated test, substitute evidence and reason documented.
