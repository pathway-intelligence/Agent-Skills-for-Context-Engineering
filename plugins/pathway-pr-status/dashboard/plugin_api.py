"""Pathway PR status dashboard plugin backend.

Mounted by Hermes at /api/plugins/pathway-pr-status/.
Uses gh + git only: configured repos are read from ../repos.json, open PRs are
fetched with `gh pr list`, and local-vs-Patrick classification is deterministic.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from fastapi import APIRouter
except Exception:  # pragma: no cover - lets import smoke tests run without FastAPI
    class APIRouter:  # type: ignore
        def get(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

router = APIRouter()

GH_FIELDS = (
    "number,title,author,headRefName,baseRefName,updatedAt,createdAt,url,"
    "isDraft,reviewDecision,mergeStateStatus,statusCheckRollup"
)
DEFAULT_CONFIG: Dict[str, Any] = {
    "org_root": "/Users/akash/Desktop/pathway",
    "repos": [],
    "patrick_logins": ["app/patrick-hermes-bot", "patrick-hermes-bot"],
    "patrick_branch_prefixes": ["patrick/", "patapop/"],
    "local_logins": [],
}
CACHE_TTL_SECONDS = 60 * 60
FORCE_REFRESH_COOLDOWN_SECONDS = 120
_CACHE: Dict[str, Any] = {"payload": None, "fetched_at": 0, "attempted_at": 0}


def _config_file() -> Path:
    return Path(__file__).resolve().parents[1] / "repos.json"


def _load_config() -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    path = _config_file()
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    if not cfg.get("repos"):
        cfg["repos"] = _discover_repos(Path(str(cfg.get("org_root") or ".")))
    return cfg


def _run_once(cmd: List[str], cwd: Optional[Path] = None, timeout: float = 8.0, env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
        env=env,
    )


def _run(cmd: List[str], cwd: Optional[Path] = None, timeout: float = 8.0) -> subprocess.CompletedProcess[str]:
    cp = _run_once(cmd, cwd=cwd, timeout=timeout)
    if cmd and cmd[0] == "gh" and cp.returncode != 0 and "401" in ((cp.stderr or "") + (cp.stdout or "")):
        env = os.environ.copy()
        # If Hermes inherited a stale token env var, gh prefers it over a good keyring
        # login. Retry with env tokens stripped before declaring GitHub auth broken.
        env.pop("GITHUB_TOKEN", None)
        env.pop("GH_TOKEN", None)
        retry = _run_once(cmd, cwd=cwd, timeout=timeout, env=env)
        if retry.returncode == 0:
            return retry
    return cp


def _repo_from_remote(remote: str) -> str:
    value = re.sub(r".*github\.com[:/]", "", remote.strip())
    return re.sub(r"\.git$", "", value)


def _discover_repos(root: Path) -> List[Dict[str, str]]:
    repos: List[Dict[str, str]] = []
    if not root.exists():
        return repos
    for git_dir in sorted(root.glob("*/.git")):
        repo_path = git_dir.parent
        cp = _run(["git", "remote", "get-url", "origin"], cwd=repo_path, timeout=3)
        if cp.returncode != 0 or not cp.stdout.strip():
            continue
        repo = _repo_from_remote(cp.stdout)
        if "/" in repo:
            repos.append({"name": repo_path.name, "path": str(repo_path), "repo": repo})
    return repos


def _current_gh_login() -> Optional[str]:
    cp = _run(["gh", "api", "user", "--jq", ".login"], timeout=6)
    if cp.returncode == 0 and cp.stdout.strip():
        return cp.stdout.strip()
    return None


def _fetch_repo_prs(repo_info: Dict[str, Any]) -> Dict[str, Any]:
    repo = str(repo_info.get("repo") or "").strip()
    path = Path(str(repo_info.get("path") or "")) if repo_info.get("path") else None
    if not repo and path and path.exists():
        cp = _run(["git", "remote", "get-url", "origin"], cwd=path, timeout=3)
        if cp.returncode == 0:
            repo = _repo_from_remote(cp.stdout)
    name = str(repo_info.get("name") or (repo.split("/")[-1] if repo else "unknown"))
    if not repo:
        return {"name": name, "repo": repo, "ok": False, "error": "No GitHub repo configured", "prs": []}

    cp = _run(["gh", "-R", repo, "pr", "list", "--state", "open", "--limit", "50", "--json", GH_FIELDS], timeout=18)
    if cp.returncode != 0:
        return {"name": name, "repo": repo, "ok": False, "error": (cp.stderr or cp.stdout).strip()[:500], "prs": []}
    try:
        prs = json.loads(cp.stdout or "[]")
        if not isinstance(prs, list):
            prs = []
    except Exception as exc:
        return {"name": name, "repo": repo, "ok": False, "error": f"Invalid gh JSON: {exc}", "prs": []}
    return {"name": name, "repo": repo, "ok": True, "error": "", "prs": prs}


def _checks_summary(pr: Dict[str, Any]) -> Dict[str, int]:
    counts = {"success": 0, "failure": 0, "pending": 0, "cancelled": 0, "other": 0}
    for item in pr.get("statusCheckRollup") or []:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status") or "").upper()
        conclusion = str(item.get("conclusion") or "").upper()
        if conclusion in {"SUCCESS", "NEUTRAL", "SKIPPED"}:
            counts["success"] += 1
        elif conclusion in {"FAILURE", "TIMED_OUT", "ACTION_REQUIRED"}:
            counts["failure"] += 1
        elif conclusion == "CANCELLED":
            counts["cancelled"] += 1
        elif status and status != "COMPLETED":
            counts["pending"] += 1
        else:
            counts["other"] += 1
    return counts


def _classify(pr: Dict[str, Any], cfg: Dict[str, Any], local_login: Optional[str]) -> str:
    author = ((pr.get("author") or {}).get("login") or "").lower()
    head = str(pr.get("headRefName") or "").lower()
    title = str(pr.get("title") or "").lower()
    patrick_logins = {str(x).lower() for x in cfg.get("patrick_logins") or []}
    patrick_prefixes = [str(x).lower() for x in cfg.get("patrick_branch_prefixes") or []]
    local_logins = {str(x).lower() for x in cfg.get("local_logins") or []}
    if local_login:
        local_logins.add(local_login.lower())

    if author in patrick_logins or any(head.startswith(prefix) for prefix in patrick_prefixes):
        return "patrick"
    if author in local_logins:
        return "local"
    return "other"


def _fetch_pr_comments(repo: str, number: Any) -> List[str]:
    if not repo or not number:
        return []
    cp = _run(["gh", "-R", repo, "pr", "view", str(number), "--json", "comments,reviews"], timeout=10)
    if cp.returncode != 0:
        return []
    try:
        data = json.loads(cp.stdout or "{}")
    except Exception:
        return []
    bodies: List[str] = []
    for key in ("comments", "reviews"):
        for item in data.get(key) or []:
            if isinstance(item, dict) and item.get("body"):
                bodies.append(str(item.get("body")))
    return bodies


def _actual_vercel_links_from_comments(repo: str, pr: Dict[str, Any]) -> Dict[str, str]:
    links: Dict[str, str] = {}
    bodies = _fetch_pr_comments(repo, pr.get("number"))
    if not bodies:
        return links
    text = "\n".join(bodies)
    urls = re.findall(r"https://[^\s)\]\\\"'>]+", text)
    for url in urls:
        clean = url.rstrip(".,;:")
        if ".vercel.app" not in clean:
            continue
        # Ignore Vercel Live feedback wrappers; keep the direct app host.
        if "vercel.live" in clean:
            continue
        lower = clean.lower()
        if "staging" in lower:
            links.setdefault("staging", clean)
        else:
            links.setdefault("web", clean)
    return links


def _deployment_links(pr: Dict[str, Any], repo: str) -> Dict[str, str]:
    """Extract actual Vercel app URLs, falling back to Vercel dashboard URLs."""
    dashboard_links: Dict[str, str] = {}
    for item in pr.get("statusCheckRollup") or []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("context") or item.get("name") or "").lower()
        url = str(item.get("targetUrl") or item.get("detailsUrl") or "").strip()
        if not url or "vercel.com" not in url:
            continue
        if "pathway-web-staging" in label or "staging" in label:
            dashboard_links.setdefault("staging", url)
        elif "pathway-web" in label or "vercel" in label:
            # Prefer the project deployment status over generic Vercel helper checks.
            if "github" not in url:
                dashboard_links.setdefault("web", url)

    actual_links = _actual_vercel_links_from_comments(repo, pr) if dashboard_links else {}
    return {**dashboard_links, **actual_links}


def _normalize_pr(pr: Dict[str, Any], repo_name: str, repo: str, category: str) -> Dict[str, Any]:
    checks = _checks_summary(pr)
    return {
        "repo_name": repo_name,
        "repo": repo,
        "category": category,
        "number": pr.get("number"),
        "title": pr.get("title") or "Untitled PR",
        "author": (pr.get("author") or {}).get("login") or "unknown",
        "head": pr.get("headRefName") or "",
        "base": pr.get("baseRefName") or "",
        "url": pr.get("url") or "",
        "updatedAt": pr.get("updatedAt") or "",
        "createdAt": pr.get("createdAt") or "",
        "isDraft": bool(pr.get("isDraft")),
        "reviewDecision": pr.get("reviewDecision") or "",
        "mergeStateStatus": pr.get("mergeStateStatus") or "",
        "deployment_links": _deployment_links(pr, repo),
        "checks": checks,
    }


def _stack_groups(prs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Group open PRs into waterfall chains when one PR targets another PR's head branch."""
    by_head = {str(pr.get("head") or ""): pr for pr in prs if pr.get("head")}
    children_by_base: Dict[str, List[Dict[str, Any]]] = {}
    for pr in prs:
        base = str(pr.get("base") or "")
        if base:
            children_by_base.setdefault(base, []).append(pr)
    for children in children_by_base.values():
        children.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)

    visited: set[str] = set()
    chains: List[List[Dict[str, Any]]] = []

    def visit(pr: Dict[str, Any], depth: int, chain: List[Dict[str, Any]]) -> None:
        head = str(pr.get("head") or "")
        if not head or head in visited:
            return
        visited.add(head)
        node = dict(pr)
        node["stack_depth"] = depth
        node["stack_parent"] = pr.get("base") if pr.get("base") in by_head else ""
        chain.append(node)
        for child in children_by_base.get(head, []):
            visit(child, depth + 1, chain)

    roots = [pr for pr in prs if str(pr.get("base") or "") not in by_head]
    roots.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)
    for root in roots:
        chain: List[Dict[str, Any]] = []
        visit(root, 0, chain)
        if chain:
            chains.append(chain)

    # Cycles or unusual GitHub data should not disappear from the board.
    for pr in prs:
        head = str(pr.get("head") or "")
        if head and head not in visited:
            chain = []
            visit(pr, 0, chain)
            if chain:
                chains.append(chain)

    stacks = []
    singles = []
    for idx, chain in enumerate(chains, start=1):
        is_stacked = len(chain) > 1
        if is_stacked:
            stacks.append({
                "id": f"stack-{idx}",
                "base": chain[0].get("base") or "",
                "depth": max(int(node.get("stack_depth") or 0) for node in chain),
                "prs": chain,
            })
        else:
            singles.extend(chain)
    return {"stacks": stacks, "singles": singles, "stack_count": len(stacks)}


