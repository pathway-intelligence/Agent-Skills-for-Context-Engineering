---
name: pathway-agent-runtime-prompts
description: "Use when locating, explaining, or modifying Pathway agent runtime prompts, SOUL.md files, Hermes profile prompts, Patrick/Patapop prompts, or generated persona/system instructions in Pathway agent wrappers."
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, hermes, prompts, soul, patrick, patapop, runtime]
    related_skills: [pathway-engineering-context, pathway-skill-bundle]
---

# Pathway Agent Runtime Prompts

## Overview

Use this skill when a user asks where a Pathway agent's system prompt/persona/runtime instructions live, whether `SOUL.md` is the system prompt, or how generated Hermes profile prompts are produced.

The goal is to identify both:

1. the source-of-truth code or checked-in prompt template, and
2. the runtime generated file that Hermes actually loads.

Do not answer from memory when a worktree/branch is provided. Inspect the repo branch and report exact paths.

## Core Pattern

1. Confirm the active branch/worktree if the user names one.
2. Search the relevant wrapper/package for prompt-builder names and runtime writes:
   - `SOUL.md`
   - `build_soul`
   - `system_prompt`
   - `SYSTEM_PROMPT`
   - `You are <agent>`
   - profile-specific builders such as `build_patapop_soul`
3. Report the source builder/template first.
4. Then report where startup writes the generated runtime prompt.
5. Explain the Hermes nuance clearly: `SOUL.md` is the custom profile/persona/system instruction source, but Hermes may wrap it with additional framework, tool, project, or developer instructions before the provider call.

## Patrick / Patapop Prompt Layout

For Patrick in the `hermes-patrick` package, the main source is typically:

```text
hermes-patrick/src/hermes_patrick/start.py
```

Look for:

- `build_soul(config)` — builds Patrick's main runtime prompt.
- `build_patapop_soul(profile_name, config)` — builds Patapop coding/reviewer profile prompts.
- writes to `config.hermes_home / "SOUL.md"` — Patrick runtime prompt.
- writes to `profile_dir / "SOUL.md"` — Patapop runtime prompts.

Runtime locations are:

```text
$HERMES_HOME/SOUL.md
$HERMES_HOME/profiles/<profile-name>/SOUL.md
```

If `HERMES_HOME` is not set in that deployment, inspect config defaults before claiming a concrete path.

## How to Answer "Is SOUL the system prompt?"

Answer yes with nuance:

- For the agent's custom identity, voice, operating rules, and durable runtime behavior, `SOUL.md` is effectively the Hermes profile's system/persona prompt.
- It may not be the complete raw provider-level system message because Hermes can add platform, tool, project, and safety instructions around it.

## Pitfalls

- Do not confuse checked-in code that builds a prompt with the generated runtime `SOUL.md` that Hermes loads.
- Do not assume line numbers across branches; give line numbers only after inspecting that branch.
- Do not edit generated profile `SOUL.md` as the durable fix if startup regenerates it. Patch the builder/template instead.
- Do not claim `SOUL.md` is the only system instruction. It is the custom profile/persona layer, not necessarily the whole provider payload.

## References

- `references/patrick-system-prompt.md` captures a concrete Patrick/Patapop lookup from the `new-hire/patrick` branch investigation.
