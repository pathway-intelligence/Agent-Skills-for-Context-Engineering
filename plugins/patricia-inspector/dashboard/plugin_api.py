"""Patricia dashboard inspector plugin API.

Mounted at /api/plugins/patricia-inspector/ by Hermes dashboard.
Reads only local runtime files and sanitized configuration; never reveals env
values or secrets.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter

router = APIRouter()

MAX_DOC_CHARS = 80000
MAX_SKILLS = 500
MAX_TOOLS_PER_SET = 80
_SECRET_KEY_RE = re.compile(r"(key|token|secret|password|credential|dsn|url)$", re.I)
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def _home() -> Path:
    return Path(os.environ.get("HERMES_HOME") or "~/.hermes").expanduser().resolve()


def _read_text(path: Path, max_chars: int = MAX_DOC_CHARS) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
    if len(text) > max_chars:
        return text[:max_chars] + "\n\n[truncated by Patricia inspector]"
    return text


def _rel(path: Path) -> str:
    try:
        return str(path)
    except Exception:
        return path.name


def _stat(path: Path) -> dict[str, Any]:
    try:
        st = path.stat()
        return {"size": st.st_size, "mtime": int(st.st_mtime)}
    except Exception:
        return {"size": None, "mtime": None}


def _doc(path: Path, *, kind: str, profile: str | None = None) -> dict[str, Any] | None:
    if not path.exists() or not path.is_file():
        return None
    content = _read_text(path)
    s = _stat(path)
    return {
        "path": _rel(path),
        "name": path.name,
        "kind": kind,
        "profile": profile,
        "size": s["size"],
        "mtime": s["mtime"],
        "content": content,
        "lines": content.count("\n") + (1 if content else 0),
    }


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _sanitize(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {str(k): _sanitize(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v, key) for v in value]
    if _SECRET_KEY_RE.search(key or ""):
        if value in (None, "", [], {}):
            return value
        return "<redacted>"
    return value


def _frontmatter(text: str) -> dict[str, Any]:
    m = _FRONTMATTER_RE.match(text or "")
    if not m:
        return {}
    try:
        raw = yaml.safe_load(m.group(1))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _skill_row(path: Path, skill_root: Path) -> dict[str, Any] | None:
    text = _read_text(path, 12000)
    fm = _frontmatter(text)
    try:
        rel = str(path.parent.relative_to(skill_root))
    except Exception:
        rel = path.parent.name
    name = str(fm.get("name") or path.parent.name)
    desc = str(fm.get("description") or "").strip()
    tags: list[str] = []
    raw_meta = fm.get("metadata")
    meta = raw_meta if isinstance(raw_meta, dict) else {}
    raw_hermes = meta.get("hermes")
    hermes = raw_hermes if isinstance(raw_hermes, dict) else {}
    raw_tags = hermes.get("tags") or fm.get("tags") or []
    if isinstance(raw_tags, list):
        tags = [str(t) for t in raw_tags[:12]]
    s = _stat(path)
    return {
        "name": name,
        "path": str(path),
        "relative_path": rel,
        "description": desc,
        "tags": tags,
        "size": s["size"],
        "mtime": s["mtime"],
    }


def _collect_docs(home: Path) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    candidates: list[tuple[Path, str, str | None]] = [
        (home / "SOUL.md", "runtime-prompt", "default"),
        (home / "SYSTEM.md", "runtime-prompt", "default"),
        (home / "AGENTS.md", "runtime-prompt", "default"),
        (Path("/workspace/team-context.md"), "team-context", None),
        (Path("/app/hermes-patricia/README.md"), "package-doc", None),
    ]
    profiles = home / "profiles"
    if profiles.exists():
        for p in sorted(profiles.iterdir()):
            if not p.is_dir():
                continue
            for filename in ("SOUL.md", "SYSTEM.md", "AGENTS.md", "CLAUDE.md", "README.md"):
                candidates.append((p / filename, "profile-doc", p.name))
    # Include root markdown in HERMES_HOME without wandering into huge histories.
    for p in sorted(home.glob("*.md")):
        candidates.append((p, "runtime-md", "default"))

    seen: set[str] = set()
    for path, kind, profile in candidates:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        row = _doc(path, kind=kind, profile=profile)
        if row:
            docs.append(row)
    docs.sort(key=lambda d: (d.get("kind") != "runtime-prompt", d.get("profile") or "", d.get("name") or ""))
    return docs


def _collect_toolsets(config: dict[str, Any]) -> dict[str, Any]:
    try:
        from toolsets import get_all_toolsets, resolve_toolset
    except Exception:
        return {"enabled": [], "all": [], "total_tools": 0, "error": "toolsets module unavailable"}

    toolsets = get_all_toolsets()
    cfg_toolsets = config.get("toolsets") if isinstance(config.get("toolsets"), list) else []
    enabled = [str(t) for t in cfg_toolsets]
    rows = []
    total_tools: set[str] = set()
    for name in sorted(toolsets.keys()):
        meta = toolsets.get(name) or {}
        try:
            tools = resolve_toolset(name)
        except Exception:
            fallback_tools = meta.get("tools") if isinstance(meta, dict) else []
            tools = list(fallback_tools) if isinstance(fallback_tools, list) else []
        for tool in tools:
            total_tools.add(str(tool))
        rows.append({
            "name": name,
            "enabled": name in enabled,
            "description": meta.get("description") or "",
            "includes": list(meta.get("includes") or []),
            "tools": [str(t) for t in tools[:MAX_TOOLS_PER_SET]],
            "tool_count": len(tools),
        })
    enabled_tools: set[str] = set()
    for name in enabled:
        try:
            enabled_tools.update(str(t) for t in resolve_toolset(name))
        except Exception:
            pass
    return {
        "enabled": enabled,
        "enabled_tools": sorted(enabled_tools),
        "enabled_tool_count": len(enabled_tools),
        "all": rows,
        "total_tools": len(total_tools),
    }


def _collect_skills(home: Path) -> dict[str, Any]:
    root = home / "skills"
    rows: list[dict[str, Any]] = []
    if root.exists():
        for path in sorted(root.rglob("SKILL.md"))[:MAX_SKILLS]:
            row = _skill_row(path, root)
            if row:
                rows.append(row)
    rows.sort(key=lambda r: (r.get("relative_path") or "", r.get("name") or ""))
    return {"count": len(rows), "items": rows}


def _profile_dir(home: Path, name: str) -> Path:
    return home if name == "default" else home / "profiles" / name


def _profile_summary(home: Path, name: str) -> dict[str, Any]:
    root = _profile_dir(home, name)
    profile_yaml = _load_yaml(root / "profile.yaml")
    config = _sanitize(_load_yaml(root / "config.yaml"))
    skills = _collect_skills(root)
    docs = []
    for filename in ("SOUL.md", "SYSTEM.md", "AGENTS.md", "CLAUDE.md", "README.md", "profile.yaml", "config.yaml", "memories/MEMORY.md", "memories/USER.md"):
        row = _doc(root / filename, kind="profile-file", profile=name)
        if row:
            docs.append(row)
    return {
        "name": name,
        "path": str(root),
        "description": str(profile_yaml.get("description") or "") if profile_yaml else "",
        "config": config,
        "quality": _quality(config, root) if config else [],
        "toolsets": _collect_toolsets(config) if config else {"enabled": [], "enabled_tools": [], "enabled_tool_count": 0, "all": [], "total_tools": 0},
        "skills": skills,
        "docs": docs,
        "doc_count": len(docs),
        "exists": root.exists(),
    }


def _collect_profile_summaries(home: Path) -> list[dict[str, Any]]:
    names = ["default"]
    profiles = home / "profiles"
    if profiles.exists():
        names.extend(p.name for p in sorted(profiles.iterdir()) if p.is_dir())
    return [_profile_summary(home, name) for name in names]


def _profile_doc_stats(home: Path) -> list[dict[str, Any]]:
    out = []
    default = {"name": "default", "path": str(home), "docs": [], "description": ""}
    profile_yaml = _load_yaml(home / "profile.yaml")
    default["description"] = str(profile_yaml.get("description") or "") if profile_yaml else ""
    for filename in ("SOUL.md", "SYSTEM.md", "AGENTS.md", "CLAUDE.md"):
        p = home / filename
        if p.exists():
            default["docs"].append({"name": filename, **_stat(p)})
    out.append(default)
    profiles = home / "profiles"
    if profiles.exists():
        for p in sorted(profiles.iterdir()):
            if not p.is_dir():
                continue
            py = _load_yaml(p / "profile.yaml")
            row = {"name": p.name, "path": str(p), "description": str(py.get("description") or "") if py else "", "docs": []}
            for filename in ("SOUL.md", "SYSTEM.md", "AGENTS.md", "CLAUDE.md"):
                fp = p / filename
                if fp.exists():
                    row["docs"].append({"name": filename, **_stat(fp)})
            out.append(row)
    return out


def _quality(config: dict[str, Any], home: Path) -> list[dict[str, Any]]:
    def get(path: list[str], default: Any = None) -> Any:
        node: Any = config
        for part in path:
            if not isinstance(node, dict):
                return default
            node = node.get(part)
        return node if node is not None else default

    aux = get(["auxiliary"], {}) if isinstance(get(["auxiliary"], {}), dict) else {}
    mcp = get(["mcp_servers"], {}) if isinstance(get(["mcp_servers"], {}), dict) else {}
    plugins = get(["plugins", "enabled"], [])
    rows = [
        {"label": "Root model", "value": f"{get(['provider'], '')}/{get(['model'], '')}".strip("/"), "detail": "Primary Patricia reasoning model."},
        {"label": "Max turns", "value": str(get(["agent", "max_turns"], "")), "detail": "Upper bound before Patricia stops a tool loop."},
        {"label": "Max tokens", "value": str(get(["max_tokens"], "")), "detail": "Response/context budget configured for the provider."},
        {"label": "Memory", "value": str(get(["memory", "provider"], "local/none")), "detail": "Durable context source affects long-run behavior."},
        {"label": "Enabled plugins", "value": ", ".join(str(p) for p in plugins) if isinstance(plugins, list) else str(plugins), "detail": "Runtime hooks that can rewrite or route messages."},
        {"label": "MCP servers", "value": str(len(mcp)), "detail": ", ".join(sorted(mcp.keys())) if mcp else "No extra MCP servers configured."},
        {"label": "Auxiliary slots", "value": str(len(aux)), "detail": ", ".join(sorted(aux.keys())[:12]) if aux else "No auxiliary model slots configured."},
        {"label": "Hermes home", "value": str(home), "detail": "Source of prompts, skills, memories, sessions, cron, and logs."},
    ]
    return rows


@router.get("/snapshot")
async def snapshot() -> dict[str, Any]:
    home = _home()
    config = _load_yaml(home / "config.yaml")
    sanitized_config = _sanitize(config)
    docs = _collect_docs(home)
    profile_summaries = _collect_profile_summaries(home)
    return {
        "generated_at": int(time.time()),
        "hermes_home": str(home),
        "config_path": str(home / "config.yaml"),
        "config": sanitized_config,
        "documents": docs,
        "profiles": _profile_doc_stats(home),
        "profile_summaries": profile_summaries,
        "skills": _collect_skills(home),
        "toolsets": _collect_toolsets(config),
        "quality": _quality(config, home),
    }
