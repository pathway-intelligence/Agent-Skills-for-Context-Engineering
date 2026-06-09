---
name: porting-mcp-servers-to-hermes
description: "Migrate MCP server configs from Claude Code (or other clients) into Hermes config.yaml, with format translation and auth pitfalls."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [MCP, Migration, Config, ClaudeCode]
    related_skills: [native-mcp]
---

# Porting MCP Servers Into Hermes

When a user asks to "connect to X MCP" or "port over the MCPs from Claude Code (or
Cursor/Windsurf/etc.)", the job is: find the source config, translate it to Hermes'
`mcp_servers:` schema, install the `mcp` SDK if needed, write the block, and flag any
auth that won't carry over. For the Hermes-side schema reference, see the bundled
`native-mcp` skill — THIS skill is about the migration workflow and the gotchas the
bundled skill doesn't cover.

## Step 1 — Locate the source client's MCP config

Claude Code stores MCP configs in MULTIPLE places. Check ALL of them — the global file
is often empty while the real servers live in project-local files:

  - `~/.claude.json` — global. Has a top-level `mcpServers: {}` (often empty) AND a
    `projects` map where each project path can carry its own `mcpServers`. Parse it:
        python3 -c "import json,os; d=json.load(open(os.path.expanduser('~/.claude.json'))); \
        print(json.dumps(d.get('mcpServers',{}),indent=2)); \
        [print('PROJ',k,json.dumps(v.get('mcpServers',{}),indent=2)) for k,v in d.get('projects',{}).items() if v.get('mcpServers')]"
  - Project-local `.mcp.json` files — one per repo root, committed to the project.
    Find them: `find <projects_dir> -maxdepth 3 -name ".mcp.json"`
  - `~/.claude/` dir holds sessions/skills/etc. but NOT the MCP server list.

Other clients: Cursor uses `~/.cursor/mcp.json`; Windsurf uses
`~/.codeium/windsurf/mcp_config.json`. Same `mcpServers` shape.

## Step 2 — Translate the format

Claude Code / Cursor use a `mcpServers` object keyed by name. Hermes uses `mcp_servers`
(note the underscore) at the top level of `~/.hermes/config.yaml`. Field mapping:

  stdio server (Claude Code):
    "name": { "type": "stdio", "command": "npx", "args": [...], "env": {} }
  ->  Hermes:
    name:
      command: "npx"
      args: [...]
      # drop "type"; Hermes infers transport from command-vs-url

  http server (Claude Code):
    "name": { "type": "http", "url": "https://..." }
  ->  Hermes:
    name:
      url: "https://..."
      headers:
        Authorization: "Bearer <TOKEN>"   # see auth pitfall below
      timeout: 180
      connect_timeout: 30

Hermes registers each as `mcp_<server>_<tool>`. There is NO hot-reload — adding servers
requires a full Hermes restart (kill the session, start fresh).

## Step 3 — Ensure the `mcp` SDK is present in the RIGHT venv

Hermes runs from its own venv, launched via a bash wrapper. Do NOT trust `which python`
or system `pip`. Resolve the real interpreter:

  cat /Users/<user>/.local/bin/hermes   # wrapper execs venv/bin/hermes
  # typical venv: ~/.hermes/hermes-agent/venv

Verify the SDK (it is frequently ALREADY bundled — check before installing):

  VENV=~/.hermes/hermes-agent/venv
  "$VENV/bin/python" -c "import mcp, mcp.client.streamable_http; print('mcp + http OK')"

If missing, the venv often has no pip. Install with uv against that venv's python, or
`"$VENV/bin/python" -m pip install mcp` if pip exists. Do not install into system Python
— it will silently never load.

## Auth pitfall — the #1 reason a ported server "connects but fails"

Claude Code HTTP MCP servers commonly list ONLY a url with no headers (e.g. Supabase:
`{"type":"http","url":"https://mcp.supabase.com/mcp"}`). That is NOT because they need
no auth — it's because Claude Code does interactive browser OAuth and caches the token
SEPARATELY from `.mcp.json`. Hermes has no interactive OAuth; it authenticates HTTP MCP
via a static `Authorization: Bearer <token>` header only.

So a verbatim copy of such a server WILL connect and then 401 on the first tool call.
For each headerless HTTP server, you MUST obtain a static token from the user:
  - Supabase: personal access token, `sbp_...` (Account -> Access Tokens)
  - Render:   API key, `rnd_...` (Account Settings -> API Keys)
  - GitHub:   PAT, `ghp_...`

stdio servers that point at a localhost URL (e.g. `agentation-mcp ... --http-url
http://localhost:4747`) need no token but only work when that local server is running.

## Handling tokens safely

Offer the user two paths and let them pick:
  (a) They paste the token; you write it into config.yaml.
  (b) You write the block with a clear placeholder (e.g. `Bearer YOUR_SUPABASE_TOKEN`)
      and tell them exactly which line to edit, so the secret never enters your context.
Path (b) is the cleaner default for secrets — recommend it.

## Pitfalls

- "Port over the MCPs from Claude Code" does NOT include servers Claude Code never had.
  Read the actual config first and tell the user the real list — don't assume Render/
  Supabase/etc. is there because they mentioned it earlier. Set expectations from data.
- Same server can appear in multiple project `.mcp.json` files (dedupe by name).
- Hermes key is `mcp_servers` not `mcpServers` and not `mcp` — wrong key = silent no-op.
- Verify the SDK import (including `mcp.client.streamable_http` for HTTP servers) before
  declaring success; HTTP transport is a separate import that older `mcp` builds lacked.
