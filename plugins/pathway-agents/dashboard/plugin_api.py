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
from typing import Any, Dict, List, Optional

try:
    from fastapi import APIRouter
except Exception:  # pragma: no cover - lets import smoke tests run without FastAPI
    class APIRouter:  # type: ignore
        def get(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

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
        "dashboard_url": "http://127.0.0.1:9120",
        "health_url": "http://127.0.0.1:9120/api/health",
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
