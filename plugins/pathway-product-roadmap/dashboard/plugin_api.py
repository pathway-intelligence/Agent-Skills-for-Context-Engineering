"""Pathway Product Roadmap dashboard plugin backend.

Mounted by Hermes at /api/plugins/pathway-product-roadmap/.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict

try:
    from fastapi import APIRouter, Query
except Exception:  # pragma: no cover
    class APIRouter:  # type: ignore
        def get(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

    def Query(default: Any = None, **_kwargs: Any) -> Any:  # type: ignore
        return default

router = APIRouter()
PLUGIN_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = PLUGIN_DIR / "roadmap.json"
CONTEXT_FILE = PLUGIN_DIR / "CONTEXT.md"
GENERATOR = PLUGIN_DIR / "scripts" / "generate_roadmap.py"
CACHE_TTL_SECONDS = 60
_CACHE: Dict[str, Any] = {"expires_at": 0, "payload": None}


def _empty_payload(error: str | None = None) -> Dict[str, Any]:
    return {
        "ok": False if error else True,
        "error": error,
        "generated_at": None,
        "summary": {"docs": 0, "prs": 0, "repos": 0},
        "roadmap": {
            "id": "pathway",
            "title": "Pathway System",
            "summary": "No roadmap snapshot generated yet.",
            "children": [],
            "prs": [],
            "docs": [],
        },
        "context_path": str(CONTEXT_FILE),
        "data_path": str(DATA_FILE),
    }


def _read_data() -> Dict[str, Any]:
    if not DATA_FILE.exists():
        return _empty_payload("roadmap.json has not been generated yet")
    try:
        payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        return _empty_payload(f"Could not read roadmap.json: {exc}")
    payload.setdefault("ok", True)
    payload.setdefault("context_path", str(CONTEXT_FILE))
    payload.setdefault("data_path", str(DATA_FILE))
    return payload


def _run_generator() -> Dict[str, Any]:
    if not GENERATOR.exists():
        return _empty_payload(f"Missing generator: {GENERATOR}")
    try:
        proc = subprocess.run(
            ["python3", str(GENERATOR), "--quiet"],
            cwd=str(PLUGIN_DIR),
            text=True,
            capture_output=True,
            timeout=180,
            check=False,
        )
    except Exception as exc:
        stale = _read_data()
        stale["ok"] = False
        stale["error"] = f"Generator failed to start: {exc}"
        return stale
    if proc.returncode != 0:
        stale = _read_data()
        stale["ok"] = False
        detail = (proc.stderr or proc.stdout or "unknown generator error").strip()
        stale["error"] = detail[:1200]
        return stale
    return _read_data()


@router.get("/roadmap")
def get_roadmap(refresh: bool = Query(False, description="Regenerate from local docs and active PRs")) -> Dict[str, Any]:
    now = time.time()
    if refresh:
        payload = _run_generator()
        _CACHE["payload"] = payload
        _CACHE["expires_at"] = now + CACHE_TTL_SECONDS
        payload = dict(payload)
        payload["cache"] = {"status": "refresh", "expires_at": int(_CACHE["expires_at"])}
        return payload
    if _CACHE.get("payload") and float(_CACHE.get("expires_at") or 0) > now:
        payload = dict(_CACHE["payload"])
        payload["cache"] = {"status": "hit", "expires_at": int(_CACHE["expires_at"])}
        return payload
    payload = _read_data()
    _CACHE["payload"] = payload
    _CACHE["expires_at"] = now + CACHE_TTL_SECONDS
    payload = dict(payload)
    payload["cache"] = {"status": "file", "expires_at": int(_CACHE["expires_at"])}
    return payload


@router.get("/context")
def get_context() -> Dict[str, Any]:
    text = ""
    if CONTEXT_FILE.exists():
        try:
            text = CONTEXT_FILE.read_text(encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "error": str(exc), "path": str(CONTEXT_FILE), "content": ""}
    return {"ok": True, "path": str(CONTEXT_FILE), "content": text}
