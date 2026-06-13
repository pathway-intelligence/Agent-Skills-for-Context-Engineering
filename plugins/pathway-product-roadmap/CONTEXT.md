# Pathway Intelligence Mental Model Context

This file is the human correction layer for the roadmap plugin. Edit it when the generated mental model puts something in the wrong place, misses a product area, or needs a persistent note.

## What this map is

This is NOT a PR board and NOT a docs index. PRs and docs are supporting evidence.

This is a mental model of Pathway Intelligence: the whole company/product/system as a restaurant intelligence platform.

## Canonical system layers

- Restaurant Reality: owners, GMs, shifts, menus, vendors, invoices, prep, labor, sales, margin pressure, real operational decisions.
- Data Foundation: ingestion, normalization, entity matching, source systems, business context graph, historical facts.
- RMS Operating System: inventory, purchasing, invoices, recipes, menu, production scheduling, admin workflows, system-of-record surfaces.
- Patty Intelligence: AI GM, Smart Mode/chat, reports, analytical engines, recommendations, memory, proactive judgment.
- Execution Loops: review queues, approval gates, task management, progress tracking, human-in-the-loop control.
- Agent Platform & Skills: Hermes/Patty business agents, skills, internal operators, dashboard plugins, scheduled intelligence, deployment/runtime infrastructure.

## Internal lenses

The old three-way split still matters as an internal lens:

- Skills generally maps to Agent Platform & Skills.
- Patty generally maps to Patty Intelligence, but can touch Data Foundation and Execution Loops.
- RMS generally maps to RMS Operating System, but can touch Data Foundation and Restaurant Reality.

## Forced placements

Add lines in this format when the generator needs steering:

- `pathway-web/my-app/src/app/inventory` => RMS Operating System > Inventory
- `pathway-agents/menu-manager-sdk` => Patty Intelligence > Analytical engines
- `skills/hermes-user/patty-sales-data` => Agent Platform & Skills > Reusable skills
- `invoice-parsing-agent` => Data Foundation > Source systems
- `linear-business-tickets` => Execution Loops > Task management

## Product notes

- Customer-facing reasoning belongs under Patty Intelligence.
- Operational system-of-record workflows belong under RMS Operating System.
- Messy source-data work belongs under Data Foundation.
- Human approval/review/follow-up belongs under Execution Loops.
- Agent runtime, skills, dashboards, scheduled jobs, and internal coding agents belong under Agent Platform & Skills.
- If unsure, attach evidence to the most stable concept rather than the newest implementation artifact.