def _build_prs_payload() -> Dict[str, Any]:
    cfg = _load_config()
    local_login = _current_gh_login()
    seen_repos: set[str] = set()
    repo_results: List[Dict[str, Any]] = []
    repo_groups: List[Dict[str, Any]] = []
    categories: Dict[str, List[Dict[str, Any]]] = {"local": [], "patrick": [], "other": []}

    for repo_info in cfg.get("repos") or []:
        result = _fetch_repo_prs(repo_info)
        repo = result.get("repo") or ""
        if repo in seen_repos:
            continue
        seen_repos.add(repo)
        repo_summary = {k: result.get(k) for k in ("name", "repo", "ok", "error")}
        repo_results.append(repo_summary)
        group_prs: List[Dict[str, Any]] = []
        group_other_count = 0
        for pr in result.get("prs") or []:
            category = _classify(pr, cfg, local_login)
            normalized = _normalize_pr(pr, result["name"], result["repo"], category)
            categories.setdefault(category, []).append(normalized)
            if category in {"local", "patrick"}:
                group_prs.append(normalized)
            else:
                group_other_count += 1
        group_prs.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)
        stacks = _stack_groups(group_prs)
        repo_groups.append({
            **repo_summary,
            "prs": group_prs,
            "stacks": stacks["stacks"],
            "singles": stacks["singles"],
            "stack_count": stacks["stack_count"],
            "other": group_other_count,
            "count": len(group_prs),
        })

    for items in categories.values():
        items.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)
    repo_groups.sort(key=lambda x: (0 if x.get("count") else 1, str(x.get("name") or x.get("repo") or "")))

    summary = {
        "local": len(categories.get("local", [])),
        "patrick": len(categories.get("patrick", [])),
        "other": len(categories.get("other", [])),
        "repos": len(repo_results),
        "errors": sum(1 for r in repo_results if not r.get("ok")),
    }
    return {
        "ok": summary["errors"] == 0,
        "checked_at": int(time.time()),
        "local_login": local_login,
        "summary": summary,
        "repos": repo_results,
        "repo_groups": repo_groups,
        "categories": categories,
    }


