# Patrick / Patapop profile capabilities

Use this when configuring the standalone `hermes-patrick` exe.dev wrapper as an orchestrator-first Kanban coding fleet.

## Principle

Do not give every profile `HERMES_TOOLSETS=all`. Role-scope tools and MCP servers. Patrick is the Slack-facing orchestrator/integrator; Patapops are headless workers; the reviewer reviews only.

## Architecture tradeoffs and guardrails

The Patrick/Patapop split is coherent: Patrick should normally coordinate, decompose, assign, inspect, and report while Patapops implement and review in bounded worktrees/profiles. This keeps Patrick responsive, preserves a clearer audit trail, enables parallel work, and reduces blast radius.

Known flaws to actively guard against:

- **Too much overhead for tiny edits**: allow a narrow Patrick direct-fix escape hatch for docs/copy/config-only or very small low-risk edits, with verification, but keep substantial code changes delegated to worker + reviewer.
- **Thin handoffs lose intent**: every worker card should include user ask, desired outcome, explicit non-goals, likely files/areas, acceptance criteria, verification commands, browser-verification requirement, risk level, secret/env assumptions, base branch, and expected PR/report shape.
- **Ceremonial reviews are worse than no review**: reviewer must inspect diff, run real checks, verify acceptance criteria, check for secrets/artifacts, browser-verify UI changes when relevant, and state any unverified items plainly.
- **Dashboard is not a privacy boundary**: Patrick/Patricia dashboards are internal operator/admin views. Do not reuse that trust model for customer Patty agents; Patty needs tenant-isolated runtime/profile/service/data access.
- **Skills alone are not isolation**: role boundaries must cover skills, toolsets, env vars/secrets, filesystem/worktrees, and memory/session state. A worker with narrow skills but broad prod env is still overpowered.
- **Agent category boundaries matter**: Patricia is company ops/chief-of-staff, Patrick is engineering orchestrator, Patapops are bounded coding/review workers, and Patty agents are customer/business-scoped assistants. Do not let them all drift back into the same all-tools mega-agent.

## Patrick profile

Purpose:
- Slack/user-facing orchestrator.
- Creates Kanban task graphs.
- Creates integration branches/worktrees.
- Clean-merges worker branches.
- Runs final validation.
- Opens/updates PRs.
- Uses Linear/Granola if enabled.
- Never merges to main.

Recommended toolsets:
- `kanban`
- `terminal`
- `file`
- `browser`
- `web`
- `vision`
- `skills`
- `session_search`
- `memory`
- `messaging`
- `clarify`
- optional `image_gen` / `tts` for Slack/media-facing use
- avoid `cronjob` in v1 unless adding Linear polling/autonomous ticket pickup

Recommended skills:
- `patrick-kanban-orchestrator`
- `kanban-orchestrator`
- `github-pr-workflow`
- `github-repo-management`
- `github-auth`
- `github-code-review`
- `codebase-inspection`
- `hermes-agent`
- `pathway-hermes-patty-agents`
- `pathway-hermes-exedev-agents`
- `hermes-coding-agent-deployment`
- `native-mcp`
- `pathway-engineering-context` if present
- Pathway domain/testing skills such as `nextjs-app-conventions`, `pathway-web-testing`, `pathway-patty-hermes`, `pathway-invoice-pipeline`, `derived-state-staleness-reconcile`

MCP:
- Linear MCP: Patrick only by default.
- Granola MCP: Patrick only by default.
- Playwright MCP: recommended when UI validation is expected.
- Supabase/Postgres MCP: Patrick only by default, preferably read-only. Do not pass service-role DB credentials to every Patapop.

## Patapop coding workers (`patapop-1..3`)

Purpose:
- Implement scoped Kanban cards inside assigned worktree/branch.
- Mini-grill Patrick before edits.
- Validate lane.
- Push worker/fix branch.
- Write structured handoff.
- No Slack personality and no PR-per-worker by default.

Recommended toolsets:
- `terminal`
- `file`
- `browser`
- `web`
- `vision`
- `code_execution`
- `skills`
- Kanban worker tools supplied by dispatcher / `kanban-worker`

Avoid:
- `messaging`
- `clarify`
- `cronjob`
- `delegation`
- `image_gen`
- `tts`
- broad personal/productivity tools unrelated to coding
- persistent memory unless intentionally desired

Recommended skills:
- `patapop-coding-worker`
- `kanban-worker`
- `pathway-engineering-context` if present
- `github-pr-workflow`
- `github-auth`
- `github-repo-management`
- `codebase-inspection`
- `systematic-debugging`
- `test-driven-development`
- `requesting-code-review`
- `spike`
- `writing-plans`
- `nextjs-app-conventions`
- `pathway-web-testing`
- `pathway-patty-hermes`
- `pathway-invoice-pipeline`
- `derived-state-staleness-reconcile`
- `python-debugpy`
- `node-inspect-debugger`

Task/domain skills such as `procurement-data-model`, `sales-data-model`, `price-optimization`, `labor-analysis`, `ubereats-audit`, and `pdf-report` should be task-triggered rather than default-loaded.

MCP:
- Playwright MCP is recommended for UI workers.
- Linear/Granola should usually stay with Patrick; cards should contain distilled acceptance criteria.
- DB access should be omitted by default or read-only and task-specific.

## Patapop reviewer

Purpose:
- Review final integrated branch/PR or explicitly assigned worker branch.
- Do not implement.
- Comment findings with severity, evidence, owner if attributable, and recommendation.
- For UI-visible work, distinguish real browser verification from route-health smoke. Curl/Python `urllib` checks of `http://localhost/...` prove only server reachability; they are not browser/UI verification. A reviewer may approve a small UI copy/layout change from code review + targeted tests when the browser is environment-blocked, but the handoff must explicitly say “no real browser verification performed” and list the blocker. Prefer Playwright MCP/local Playwright/browser automation for visual/UI checks when available, and include screenshot/DOM evidence when claiming browser verification.

