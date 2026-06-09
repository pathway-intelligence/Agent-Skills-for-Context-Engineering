# Locating a "missing" deployment via Render Blueprint + git show

Worked example (Pathway, 2026-06-03). Task framed as: "We launched specialized
Telegram bots per business via Hermes. Figure out how to connect/replace the Claude
Agents SDK with the same VM the bot uses." The bots were nowhere local.

## The trap
The first instinct is to design the integration from scratch and write a plan doc
full of assumptions. That's wrong when the thing already exists. Symptoms that you're
about to document something already built:
- User says "we/somebody launched X" (past tense, by someone else).
- No local Hermes profiles (`~/.hermes/profiles/` empty), no Telegram tokens in
  `~/.hermes/.env`, no grep hit for the feature in the working tree.
- User drops a hint like "it has something to do with the @render.yaml and blueprints".

## The discovery pass (what actually worked)

1. Ruled out local: `search_files` for the feature across the repos → only venv/
   node_modules noise. Confirmed no local profiles/tokens. So it's deployed-only.

2. Render MCP — must select workspace first:
   ```
   mcp_render_list_workspaces                       # two teams: "Pathway" + "My Workspace"
   # asked the user which one (don't guess — destructive risk), they picked the team
   mcp_render_select_workspace(ownerID=tea-...)
   mcp_render_list_services
   ```
   The list revealed THREE brand-new services created that same day, all on branch
   `codex/patty-hermes-agent`, repo `pathway-web`, each with its own 10GB persistent
   disk and an 8080 port: `patty-hermes-ELT`, `-ggiata`, `-erose`. The per-tenant
   name cluster = one service per business.

3. Read the Blueprint + the implementation from the branch WITHOUT checking out:
   ```bash
   git fetch origin codex/patty-hermes-agent
   git diff --name-only origin/main...origin/codex/patty-hermes-agent   # the file map
   git show origin/codex/patty-hermes-agent:render.yaml                 # the topology
   git show origin/codex/patty-hermes-agent:patty-agent-service/src/hermes-profile-manager.mjs
   ```
   `git diff --name-only origin/main...origin/<branch>` is the fastest "what did this
   branch add" — it surfaced the key files instantly (profile-manager, mcp-server,
   the ported TS tools under `src/lib/agent/tools/*`, the rewritten web route).

## What the blueprint told us (read it, don't infer it)
- One Render web service per business = the per-business VM. Own persistent disk at
  `/opt/render/project/.data` (= `HERMES_HOME`). Own `PATTY_BUSINESS_ID`, own
  `TELEGRAM_BOT_TOKEN` (`sync: false`).
- One "primary" service (`ELT`) holds the real secrets; siblings inherit every shared
  key via `fromService: { name: patty-hermes-ELT, envVarKey: ... }`. That single
  pattern IS the isolation/secrets model — no need to ask.
- `hermes-profile-manager.mjs` writes a Hermes profile (config.yaml + SOUL.md + .env)
  per (business,userId), then `spawn(hermes, ['gateway','run'])`. SOUL.md redefines
  the agent as "You are Patty." The Claude Agents SDK is replaced, not connected:
  Hermes IS the agent, and the 22 Python MCP tools were re-implemented in TS and
  re-exposed as a Hermes MCP server (`mcp_servers.patty`).

## Lesson
The deployment topology and isolation model of a multi-tenant launch are fully
described by `render.yaml` + the orchestrator file on the branch. Reading those two
via `git show origin/<branch>:<path>` answers "how is this possible / how does it
work" faster and more accurately than designing it yourself. Run this pass BEFORE
authoring any plan; rewrite the plan to "status + what's left to ship" if it already
exists.
