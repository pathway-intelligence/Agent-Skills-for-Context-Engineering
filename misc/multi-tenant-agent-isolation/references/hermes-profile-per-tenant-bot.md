# Hermes profile-per-tenant for CHAT BOTS (the case where profiles ARE right)

The SKILL.md "Wrong tools" section says Hermes profiles are WRONG — that is
correct ONLY for the shared web-request tenancy case (one HTTP service, N tenants
hitting `/api/chat` concurrently; isolation must be ContextVar + RLS, NOT one
process per user).

This reference covers the OPPOSITE, complementary case where profiles are the
RIGHT primitive: a per-tenant **messaging bot** (e.g. Telegram via Hermes), one
long-lived bot identity per business, each with its own token, skills, memory,
and workspace. Here "one instance per business" is the natural shape, not a
crude workaround — Hermes profiles exist precisely for "I run several different
bots."

## The two cases (don't conflate them)

| | Shared WEB service | Per-tenant BOT |
|---|---|---|
| Topology | 1 stateless service, N tenants per request | 1 gateway, 1 PROFILE per tenant |
| Isolation primitive | ContextVar + Postgres RLS | Hermes profile (skills/memories/sessions/.env) |
| Tenant id source | server-derived per request | pinned in profile `.env` (`PATTY_BUSINESS_ID`) |
| Profiles? | WRONG (re-creates process-per-user) | RIGHT (that's what they're for) |

Both can coexist for the SAME product: web chat stays a shared RLS-protected
service; the bot front door is profile-per-tenant. They must share the same data
and tool layer (below) so they're one brain, not two.

## The integration pattern: connect/replace a bespoke agent runtime with Hermes

Scenario from the Pathway session: Patty is a bespoke runtime
(`pathway-agents/menu-manager-sdk`) that spins up a fresh `ClaudeSDKClient` per
request with **22 in-process MCP tool servers** built via `create_sdk_mcp_server`.
Goal: make the new per-business Telegram bots (Hermes) the SAME Patty — shared
files + memory — and eventually retire the bespoke `ClaudeSDKClient`.

The key insight: **Hermes is itself a Claude-Agent-SDK-class runtime.** "Replace
the SDK with the Hermes VM" = let the Hermes agent loop BE the agent, driven by
the same tools + data. Don't bolt a second brain on.

### The one real obstacle, and the right bridge

The bespoke tools are IN-PROCESS (`create_sdk_mcp_server`) — they only exist
inside that runtime's process (and often a different language). Two bridges:

- (A) Re-implement every tool as a native Hermes tool (`tools/*.py`). HIGH
  effort, DUPLICATES business logic, two copies to maintain. ❌ Violates DRY.
- (B) Expose the tools ONCE as standalone **HTTP MCP servers**; Hermes connects
  as an MCP CLIENT (`hermes mcp add <name> --url https://.../mcp/<ns>`). Business
  logic stays in the existing `services/*` modules, untouched. Both front doors
  (web + bot) call the same endpoints. ✅ This is the seam.

Bonus: an E2B/sandbox rearchitecture that moves the runtime out and hosts tools
as HTTP MCP servers on Render is cutting EXACTLY this seam already — ride it
instead of inventing a parallel one. Check for an in-flight plan before designing.

### Mapping the bespoke runtime onto Hermes profiles

| Bespoke Patty | Hermes-native equivalent |
|---|---|
| JWT scoping + per-request workspace_dir | profile (own skills/memory/sessions) + `terminal.cwd` |
| `memories` table keyed by business_id | shared memory backend OR profile `memories/` |
| 22 `create_sdk_mcp_server` tools | HTTP MCP servers + Hermes native MCP client |
| `chat_conversations` + SDK session store | profile `state.db` (SQLite + FTS5) |
| business system prompt | profile-level skill or personality |

- **Share files:** point profile `cwd` (and the `file` toolset) at a DURABLE
  shared workspace (Supabase bucket mirror), not a per-request ephemeral dir, so
  uploads + generated reports are visible from both web and bot.
- **Share memory:** preferred = a custom Hermes memory backend that reads/writes
  the SAME Supabase `memories` row per business → true single source of truth
  with web Patty. Fallback = profile `memories/`, but that diverges.

### Per-turn auth from Hermes (the gotcha to verify early)

Hermes's MCP client must attach a per-business JWT on EVERY MCP call (so the
Render-side tools scope to the right tenant — same RLS-under-authed-role posture
as the rest of this skill). Confirm Hermes supports per-server auth headers / a
token-minting hook; if not, add a thin auth shim. The bot VM should hold NO
Supabase service-role key — all data access goes through JWT-authed MCP servers.
(See SKILL.md trap #1: service-role bypasses RLS — don't regress it here.)

### Phasing (clean break per tenant, never big-bang)

0. Confirm the bot TOPOLOGY first (profile-per-business vs separate VM vs shared
   profile by chat routing). It changes everything downstream. Don't assume.
1. Land the HTTP-MCP extraction (prereq — may already be in flight).
2. Stand up the gateway + one profile per pilot business; `hermes mcp add` the
   namespaces; port the system prompt to a profile skill/personality.
3. Unify memory + files (shared backend + durable workspace).
4. (The prize) Route the web front door through the same Hermes runtime (API
   Server adapter, preserving the existing `/api/chat/stream` contract) → ONE
   brain, two front doors, bespoke SDK orchestration retired.
5. Pilot one business, verify web + bot hit the same memory/files/tools, then
   roll out a profile at a time.

## TL;DR

For a per-tenant CHAT BOT, profile-per-tenant is RIGHT (not the web-tenancy
anti-pattern). To unify it with an existing bespoke agent runtime: expose the
runtime's tools ONCE as HTTP MCP servers, make each bot a Hermes profile that
connects as an MCP client, share a durable workspace as `cwd`, and share memory
via a common backend. Web + bot become two front doors to one agent.
