---
name: pathway-agent-knowledge-architecture
description: >
  Use when designing or modifying Pathway agent memory, note-taking, wiki,
  knowledge-base, or cross-agent knowledge-sharing architecture for Patty,
  Patricia, Patrick, or other Pathway agents.
version: 1.0.0
author: Pathway
license: proprietary
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pathway, agents, memory, wiki, patty, patricia, knowledge-base, obsidian]
    related_skills: [patty-architecture, pathway-agent-runtime-prompts, patricia-workflow-authoring]
---

# Pathway Agent Knowledge Architecture

## When To Use

Use this skill when the user asks about any of these for Pathway agents:

- Patty or Patricia memory design
- daily notes, retained notes, or agent notetaking
- cross-business knowledge sharing
- a Pathway wiki or knowledge base
- Obsidian / Markdown / Git-backed docs for agents and humans
- deciding between Hermes memory providers for Pathway agent knowledge
- separating business-scoped Patty knowledge from global Patricia knowledge

## Core Principle

Do not make an opaque memory provider the canonical source of truth for Pathway operational knowledge.

For durable company knowledge, prefer:

```text
Git-backed Markdown / Obsidian vault = source of truth
Memory provider / embeddings / graph index = retrieval layer
Patricia = curator/editor-in-chief
Pattys = business-local note takers + global wiki consumers
```

Hermes built-in memory is too small for daily notes or a wiki. Use it only for compact meta-facts such as where the wiki lives or the promotion policy.

## Patty / Patricia Knowledge Model

Business Patty:

- One Patty per business.
- Writes daily notes for that business.
- Retains business-local details in a business-scoped namespace/folder/container.
- Reads the global Pathway Wiki as guidance.
- Should not casually read another business's local notes.

Patricia:

- Chief-of-staff agent.
- Reviews all Patty daily notes on a schedule.
- Promotes only evidence-backed, reusable, cross-business knowledge.
- Writes global wiki pages: playbooks, policies, patterns, glossary, executive reviews.
- Keeps business-specific gossip/local incidents out of global guidance unless sanitized and generalized.

## Recommended Wiki Shape

Use an Obsidian-compatible Markdown vault in Git when humans need to browse and audit the knowledge.

```text
pathway-wiki/
├── 00-inbox/
├── 10-businesses/
│   └── {business_slug}/
│       ├── daily-notes/
│       ├── decisions/
│       ├── vendors/
│       └── open-issues/
├── 20-global-playbooks/
├── 30-cross-business-patterns/
├── 40-policies/
├── 50-patricia-reviews/
├── 60-glossary/
└── 90-archive/
```

## Access Boundaries

Default read/write model:

- Patty for business A: read/write `10-businesses/business-a/**`.
- Patty for business A: read global folders `20-global-playbooks`, `30-cross-business-patterns`, `40-policies`, `60-glossary`.
- Patty for business A: no default access to `10-businesses/business-b/**`.
- Patricia: read all business folders and write global folders plus `50-patricia-reviews`.

This prevents cross-business leakage while still letting global lessons flow down to every Patty.

## Patricia Promotion Policy

Patricia should not blindly absorb Patty notes. She should review and promote.

Promote a local note into global knowledge only when at least one condition is true:

1. The pattern appears across multiple businesses.
2. A single-business issue is severe enough to plausibly affect others.
3. The note reveals a reusable playbook or checklist.
4. The note changes global operating policy.
5. The note identifies a reusable vendor, system, reporting, or process issue.

Promoted insights must include evidence: source business, date, summary/quote, confidence, and recommended action.

## Memory Provider Guidance

Choose the retrieval layer by bottleneck. When the user asks for provider differentiation, keep each provider to **two lines max: pros + cons** unless they explicitly request depth.

- Markdown/file search first: best initial version; keeps the system auditable and simple.
- Supermemory: managed semantic recall with containers; good for one container per business Patty plus global Patricia containers. Its Dynamic Dreaming feature adds background reconsolidation: it can merge related memories, resolve contradictions, generate inferred memories/derivation graphs, and reweight old facts as new Patty notes arrive.
- Hindsight: strongest fit for explicit entity/relationship reasoning; use when Patricia must connect vendors, SKUs, locations, incidents, policies, tools, and businesses across notes with traceable graph-style reflection.
- OpenViking: self-hosted hierarchy; useful when the hierarchy itself should be served/browsed by a retrieval backend, but keep Markdown canonical if Obsidian matters.
- Holographic: local-only MVP; useful for quick prototypes, not necessarily the long-term wiki.

Default recommendation for the Patty/Patricia wiki system:

- If synthesis/agent graph behavior is P1000 and only one provider can be chosen, prefer **Hindsight** for the reasoning layer.
- If fast practical autonomous cross-note synthesis matters more than explicit graph control, **Supermemory with Dynamic Dreaming** is now a serious contender.
- In both cases, Patricia should curate/write the clean Pathway Wiki; memory-provider inferences are inputs, not automatically trusted canonical pages.

## Entity Graph Reasoning Explained

Entity graph reasoning means connecting nouns and relationships, not just semantically similar text.

Entities:

- businesses
- locations
- vendors
- SKUs
- recipes
- menu items
- tools/systems
- employees/managers
- incidents
- decisions
- policies

Relationships:

- vendor supplies business
- SKU appears in recipe
- incident affects location
- policy came from incident
- tool failure causes reporting issue
- repeated issue spans multiple businesses

Use graph-style retrieval when the user needs answers like:

- Which businesses are affected by this vendor/system issue?
- Have we seen this problem under different wording?
- Are three separate failures actually one upstream cause?
- Which policies/playbooks came from these incidents?

## Self-Hosted Hierarchy Explained

Self-hosted hierarchy means Pathway owns a structured knowledge tree rather than relying on opaque provider storage. This can be local files, Git, S3/R2, Postgres, OpenViking, or an internal docs app.

For Obsidian-readable workflows, Markdown-in-Git should stay canonical; self-hosted retrieval systems can index or mirror it.

## Daily Workflow Pattern

1. Each Patty writes a structured daily note under its business folder.
2. Patricia's daily review reads new notes across businesses.
3. Patricia creates a review note under `50-patricia-reviews/YYYY-MM-DD.md`.
4. Patricia updates or creates global pages for promoted insights.
5. Pattys retrieve global pages as read-only guidance.

## Linked References

- `references/patty-patricia-wiki-memory.md` contains concrete vault shapes, example frontmatter, promotion criteria, and provider tradeoffs from the originating Patty/Patricia design discussion.
- `references/supermemory-dynamic-dreaming.md` captures the Dynamic Dreaming research note and how to position it against Hindsight/OpenViking for Patty/Patricia synthesis.