Recommended toolsets:
- `terminal`
- `file`
- `browser`
- `web`
- `vision`
- `skills`
- Kanban worker tools
- `code_execution` optional for deterministic probes

Avoid:
- `messaging`
- `clarify`
- `cronjob`
- `delegation`
- `memory`
- `image_gen`
- `tts`

Recommended skills:
- a dedicated `patapop-reviewer` skill if available; otherwise `patapop-coding-worker` reviewer section
- `kanban-worker`
- `github-code-review`
- `github-pr-workflow`
- `requesting-code-review`
- `systematic-debugging`
- `codebase-inspection`
- `pathway-engineering-context` if present
- `nextjs-app-conventions`
- `pathway-web-testing`

## Strong implementation recommendation

Generate role-specific profile config instead of writing Patrick's exact `config.yaml` into every Patapop profile. A practical shape is:

```python
build_config_yaml(config, role="patrick" | "coder" | "reviewer" | "base")
```

Role-specific config should vary:
- `toolsets`
- `platform_toolsets`
- `mcp_servers`
- memory settings
- possibly model/provider

Keep `patapop-base` as a template only and never assign it real Kanban work.

## Installed skills vs loaded skills

Do not confuse “all skills are installed in each profile” with “profiles are correctly role-scoped.” In Patrick's wrapper, `bootstrap_patapop_profiles()` has copied the root skills tree into every Patapop profile before:

```python
shutil.copytree(source_skills, profile_dir / "skills", dirs_exist_ok=True)
```

That makes every profile show the same installed skill count (e.g. 82). For Patrick/Patapop this is **not acceptable**: if a Patapop can call `skill_view` on all installed skills, it effectively has access to the whole catalog. Runtime preloading alone is not enough. Patapop profile `skills/` directories must be role-scoped and should include `.no-bundled-skills` so Hermes/dashboard/update flows do not re-seed the full bundled catalog.

Hermes/Kanban worker spawning currently auto-loads `kanban-worker` when available, plus any task-specific `task.skills`. It does not automatically load Patrick/Patapop role skills just because they exist on disk. SOUL.md saying “load/use X” is guidance, not a hard preload.

When auditing or fixing Patrick profiles, verify both layers:

1. **Availability/catalog:** the role skills exist somewhere under the profile's `skills/` tree.
2. **Runtime preload:** the launch/spawn command includes the correct `--skills` values or task cards include the correct `skills` list.

Recommended hard preload defaults:

- Patrick/orchestrator startup: `patrick-kanban-orchestrator`, `kanban-orchestrator`, `pathway-engineering-context`, `pathway-hermes-patty-agents`, `pathway-hermes-exedev-agents`, GitHub workflow/auth/review skills.
- Patapop coders (`patapop-1..3`): `patapop-coding-worker`, `kanban-worker`, `grill-with-docs`, `pathway-engineering-context`, plus core coding/debugging/testing skills.
- Patapop reviewer: `patapop-reviewer`, `kanban-worker`, `github-code-review`, `github-pr-workflow`, `requesting-code-review`, `pathway-engineering-context`.

Dashboard/accounting pitfall:

- Hermes profile dashboard `skill_count` is an installed catalog count, not a runtime preload count. Patrick/Patapop profiles may correctly share the same catalog count (e.g. 90 skills) while having different role-runtime preloads.
- Do not use “Skills: N” alone to audit role correctness. Expose/display separate fields such as `role_skill_count` and `role_skills`, and label the UI as `Runtime skills: X · Catalog: Y`.
- For Patrick dashboard patches, derive Patrick runtime skills from root `config.yaml` `patrick.preloaded_skills`; derive Patapop coder/reviewer runtime skills from the role spawn defaults, filtering only actually installed skills. The coder runtime list must include `grill-with-docs`.

Implementation options:

- Add role-specific startup/preload skills to Patrick wrapper config generation and worker spawn command construction.
- For Patrick gateway preloads, do **not** put full `build_preloaded_skills_prompt(...)` output in `HERMES_EPHEMERAL_SYSTEM_PROMPT`; large skill bundles can exceed OS `execve`/argument-list limits and crash with `OSError: [Errno 7] Argument list too long`. Write the generated prompt into root `config.yaml` under `agent.system_prompt` instead; gateway already loads that value.
- For Patapop Kanban workers, patch/extend the worker spawn command to pass repeated `--skills <name>` arguments based on `profile_arg` (`patapop-1..3` vs `patapop-reviewer`). Filter against actual skill availability in the profile home so missing skills do not abort CLI startup.
- Patapop coders should hard-preload `grill-with-docs` in addition to `patapop-coding-worker`, `kanban-worker`, and Pathway context.
- Or ensure Patrick-created Kanban cards always set `task.skills` for the assignee role.
- Prefer launch/spawn-level defaults for role identity skills, and task-level `task.skills` only for domain-specific add-ons.

## Pathway context skill

When repo instructions are scattered across `pathway-web/AGENTS.md`, `pathway-web/CLAUDE.md`, `pathway-agents/CLAUDE.md`, `patty/CLAUDE.md`, and `patricia/CLAUDE.md`, create or maintain a single bundled `pathway-engineering-context` skill. It should encode:
- product-focused engineering stance
- understand before coding
- no overscope / KISS / YAGNI / SOLID
- git branch/commit/push discipline
- DB LIMIT/read-only discipline
- UI requires real browser/Playwright validation
- repo architecture and validation commands
- Patricia-specific Challenge vs CRM app split and Python venv rule
