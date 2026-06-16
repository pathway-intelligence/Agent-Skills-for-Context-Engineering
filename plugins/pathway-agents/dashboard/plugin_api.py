"""Pathway Agents dashboard plugin backend.

Mounted by Hermes at /api/plugins/pathway-agents/.
"""
from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

try:
    from fastapi import APIRouter, Request
except Exception:  # pragma: no cover - lets import smoke tests run without FastAPI
    class APIRouter:  # type: ignore
        def get(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

    class Request:  # type: ignore
        headers: Dict[str, str] = {}

router = APIRouter()

DEFAULT_AGENTS: List[Dict[str, Any]] = [
    {
        "id": "local-hermes",
        "name": "Local Hermes",
        "subtitle": "This machine's Hermes dashboard",
        "kind": "Hermes dashboard",
        "env": "local",
        "dashboard_url": "http://127.0.0.1:9119",
        "health_url": "http://127.0.0.1:9119/api/health",
        "accent": "#38bdf8",
        "tags": [
            "local",
            "control room",
            "dashboard"
        ]
    },
    {
        "id": "patrick",
        "name": "Patrick",
        "subtitle": "Pathway coding orchestrator / Patapop fleet",
        "kind": "Hermes dashboard",
        "env": "prod",
        "dashboard_url": "https://hermes-patrick.exe.xyz/dashboard",
        "health_url": "https://hermes-patrick.exe.xyz/dashboard",
        "remote_dashboard": "hermes-patrick.exe.xyz:9119",
        "tunnel_command": "ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -N -L 127.0.0.1:9120:127.0.0.1:9119 exedev@hermes-patrick.exe.xyz",
        "accent": "#fb923c",
        "tags": [
            "orchestrator",
            "remote tunnel",
            "dashboard"
        ]
    },
    {
        "id": "patricia",
        "name": "Patricia",
        "subtitle": "Recruiting CRM / challenge brain",
        "kind": "Hermes dashboard",
        "env": "prod",
        "dashboard_url": "http://127.0.0.1:9121",
        "health_url": "http://127.0.0.1:9121/api/health",
        "remote_dashboard": "patricia.exe.xyz:9119",
        "tunnel_command": "ssh -i ~/.ssh/id_exe -o IdentitiesOnly=yes -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -N -L 127.0.0.1:9121:127.0.0.1:9119 exedev@patricia.exe.xyz",
        "accent": "#a78bfa",
        "tags": [
            "crm",
            "remote tunnel",
            "dashboard"
        ]
    },
    {
        "id": "patty-erose",
        "name": "Patty E+Rose",
        "subtitle": "Restaurant ops agent VM / web Smart Mode target",
        "kind": "Business agent",
        "env": "prod",
        "dashboard_url": "",
        "health_url": "https://hermes-patty-erose.exe.xyz/health",
        "service_url": "https://hermes-patty-erose.exe.xyz",
        "accent": "#f472b6",
        "tags": [
            "business",
            "exe.dev",
            "service"
        ]
    },
    {
        "id": "patty-elt",
        "name": "Patty ELT",
        "subtitle": "Primary Render Patty Hermes service from June plan",
        "kind": "Business agent",
        "env": "prod",
        "dashboard_url": "",
        "health_url": "",
        "render_service": "patty-hermes-ELT",
        "render_service_id": "srv-d8f0srp9rddc73c62ovg",
        "accent": "#34d399",
        "tags": [
            "business",
            "render",
            "needs URL"
        ]
    },
    {
        "id": "patty-ggiata",
        "name": "Patty Ggiata",
        "subtitle": "Render Patty Hermes service from June plan",
        "kind": "Business agent",
        "env": "prod",
        "dashboard_url": "",
        "health_url": "",
        "render_service": "patty-hermes-ggiata",
        "render_service_id": "srv-d8g41ndckfvc73e2jtng",
        "accent": "#fbbf24",
        "tags": [
            "business",
            "render",
            "needs URL"
        ]
    }
]

def _plugin_agents_file() -> Path:
    return Path(__file__).resolve().parents[1] / "agents.json"


def _coerce_agents(value: Any) -> Optional[List[Dict[str, Any]]]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except Exception:
            return None
    if isinstance(value, list):
        cleaned = [a for a in value if isinstance(a, dict) and a.get("name")]
        return cleaned or None
    return None


def _load_file_agents() -> Optional[List[Dict[str, Any]]]:
    path = _plugin_agents_file()
    if not path.exists():
        return None
    try:
        return _coerce_agents(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return None


def _load_config_agents() -> Optional[List[Dict[str, Any]]]:
    try:
        from hermes_cli.config import cfg_get, load_config_readonly

        cfg = load_config_readonly()
        agents = cfg_get(cfg, "pathway_agents", "agents", default=None)
        return _coerce_agents(agents)
    except Exception:
        return None


def _tcp_open(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _probe_url(url: str, timeout: float = 1.6) -> Dict[str, Any]:
    if not url:
        return {"status": "unconfigured", "ok": False, "detail": "No health URL configured"}
    started = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "Hermes-Pathway-Agents/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed = round((time.monotonic() - started) * 1000)
            code = int(getattr(resp, "status", 0) or 0)
            ok = 200 <= code < 500  # auth-gated dashboards can still prove the service is alive.
            status = "online" if ok else "degraded"
            return {"status": status, "ok": ok, "code": code, "latency_ms": elapsed, "detail": f"HTTP {code}"}
    except urllib.error.HTTPError as exc:
        elapsed = round((time.monotonic() - started) * 1000)
        code = int(exc.code)
        ok = 200 <= code < 500
        return {"status": "online" if ok else "degraded", "ok": ok, "code": code, "latency_ms": elapsed, "detail": f"HTTP {code}"}
    except Exception as exc:
        elapsed = round((time.monotonic() - started) * 1000)
        return {"status": "offline", "ok": False, "latency_ms": elapsed, "detail": str(exc)[:180]}


def _probe_agent(agent: Dict[str, Any]) -> Dict[str, Any]:
    health_url = str(agent.get("health_url") or "").strip()
    dashboard_url = str(agent.get("dashboard_url") or "").strip()
    probe_url = health_url or dashboard_url
    result = _probe_url(probe_url)
    row = dict(agent)
    row["dashboard_url"] = dashboard_url
    row["health_url"] = health_url
    row["status"] = result["status"]
    row["ok"] = result["ok"]
    row["probe"] = result
    row["checked_at"] = int(time.time())
    return row


def _forward_headers(request: Optional[Request]) -> Dict[str, str]:
    headers = {"User-Agent": "Hermes-Pathway-Agents/0.1"}
    if request is None:
        return headers
    for source, target in (
        ("x-hermes-session-token", "X-Hermes-Session-Token"),
        ("authorization", "Authorization"),
        ("cookie", "Cookie"),
    ):
        value = request.headers.get(source)
        if value:
            headers[target] = value
    return headers


def _agent_base_url(agent: Dict[str, Any]) -> str:
    return str(agent.get("dashboard_url") or agent.get("service_url") or "").strip().rstrip("/")


def _fetch_json(url: str, headers: Dict[str, str], timeout: float = 3.5) -> Tuple[Optional[Any], Optional[str]]:
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(2_000_000)
            return json.loads(body.decode("utf-8")), None
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code} from {url}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {str(exc)[:220]}"


def _normalize_skill_item(item: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(item, dict):
        return None
    name = item.get("name") or item.get("title") or item.get("id")
    if not name:
        return None
    return {
        "name": str(name),
        "description": item.get("description") or item.get("summary") or item.get("path") or "",
        "category": item.get("category") or item.get("source") or "",
        "path": item.get("path") or item.get("skill_dir") or "",
        "enabled": item.get("enabled", True),
    }


def _normalize_toolset_item(item: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(item, dict):
        return None
    name = item.get("name") or item.get("label")
    if not name:
        return None
    tools = item.get("tools") if isinstance(item.get("tools"), list) else []
    return {
        "name": str(item.get("name") or name),
        "label": item.get("label") or item.get("name") or "Unnamed toolset",
        "description": item.get("description") or "",
        "enabled": bool(item.get("enabled")),
        "configured": bool(item.get("configured")),
        "tools": [str(t) for t in tools],
    }


def _find_agent(agent_id: str) -> Optional[Dict[str, Any]]:
    agents = _load_file_agents() or _load_config_agents() or DEFAULT_AGENTS
    for agent in agents:
        if str(agent.get("id") or agent.get("name")) == agent_id:
            return dict(agent)
    return None


def _is_same_local_dashboard(base_url: str) -> bool:
    try:
        parsed = urlparse(base_url)
        return parsed.hostname in {"127.0.0.1", "localhost"} and (parsed.port or 80) == 9119
    except Exception:
        return False


def _local_skills_and_toolsets() -> Tuple[List[Dict[str, Any]], Optional[str], List[Dict[str, Any]], Optional[str]]:
    skills_error = None
    toolsets_error = None
    skills: List[Dict[str, Any]] = []
    toolsets: List[Dict[str, Any]] = []

    try:
        from tools.skills_tool import _find_all_skills
        from hermes_cli.config import load_config
        from hermes_cli.skills_config import get_disabled_skills

        config = load_config()
        disabled = get_disabled_skills(config)
        for skill in _find_all_skills(skip_disabled=True):
            item = dict(skill)
            item["enabled"] = item.get("name") not in disabled
            normalized = _normalize_skill_item(item)
            if normalized:
                skills.append(normalized)
    except Exception as exc:
        skills_error = f"Local skills introspection failed: {type(exc).__name__}: {str(exc)[:180]}"

    try:
        from hermes_cli.config import load_config
        from hermes_cli.tools_config import (
            _get_effective_configurable_toolsets,
            _get_platform_tools,
            _toolset_has_keys,
            gui_toolset_label,
        )
        from toolsets import resolve_toolset

        config = load_config()
        enabled_toolsets = _get_platform_tools(
            config,
            "cli",
            include_default_mcp_servers=False,
        )
        for name, label, desc in _get_effective_configurable_toolsets():
            try:
                tools = sorted(set(resolve_toolset(name)))
            except Exception:
                tools = []
            normalized = _normalize_toolset_item({
                "name": name,
                "label": gui_toolset_label(label),
                "description": desc,
                "enabled": name in enabled_toolsets,
                "configured": _toolset_has_keys(name, config),
                "tools": tools,
            })
            if normalized:
                toolsets.append(normalized)
    except Exception as exc:
        toolsets_error = f"Local toolset introspection failed: {type(exc).__name__}: {str(exc)[:180]}"

    return skills, skills_error, toolsets, toolsets_error


@router.get("/agents")
def get_agents() -> Dict[str, Any]:
    agents = _load_file_agents() or _load_config_agents() or DEFAULT_AGENTS
    probed = [_probe_agent(a) for a in agents]
    online = sum(1 for a in probed if a.get("status") == "online")
    configured = sum(1 for a in probed if a.get("dashboard_url") or a.get("health_url"))
    return {
        "ok": True,
        "checked_at": int(time.time()),
        "summary": {
            "total": len(probed),
            "configured": configured,
            "online": online,
            "offline": sum(1 for a in probed if a.get("status") == "offline"),
            "unconfigured": sum(1 for a in probed if a.get("status") == "unconfigured"),
        },
        "agents": probed,
    }


@router.get("/agents/{agent_id}/capabilities")
def get_agent_capabilities(agent_id: str, request: Request) -> Dict[str, Any]:
    agent = _find_agent(agent_id)
    if not agent:
        return {
            "ok": False,
            "agent_id": agent_id,
            "error": "Unknown agent",
            "skills": {"items": [], "count": 0, "error": "Unknown agent"},
            "toolsets": {"items": [], "count": 0, "enabled_count": 0, "tool_count": 0, "error": "Unknown agent"},
        }

    base_url = _agent_base_url(agent)
    headers = _forward_headers(request)
    if not base_url:
        message = "No dashboard_url or service_url configured for this agent"
        return {
            "ok": False,
            "agent": agent,
            "base_url": "",
            "checked_at": int(time.time()),
            "skills": {"items": [], "count": 0, "error": message},
            "toolsets": {"items": [], "count": 0, "enabled_count": 0, "tool_count": 0, "error": message},
        }

    if _is_same_local_dashboard(base_url):
        skill_items, skills_error, toolset_items, toolsets_error = _local_skills_and_toolsets()
    else:
        skills_payload, skills_error = _fetch_json(urljoin(base_url + "/", "api/skills"), headers)
        toolsets_payload, toolsets_error = _fetch_json(urljoin(base_url + "/", "api/tools/toolsets"), headers)

        raw_skills = skills_payload if isinstance(skills_payload, list) else []
        skill_items = [item for item in (_normalize_skill_item(s) for s in raw_skills) if item]
        raw_toolsets = toolsets_payload if isinstance(toolsets_payload, list) else []
        toolset_items = [item for item in (_normalize_toolset_item(t) for t in raw_toolsets) if item]
    enabled_toolsets = [t for t in toolset_items if t.get("enabled")]

    return {
        "ok": not (skills_error and toolsets_error),
        "agent": agent,
        "base_url": base_url,
        "checked_at": int(time.time()),
        "skills": {
            "items": skill_items,
            "count": len(skill_items),
            "error": skills_error,
        },
        "toolsets": {
            "items": toolset_items,
            "count": len(toolset_items),
            "enabled_count": len(enabled_toolsets),
            "tool_count": sum(len(t.get("tools") or []) for t in enabled_toolsets),
            "error": toolsets_error,
        },
    }
