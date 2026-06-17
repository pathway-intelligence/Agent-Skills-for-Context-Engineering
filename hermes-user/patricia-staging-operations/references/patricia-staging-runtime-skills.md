# Patricia staging runtime skills and morning briefs

## Failure mode observed

Patricia staging posted only an E+ROSE rally. When challenged, it explained that the loaded `customer-task-management` skill said: `Pilot scope: E+Rose only. Ignore every other customer until told otherwise.`

The repo skill had already been broadened to all registered customers, but the live runtime skill at `/var/data/hermes/skills/productivity/customer-task-management/SKILL.md` was stale. The source copy under `/app/hermes-patricia/skills/customer-task-management.md` was not sufficient because Hermes skill lookup loaded the installed runtime skill.

## Fix pattern

Add startup/deploy logic that installs bundled Patricia skills into the live Hermes home:

```python
def install_bundled_skills(config):
    source_dir = Path(__file__).resolve().parents[2] / "skills"
    skills_dir = config.hermes_home / "skills" / "productivity"
    for source in sorted(source_dir.glob("*.md")):
        target_dir = skills_dir / source.stem
        target_dir.mkdir(parents=True, exist_ok=True)
        text = source.read_text(encoding="utf-8", errors="replace")
        (target_dir / "SKILL.md").write_text(_skill_doc_with_frontmatter(source, text), encoding="utf-8")
```

Call it during Hermes home preparation, alongside bundled plugin installation.

## Verification commands

On staging:

```bash
ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes exedev@patricia-staging.exe.xyz '
  docker exec hermes-patricia-hermes-patricia-1 sh -lc "
    grep -n \"Pilot scope\|Scope: every customer\|Morning Brief\|Every Little Thing\|Loreto\" \
      /var/data/hermes/skills/productivity/customer-task-management/SKILL.md
    ! grep -q \"Pilot scope: E+Rose only\" \
      /var/data/hermes/skills/productivity/customer-task-management/SKILL.md
  "
  curl -fsS http://127.0.0.1:8080/health
  curl -fsS http://127.0.0.1:8080/ready
'
```

Expected evidence:

- Runtime skill contains `Scope: every customer in the registry`.
- Runtime skill includes all registered customers, including Every Little Thing and Loreto.
- Runtime skill includes `Morning Brief` / structured Slack format.
- Old `Pilot scope: E+Rose only` line is absent.
- Health and readiness are green.

## User formatting preference

For Patricia customer-task Slack output, use rich mrkdwn with clear separation and a fully structured morning brief. The user explicitly asked for rich text formatting, clear easy-to-read separation, and a fully structured-looking morning brief. Future customer rally/standup changes should preserve that style.
