# Patty / Patricia Wiki + Memory Architecture

Session-derived detail for the Pathway agent knowledge architecture skill.

## Problem Shape

- Multiple Patty agents exist, one per business.
- Each Patty should take and retain daily notes for that business.
- Patricia is chief of staff and reviews Patty notes daily.
- Patricia promotes only beyond-business-scoped knowledge into a global Pathway Wiki.
- All Pattys can refer to the promoted global wiki.
- Humans should be able to read the wiki directly, ideally in Obsidian.

## Canonical Recommendation

Use a Git-backed Markdown / Obsidian vault as the canonical Pathway Wiki. Use memory providers only as retrieval/index layers.

```text
Markdown/Obsidian vault = source of truth
Memory provider / embeddings / graph index = retrieval layer
Patricia = curator/editor-in-chief
Pattys = business-local note takers + wiki consumers
```

## Vault Shape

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

## Access Model

Business Patty:

- read/write own business folder
- read global wiki folders
- no default access to other businesses' local notes

Patricia:

- read all business notes
- write Patricia reviews and global pages
- promote only sanitized, evidence-backed cross-business insights

## Promotion Criteria

Promote when at least one applies:

1. Pattern appears across multiple businesses.
2. Single-business issue is severe enough to plausibly affect others.
3. Note reveals a reusable playbook.
4. Note changes global operating policy.
5. Note identifies a reusable vendor/system/process issue.

## Example Daily Note Frontmatter

```yaml
---
title: Daily note - Acme Burgers - 2026-06-15
type: daily-note
scope: business
business_id: acme
business_name: Acme Burgers
agent: patty-acme
date: 2026-06-15
reviewed_by_patricia: false
tags:
  - daily-note
  - vendor
---
```

## Example Global Wiki Page Frontmatter

```yaml
---
title: Vendor cutoff confirmation before holidays
type: playbook
scope: global
owner: patricia
status: active
created: 2026-06-15
updated: 2026-06-15
source_businesses:
  - biz_acme
  - biz_taco_spot
tags:
  - vendors
  - holidays
  - operations
confidence: high
---
```

## Provider Tradeoffs

- Supermemory: best managed semantic recall with per-business/global containers.
- Hindsight: best when Patricia must connect entities and relationships across businesses.
- OpenViking: self-hosted hierarchical backend; still keep Markdown canonical if Obsidian matters.
- Holographic: good local MVP, less suited as a durable multi-business wiki.

## Entity Graph Reasoning

Use graph-style retrieval when Patricia must connect relationships rather than similar wording:

- Vendor X supplies Business A/B/C.
- SKU Y appears in Recipe Z.
- Incident I caused Policy P.
- Different wording in different notes points to one upstream cause.

This supports questions like "which businesses are affected?" and "have we seen this problem before under another name?"
