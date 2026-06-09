# Patrick role-runtime skills vs catalog skills

Use this when auditing or fixing Patrick/Patapop role scoping or dashboard profile counts.

## Durable lesson

Installed skills and runtime-loaded skills are different layers.

- Installed/catalog skills: files under each profile's `skills/` tree. These may intentionally be identical across Patrick and all Patapops so task/domain skills are available on demand.
- Runtime role skills: the small set actually preloaded into the agent context at gateway startup or Kanban worker spawn. These define role identity and should differ by role.

If a dashboard says every profile has the same skill count, first check whether it is showing installed catalog count. In Hermes core profile API this field is commonly `skill_count` and comes from counting `SKILL.md` files. It does not prove role preloads are wrong.

## Better dashboard shape

Show both values:

```text
Runtime skills: 20 · Catalog: 90
```

Suggested API fields:

```json
{
  "skill_count": 90,
  "role_skill_count": 20,
  "role_skills": ["patapop-coding-worker", "kanban-worker", "grill-with-docs"]
}
```

## Patrick/Patapop expected runtime counts

Exact counts may change as the role definitions evolve, but the shape should be:

- Patrick/default: orchestrator runtime skills from root `config.yaml` `patrick.preloaded_skills`.
- Patapop coders (`patapop-1..3`): coder runtime defaults, including `patapop-coding-worker`, `kanban-worker`, `grill-with-docs`, and Pathway engineering/testing context.
- Patapop reviewer: reviewer runtime defaults, no `grill-with-docs` unless reviewer workflow explicitly changes.

## Implementation notes

- For Patrick gateway preloads, generate the skill prompt once and write it into root `config.yaml` `agent.system_prompt`; do not put full skill prompts in an env var.
- For Kanban workers, use repeated `--skills <name>` arguments generated from the assignee profile/role and filtered against actual skill availability.
- For dashboards, add `role_skill_count` / `role_skills` instead of renaming `skill_count`; existing UI may still need catalog counts for general profile management.

## Verification recipe

- Query the dashboard profile API with the dashboard session token.
- Confirm coders show `role_skill_count > 0` and `grill-with-docs` in `role_skills`.
- Confirm `skill_count` can remain equal across all profiles without implying a role-scoping failure.
