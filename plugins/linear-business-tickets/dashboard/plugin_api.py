"""Linear business tickets dashboard plugin backend.

Mounted by Hermes at /api/plugins/linear-business-tickets/.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from fastapi import APIRouter, Body, Query
except Exception:  # pragma: no cover - lets import smoke tests run without FastAPI
    class APIRouter:  # type: ignore
        def get(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

        def patch(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

    def Query(default: Any = None, **_kwargs: Any) -> Any:  # type: ignore
        return default

    def Body(default: Any = None, **_kwargs: Any) -> Any:  # type: ignore
        return default

router = APIRouter()

LINEAR_GRAPHQL_URL = "https://api.linear.app/graphql"
CACHE_TTL_SECONDS = 60
ACTIVE_STATE_TYPES = {"backlog", "unstarted", "started"}
INTERNAL_TEAM_NAMES = {"Pathway AI"}
STATE_ORDER = {
    "In Review": 0,
    "In Progress": 1,
    "Todo": 2,
    "Backlog": 3,
}
STATE_TYPE_ORDER = {
    "started": 0,
    "unstarted": 2,
    "backlog": 3,
}
PRIORITY_ORDER = {
    1: 0,  # Urgent
    2: 1,  # High
    3: 2,  # Medium
    4: 3,  # Low
    0: 4,  # No priority
    None: 4,
}
PRIORITY_LABELS = {
    1: "Urgent",
    2: "High",
    3: "Medium",
    4: "Low",
    0: "None",
    None: "None",
}

_CACHE: Dict[str, Any] = {
    "expires_at": 0,
    "payload": None,
}


def _hermes_env_path() -> Path:
    try:
        from hermes_constants import get_hermes_home

        return Path(get_hermes_home()) / ".env"
    except Exception:
        return Path.home() / ".hermes" / ".env"


def _linear_api_key() -> Optional[str]:
    token = os.getenv("LINEAR_API_KEY")
    if token:
        return token.strip()
    env_path = _hermes_env_path()
    if not env_path.exists():
        return None
    try:
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == "LINEAR_API_KEY":
                return value.strip().strip('"').strip("'") or None
    except Exception:
        return None
    return None


def _gql(query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    token = _linear_api_key()
    if not token:
        raise RuntimeError("LINEAR_API_KEY is not configured in the Hermes environment")
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        LINEAR_GRAPHQL_URL,
        data=body,
        headers={
            "Authorization": token,
            "Content-Type": "application/json",
            "User-Agent": "Hermes-Linear-Business-Tickets/0.2",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Linear API HTTP {exc.code}: {detail}") from exc
    if payload.get("errors"):
        message = "; ".join(str(err.get("message", err)) for err in payload["errors"])
        raise RuntimeError(f"Linear GraphQL error: {message}")
    return payload.get("data") or {}


def _stable_color(identity: str) -> str:
    palette = [
        "#f97316", "#22c55e", "#38bdf8", "#a78bfa", "#f472b6",
        "#facc15", "#14b8a6", "#fb7185", "#818cf8", "#84cc16",
        "#06b6d4", "#e879f9", "#f59e0b", "#10b981", "#60a5fa",
    ]
    digest = hashlib.sha256(identity.encode("utf-8", errors="ignore")).hexdigest()
    return palette[int(digest[:8], 16) % len(palette)]


def _initials(name: str) -> str:
    parts = [p for p in name.replace("@", " ").replace(".", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _normalize_assignee(value: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not value:
        return {
            "id": "unassigned",
            "name": "Unassigned",
            "displayName": "Unassigned",
            "avatarUrl": None,
            "initials": "—",
            "color": "#64748b",
            "unassigned": True,
        }
    display = value.get("displayName") or value.get("name") or "Unknown"
    identity = value.get("id") or display
    return {
        "id": identity,
        "name": value.get("name") or display,
        "displayName": display,
        "avatarUrl": value.get("avatarUrl"),
        "initials": _initials(display),
        "color": _stable_color(str(identity)),
        "unassigned": False,
    }


def _priority_rank(issue: Dict[str, Any]) -> int:
    return PRIORITY_ORDER.get(issue.get("priority"), 4)


def _state_rank(issue: Dict[str, Any]) -> int:
    state = issue.get("state") or {}
    return STATE_ORDER.get(state.get("name"), STATE_TYPE_ORDER.get(state.get("type"), 9))


def _iso_timestamp(iso: Optional[str]) -> float:
    if not iso:
        return 0.0
    try:
        from datetime import datetime

        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def _issue_sort_key(issue: Dict[str, Any]) -> Tuple[int, int, float, str]:
    return (_priority_rank(issue), _state_rank(issue), -_iso_timestamp(issue.get("updatedAt")), issue.get("identifier") or "")


def _normalize_issue(raw: Dict[str, Any]) -> Dict[str, Any]:
    labels = ((raw.get("labels") or {}).get("nodes") or [])
    priority = raw.get("priority")
    project = raw.get("project") or {}
    state = raw.get("state") or {}
    team = raw.get("team") or {}
    return {
        "id": raw.get("id"),
        "identifier": raw.get("identifier"),
        "title": raw.get("title"),
        "description": raw.get("description") or "",
        "url": raw.get("url"),
        "priority": priority,
        "priorityLabel": PRIORITY_LABELS.get(priority, "None"),
        "createdAt": raw.get("createdAt"),
        "updatedAt": raw.get("updatedAt"),
        "dueDate": raw.get("dueDate"),
        "state": {"name": state.get("name"), "type": state.get("type")},
        "assignee": _normalize_assignee(raw.get("assignee")),
        "project": project.get("name"),
        "team": {"id": team.get("id"), "name": team.get("name"), "key": team.get("key")},
        "labels": [{"name": l.get("name"), "color": l.get("color")} for l in labels if l.get("name")],
    }


def _fetch_teams() -> List[Dict[str, Any]]:
    query = """
    query LinearBusinessTicketTeams {
      teams(first: 100) {
        nodes { id name key }
      }
    }
    """
    data = _gql(query)
    teams = (data.get("teams") or {}).get("nodes") or []
    business_teams = [team for team in teams if team.get("name") not in INTERNAL_TEAM_NAMES]
    return sorted(business_teams, key=lambda t: (t.get("name") or "").lower())


def _fetch_team_options(team_id: str) -> Dict[str, Any]:
    query = """
    query LinearBusinessTicketOptions($teamId: String!) {
      team(id: $teamId) {
        id
        name
        key
        states { nodes { id name type position } }
        members { nodes { id name displayName avatarUrl } }
      }
    }
    """
    data = _gql(query, {"teamId": team_id})
    team = data.get("team") or {}
    states = sorted((team.get("states") or {}).get("nodes") or [], key=lambda s: (s.get("position") or 0, s.get("name") or ""))
    members = sorted((team.get("members") or {}).get("nodes") or [], key=lambda u: (u.get("displayName") or u.get("name") or "").lower())
    return {
        "id": team.get("id") or team_id,
        "name": team.get("name"),
        "key": team.get("key"),
        "states": [{"id": s.get("id"), "name": s.get("name"), "type": s.get("type")} for s in states if s.get("id") and s.get("name")],
        "assignees": [_normalize_assignee(u) for u in members if u.get("id")],
    }


def _fetch_team_issues(team_id: str) -> List[Dict[str, Any]]:
    query = """
    query LinearBusinessTicketIssues($teamId: ID!, $after: String) {
      issues(
        first: 100,
        after: $after,
        filter: {
          team: { id: { eq: $teamId } },
          state: { type: { in: ["backlog", "unstarted", "started"] } }
        }
      ) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          identifier
          title
          description
          url
          priority
          createdAt
          updatedAt
          dueDate
          state { name type }
          team { id name key }
          assignee { id name displayName avatarUrl }
          project { name }
          labels { nodes { name color } }
        }
      }
    }
    """
    issues: List[Dict[str, Any]] = []
    after: Optional[str] = None
    while True:
        data = _gql(query, {"teamId": team_id, "after": after})
        page = data.get("issues") or {}
        issues.extend(_normalize_issue(node) for node in page.get("nodes") or [])
        info = page.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            break
        after = info.get("endCursor")
        if not after:
            break
    return sorted(issues, key=_issue_sort_key)


def _state_counts(issues: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"Backlog": 0, "Todo": 0, "In Progress": 0, "In Review": 0}
    for issue in issues:
        name = ((issue.get("state") or {}).get("name") or "").strip()
        counts[name] = counts.get(name, 0) + 1
    return counts


def _issue_is_pending(issue: Dict[str, Any]) -> bool:
    state_type = ((issue.get("state") or {}).get("type") or "").strip().lower()
    return state_type in ACTIVE_STATE_TYPES


def _new_assignee_rollup(assignee: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "assignee": assignee,
        "activeCount": 0,
        "byState": {},
        "byPriority": {},
        "byTeam": {},
    }


def _add_issue_to_assignee_rollup(rollup: Dict[str, Any], team: Dict[str, Any], issue: Dict[str, Any]) -> None:
    rollup["activeCount"] += 1
    state_name = ((issue.get("state") or {}).get("name") or "Unknown").strip() or "Unknown"
    rollup["byState"][state_name] = int(rollup["byState"].get(state_name, 0)) + 1
    priority_label = issue.get("priorityLabel") or "None"
    rollup["byPriority"][priority_label] = int(rollup["byPriority"].get(priority_label, 0)) + 1

    team_id = str(team.get("id") or team.get("name") or "unknown")
    team_rollup = rollup["byTeam"].setdefault(team_id, {
        "id": team.get("id"),
        "name": team.get("name"),
        "key": team.get("key"),
        "internal": False,
        "activeCount": 0,
        "issues": [],
    })
    team_rollup["activeCount"] += 1
    team_rollup["issues"].append(issue)


def _finalize_assignee_rollup(rollup: Dict[str, Any]) -> Dict[str, Any]:
    teams = list((rollup.get("byTeam") or {}).values())
    teams.sort(key=lambda t: (-(t.get("activeCount") or 0), (t.get("name") or "").lower()))
    return {
        "assignee": rollup.get("assignee"),
        "activeCount": rollup.get("activeCount", 0),
        "byState": rollup.get("byState") or {},
        "byPriority": rollup.get("byPriority") or {},
        "teams": teams,
    }


def _fetch_payload() -> Dict[str, Any]:
    started = time.monotonic()
    teams = _fetch_teams()
    cards: List[Dict[str, Any]] = []
    total_active = 0
    assignees: Dict[str, Dict[str, Any]] = {}
    assignee_rollups: Dict[str, Dict[str, Any]] = {}
    categories: Dict[str, int] = {}
    options: Dict[str, Any] = {}

    for team in teams:
        options[str(team["id"])] = _fetch_team_options(team["id"])
        issues = _fetch_team_issues(team["id"])
        total_active += len(issues)
        team_assignees: Dict[str, Dict[str, Any]] = {}
        for issue in issues:
            category = issue.get("project") or "Uncategorized"
            categories[category] = int(categories.get(category, 0)) + 1
            assignee = issue.get("assignee") or {}
            assignee_id = str(assignee.get("id") or "unassigned")
            assignees[assignee_id] = assignee
            team_assignee = team_assignees.setdefault(assignee_id, {
                "assignee": assignee,
                "activeCount": 0,
                "counts": {"Backlog": 0, "Todo": 0, "In Progress": 0, "In Review": 0},
            })
            team_assignee["activeCount"] += 1
            state_name = ((issue.get("state") or {}).get("name") or "Unknown").strip() or "Unknown"
            team_assignee["counts"][state_name] = int(team_assignee["counts"].get(state_name, 0)) + 1

            if _issue_is_pending(issue):
                rollup = assignee_rollups.setdefault(assignee_id, _new_assignee_rollup(assignee))
                _add_issue_to_assignee_rollup(rollup, team, issue)

        team_people = sorted(
            team_assignees.values(),
            key=lambda item: (1 if (item.get("assignee") or {}).get("unassigned") else 0, -(item.get("activeCount") or 0), ((item.get("assignee") or {}).get("displayName") or "").lower()),
        )
        cards.append({
            "id": team.get("id"),
            "name": team.get("name"),
            "key": team.get("key"),
            "internal": False,
            "counts": _state_counts(issues),
            "activeCount": len(issues),
            "assignees": team_people,
            "issues": issues,
        })

    elapsed = round((time.monotonic() - started) * 1000)
    assignee_list = sorted(
        assignees.values(),
        key=lambda assignee: (1 if assignee.get("unassigned") else 0, (assignee.get("displayName") or assignee.get("name") or "").lower()),
    )
    workload = sorted(
        (_finalize_assignee_rollup(rollup) for rollup in assignee_rollups.values()),
        key=lambda item: (1 if (item.get("assignee") or {}).get("unassigned") else 0, -(item.get("activeCount") or 0), ((item.get("assignee") or {}).get("displayName") or "").lower()),
    )
    return {
        "ok": True,
        "checked_at": int(time.time()),
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "latency_ms": elapsed,
        "summary": {
            "teams": len(cards),
            "activeTickets": total_active,
            "assignees": len([a for a in assignees.values() if not a.get("unassigned")]),
            "unassignedTickets": sum(1 for team in cards for issue in team.get("issues", []) if (issue.get("assignee") or {}).get("unassigned")),
        },
        "assignees": assignee_list,
        "workload": workload,
        "categories": [{"name": name, "activeCount": count} for name, count in sorted(categories.items(), key=lambda item: (-item[1], item[0].lower()))],
        "options": options,
        "teams": cards,
    }


def _update_issue(issue_id: str, state_id: Optional[str] = None, assignee_id: Optional[str] = None, unassign: bool = False) -> Dict[str, Any]:
    update: Dict[str, Any] = {}
    if state_id:
        update["stateId"] = state_id
    if unassign:
        update["assigneeId"] = None
    elif assignee_id:
        update["assigneeId"] = assignee_id
    if not update:
        raise RuntimeError("No issue fields supplied")

    query = """
    mutation LinearBusinessTicketUpdate($id: String!, $input: IssueUpdateInput!) {
      issueUpdate(id: $id, input: $input) {
        issue {
          id
          identifier
          title
          description
          url
          priority
          createdAt
          updatedAt
          dueDate
          state { name type }
          team { id name key }
          assignee { id name displayName avatarUrl }
          project { name }
          labels { nodes { name color } }
        }
      }
    }
    """
    data = _gql(query, {"id": issue_id, "input": update})
    issue = ((data.get("issueUpdate") or {}).get("issue") or {})
    _CACHE["expires_at"] = 0
    _CACHE["payload"] = None
    return _normalize_issue(issue)


@router.get("/tickets")
def get_tickets(refresh: bool = Query(False, description="Force refresh from Linear instead of serving cache")) -> Dict[str, Any]:
    now = time.time()
    if not refresh and _CACHE.get("payload") and float(_CACHE.get("expires_at") or 0) > now:
        payload = dict(_CACHE["payload"])
        payload["cache"] = {"status": "hit", "expires_at": int(_CACHE["expires_at"])}
        return payload
    try:
        payload = _fetch_payload()
    except Exception as exc:
        stale = _CACHE.get("payload")
        if stale:
            payload = dict(stale)
            payload["ok"] = False
            payload["error"] = str(exc)[:500]
            payload["cache"] = {"status": "stale", "expires_at": int(_CACHE.get("expires_at") or 0)}
            return payload
        return {
            "ok": False,
            "error": str(exc)[:500],
            "checked_at": int(time.time()),
            "cache": {"status": "miss"},
            "summary": {"teams": 0, "activeTickets": 0, "assignees": 0, "unassignedTickets": 0},
            "assignees": [],
            "workload": [],
            "categories": [],
            "options": {},
            "teams": [],
        }
    _CACHE["payload"] = payload
    _CACHE["expires_at"] = now + CACHE_TTL_SECONDS
    payload = dict(payload)
    payload["cache"] = {"status": "refresh", "expires_at": int(_CACHE["expires_at"])}
    return payload


@router.patch("/issue/{issue_id}")
def patch_issue(issue_id: str, body: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    try:
        state_id = str(body.get("stateId") or "").strip() or None
        assignee_supplied = "assigneeId" in body
        assignee_raw = body.get("assigneeId")
        unassign = assignee_supplied and assignee_raw in (None, "", "unassigned")
        assignee_id = None if unassign else (str(assignee_raw or "").strip() or None)
        return {"ok": True, "issue": _update_issue(issue_id, state_id=state_id, assignee_id=assignee_id, unassign=unassign)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:500]}