@router.get("/prs")
def get_prs(refresh: bool = False) -> Dict[str, Any]:
    now = int(time.time())
    cached = _CACHE.get("payload")
    fetched_at = int(_CACHE.get("fetched_at") or 0)
    attempted_at = int(_CACHE.get("attempted_at") or 0)
    cache_age = now - fetched_at if cached and fetched_at else None

    use_cache = bool(cached) and not refresh and cache_age is not None and cache_age < CACHE_TTL_SECONDS
    if use_cache:
        payload = dict(cached)
        payload.update({"from_cache": True, "cache_age_seconds": cache_age, "refresh_cooldown_seconds": 0})
        return payload

    if refresh and cached and attempted_at and now - attempted_at < FORCE_REFRESH_COOLDOWN_SECONDS:
        payload = dict(cached)
        payload.update({
            "from_cache": True,
            "cache_age_seconds": cache_age,
            "refresh_cooldown_seconds": FORCE_REFRESH_COOLDOWN_SECONDS - (now - attempted_at),
        })
        return payload

    _CACHE["attempted_at"] = now
    payload = _build_prs_payload()
    if payload.get("ok") or not cached:
        _CACHE["payload"] = payload
        _CACHE["fetched_at"] = int(payload.get("checked_at") or now)
        payload = dict(payload)
        payload.update({"from_cache": False, "cache_age_seconds": 0, "refresh_cooldown_seconds": 0})
        return payload

    # If GitHub is rate-limited or auth breaks, keep the last good board instead of
    # replacing the dashboard with an empty error buffet.
    stale = dict(cached)
    stale.update({
        "ok": False,
        "from_cache": True,
        "cache_age_seconds": cache_age,
        "refresh_cooldown_seconds": 0,
        "stale_error": payload.get("repos") or payload.get("summary") or "Refresh failed",
    })
    return stale
