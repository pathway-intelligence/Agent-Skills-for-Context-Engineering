#!/usr/bin/env python3
"""Generate Pathway product roadmap data from local docs and active GitHub PRs."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PLUGIN_DIR = Path(__file__).resolve().parents[1]
DEFAULT_BASE = Path(os.environ.get("PATHWAY_ROOT", "/Users/akash/Desktop/pathway"))
CONTEXT_FILE = PLUGIN_DIR / "CONTEXT.md"
DATA_FILE = PLUGIN_DIR / "roadmap.json"
IGNORE_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build",
    ".turbo", ".cache", "coverage", ".pytest_cache", ".mypy_cache",
}
PILLARS = {
    "customer_reality": {
        "title": "Restaurant Reality",
        "summary": "The operator world Pathway models: owners, GMs, vendors, shifts, locations, menus, invoices, prep, labor, and margin pressure.",
        "keywords": ["owner", "gm", "operator", "restaurant", "location", "vendor", "supplier", "shift", "prep", "menu", "invoice", "labor", "sales", "margin", "prime cost", "customer"],
        "branches": {
            "Owner visibility": ["owner", "visibility", "performance", "dashboard", "profit", "margin", "prime cost", "scorecard"],
            "GM operating rhythm": ["gm", "manager", "shift", "daily", "weekly", "ops", "prep", "checklist", "review"],
            "Restaurant entities": ["business", "location", "vendor", "supplier", "sku", "recipe", "menu item", "employee", "customer"],
            "Decision pressure": ["opportunity", "variance", "waste", "overstaff", "understaff", "price", "cost", "forecast", "leak"],
        },
        "branch_summaries": {
            "Owner visibility": "What owners need to see without spelunking through reports: performance, risk, profit, and where attention should go.",
            "GM operating rhythm": "The cadence of restaurant work: daily review, prep, purchasing, labor, sales checks, and follow-through.",
            "Restaurant entities": "The real-world nouns Pathway has to understand and connect across systems.",
            "Decision pressure": "The moments where Pathway should detect trouble or upside and turn it into a concrete next action.",
        },
    },
    "data_foundation": {
        "title": "Data Foundation",
        "summary": "The substrate: ingestion, normalization, identity resolution, matching, historical facts, and business context that make intelligence possible.",
        "keywords": ["ingest", "pipeline", "sync", "etl", "database", "supabase", "postgres", "pos", "invoice", "purchase", "sales", "labor", "inventory", "recipe", "matching", "normalization", "poller", "queue", "r365", "marginedge", "toast"],
        "branches": {
            "Ingestion pipelines": ["pipeline", "ingest", "poller", "queue", "sync", "etl", "api", "webhook", "sqs", "staging-refresh"],
            "Source systems": ["pos", "r365", "marginedge", "toast", "sysco", "vendor", "email", "invoice", "integration"],
            "Entity matching": ["matching", "match", "sku", "item", "vendor item", "recipe", "unit", "conversion", "identity"],
            "Business context graph": ["business", "location", "context", "profile", "settings", "mapping", "canonical", "multi-tenant"],
        },
        "branch_summaries": {
            "Ingestion pipelines": "How raw restaurant data enters Pathway and stays fresh enough to trust.",
            "Source systems": "The external systems and messy inputs Pathway has to digest.",
            "Entity matching": "The connective tissue that turns vendor/POS chaos into canonical concepts Patty can reason about.",
            "Business context graph": "Tenant-specific reality: locations, business rules, mappings, preferences, and memory.",
        },
    },
    "rms_os": {
        "title": "RMS Operating System",
        "summary": "Pathway as the restaurant management system: system-of-record workflows for inventory, purchasing, recipes, menus, production, admin, and integrations.",
        "keywords": ["rms", "inventory", "purchase", "purchasing", "invoice", "recipe", "recipes", "menu", "production", "schedule", "admin", "par", "stock", "count", "food cost"],
        "branches": {
            "Inventory": ["inventory", "stock", "count", "par", "on hand", "variance"],
            "Purchasing & invoices": ["purchase", "purchasing", "invoice", "vendor", "distributor", "sysco", "marginedge"],
            "Recipes & menu": ["recipe", "recipes", "menu", "dish", "sku", "item match", "yield", "costing"],
            "Production scheduling": ["production", "schedule", "prep", "prep list", "commissary"],
            "Admin workflows": ["admin", "settings", "review", "approval", "user", "role", "business", "location"],
        },
        "branch_summaries": {
            "Inventory": "Counting, par levels, variance, and the restaurant's physical product truth.",
            "Purchasing & invoices": "Vendor spend, invoice review, credits, ordering, receiving, and purchase intelligence.",
            "Recipes & menu": "How dishes are modeled, costed, matched, and connected to POS/menu economics.",
            "Production scheduling": "Prep and production planning that turns forecasts into kitchen work.",
            "Admin workflows": "The management surfaces and controls that keep the RMS usable and safe.",
        },
    },
    "patty_intelligence": {
        "title": "Patty Intelligence",
        "summary": "The AI general manager: conversation, reports, proactive analysis, recommendations, memory, and customer-facing restaurant judgment.",
        "keywords": ["patty", "smart mode", "chat", "assistant", "agent", "report", "insight", "analysis", "recommendation", "memory", "sales", "labor", "price", "pricing", "optimization", "mobile"],
        "branches": {
            "Conversation & Smart Mode": ["smart mode", "chat", "assistant", "conversation", "mobile", "patty-agent-service", "v1/chat"],
            "Reports & narratives": ["report", "pdf", "preview", "insight", "summary", "narrative", "weekly", "daily"],
            "Analytical engines": ["sales", "labor", "food cost", "price", "pricing", "optimization", "forecast", "weather", "movers"],
            "Recommendations": ["recommendation", "opportunity", "action", "alert", "risk", "task", "next step"],
            "Business memory": ["memory", "context", "preferences", "business profile", "tenant", "agent state"],
        },
        "branch_summaries": {
            "Conversation & Smart Mode": "The interface where operators ask Patty and Patty reasons with live business context.",
            "Reports & narratives": "Customer-readable intelligence: concise, explainable, actionable stories about the restaurant.",
            "Analytical engines": "The underlying analyses that detect sales, labor, pricing, purchasing, and food-cost signals.",
            "Recommendations": "The translation layer from finding to action: what should the restaurant do next?",
            "Business memory": "What Patty knows over time about the business, its operators, and how decisions should be framed.",
        },
    },
    "execution_loops": {
        "title": "Execution Loops",
        "summary": "How insight becomes change: review queues, approvals, tasks, follow-up, progress tracking, and human-in-the-loop control.",
        "keywords": ["review", "approval", "task", "linear", "queue", "status", "progress", "tracking", "workflow", "handoff", "follow-up", "done", "resolve"],
        "branches": {
            "Review queues": ["review", "queue", "invoices", "issues", "validation", "audit"],
            "Approval gates": ["approval", "approve", "reject", "human", "confirm", "guardrail"],
            "Task management": ["task", "linear", "ticket", "status", "assignee", "project"],
            "Progress tracking": ["progress", "tracking", "follow", "resolved", "done", "history", "status update"],
        },
        "branch_summaries": {
            "Review queues": "Where uncertain or high-impact items wait for human judgment.",
            "Approval gates": "The controls that keep Patty powerful without letting it run wild like a donkey in a kitchen.",
            "Task management": "How recommendations become assigned work inside Pathway/customer operations.",
            "Progress tracking": "The loop that proves actions happened and whether they moved the metric.",
        },
    },
    "agent_platform": {
        "title": "Agent Platform & Skills",
        "summary": "The internal intelligence factory: Hermes agents, skills, promptable workflows, dashboards, deployments, evaluation, and business-agent infrastructure.",
        "keywords": ["skill", "skills", "hermes", "claude", "agent", "workflow", "playbook", "prompt", "dashboard", "plugin", "gateway", "cron", "render", "exe.dev", "patrick", "patricia", "patapop"],
        "branches": {
            "Reusable skills": ["skill", "skills", "SKILL.md", "hermes-user", "skill-bundle", "playbook"],
            "Business agent fleet": ["hermes-patty", "business agent", "vm", "render", "exe.dev", "gateway", "api server"],
            "Internal operators": ["patrick", "patricia", "patapop", "orchestrator", "worker", "reviewer"],
            "Dashboard plugins": ["dashboard", "plugin", "roadmap", "linear", "agent fleet", "status board"],
            "Scheduled intelligence": ["cron", "scheduled", "daily", "weekly", "report", "watcher"],
        },
        "branch_summaries": {
            "Reusable skills": "Procedural memory and capabilities that make agents better at Pathway work over time.",
            "Business agent fleet": "The per-business Patty/Hermes runtime layer that serves customers and tools.",
            "Internal operators": "The internal agents and workflows used to build, review, debug, and operate Pathway.",
            "Dashboard plugins": "Operator-facing internal control surfaces for agents, tickets, roadmap, and system state.",
            "Scheduled intelligence": "Recurring automated work: report generation, refreshes, monitors, and proactive checks.",
        },
    },
}


def rel(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base))
    except Exception:
        return str(path)


def run(cmd: List[str], cwd: Optional[Path] = None, timeout: int = 25) -> Tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True, capture_output=True, timeout=timeout)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except Exception as exc:
        return 127, "", str(exc)


def text_score(text: str, words: Iterable[str]) -> int:
    low = text.lower()
    score = 0
    for word in words:
        w = word.lower()
        if w and w in low:
            score += 4 if " " in w else 2
    return score


def read_context() -> Tuple[str, Dict[str, str]]:
    if not CONTEXT_FILE.exists():
        return "", {}
    text = CONTEXT_FILE.read_text(encoding="utf-8", errors="replace")
    forced: Dict[str, str] = {}
    for line in text.splitlines():
        m = re.search(r"`?([^`>]+?)`?\s*=>\s*([^`#]+)", line)
        if m:
            forced[m.group(1).strip().strip("- ")] = m.group(2).strip()
    return text, forced


def iter_docs(base: Path) -> List[Dict[str, Any]]:
    docs: List[Dict[str, Any]] = []
    for root, dirs, files in os.walk(base):
        root_path = Path(root)
        parts = set(root_path.parts)
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".")]
        if ".claude" in parts or ".herdr" in parts:
            # Worktrees duplicate the same product docs and turn the map into soup.
            dirs[:] = []
            continue
        for name in files:
            if not name.lower().endswith((".md", ".mdx")):
                continue
            path = root_path / name
            r = rel(path, base)
            if any(noise in r for noise in ("node_modules/", ".venv/", "/site-packages/")):
                continue
            try:
                raw = path.read_text(encoding="utf-8", errors="replace")[:20000]
            except Exception:
                continue
            headings = []
            plain_lines = []
            for line in raw.splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    clean = stripped.lstrip("#").strip()
                    if clean:
                        headings.append(clean)
                elif stripped and not stripped.startswith(("```", "---", "<")):
                    plain_lines.append(stripped)
                if len(headings) >= 8 and len(plain_lines) >= 12:
                    # Enough for title/excerpt; keep raw content below for modal reading.
                    pass
            title = headings[0] if headings else path.stem.replace("-", " ").title()
            excerpt_source = " ".join(plain_lines[:4]) or " ".join([h for h in headings[:5]])
            excerpt = excerpt_source[:520]
            content = raw.strip()
            if len(content) > 9000:
                content = content[:9000].rstrip() + "\n\n[Truncated in roadmap modal — open the source file for the full doc.]"
            docs.append({
                "path": r,
                "title": title,
                "headings": headings[:12],
                "excerpt": excerpt,
                "content": content,
                "lineCount": raw.count("\n") + 1,
            })
    return sorted(docs, key=lambda d: d["path"])


def discover_git_roots(base: Path) -> List[Path]:
    roots = set()
    for root, dirs, files in os.walk(base):
        root_path = Path(root)
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and d not in {"node_modules", ".venv"}]
        if ".git" in dirs or ".git" in files:
            code, out, _ = run(["git", "rev-parse", "--show-toplevel"], cwd=root_path, timeout=8)
            if code == 0 and out:
                roots.add(Path(out).resolve())
            dirs[:] = [d for d in dirs if d != ".git"]
    return sorted(roots, key=lambda p: str(p))


def github_repo(root: Path) -> Optional[str]:
    code, out, _ = run(["git", "remote", "get-url", "origin"], cwd=root, timeout=8)
    if code != 0 or not out:
        return None
    url = out.strip()
    m = re.search(r"github.com[:/]([^/]+)/([^/.]+)(?:\.git)?$", url)
    if not m:
        return None
    return f"{m.group(1)}/{m.group(2)}"


def active_prs(base: Path) -> List[Dict[str, Any]]:
    prs: List[Dict[str, Any]] = []
    seen_repos = set()
    for root in discover_git_roots(base):
        repo = github_repo(root)
        if not repo or repo in seen_repos:
            continue
        seen_repos.add(repo)
        code, out, err = run([
            "gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "50",
            "--json", "number,title,url,headRefName,baseRefName,author,updatedAt,labels,isDraft"
        ], cwd=root, timeout=30)
        if code != 0:
            prs.append({"repo": repo, "error": err or out or "gh pr list failed"})
            continue
        try:
            rows = json.loads(out or "[]")
        except Exception as exc:
            prs.append({"repo": repo, "error": f"bad gh JSON: {exc}"})
            continue
        for pr in rows:
            pr["repo"] = repo
            prs.append(pr)
    return prs


def choose_pillar(text: str) -> str:
    scores = {key: text_score(text, spec["keywords"]) for key, spec in PILLARS.items()}
    # Pathway web is often RMS unless Patty-specific words are present.
    if "pathway-web" in text.lower() and scores.get("patty_intelligence", 0) == 0:
        scores["rms_os"] = scores.get("rms_os", 0) + 2
    return max(scores.items(), key=lambda kv: (kv[1], kv[0]))[0]


def choose_branch(pillar: str, text: str) -> str:
    branches = PILLARS[pillar]["branches"]
    scores = {name: text_score(text, words) for name, words in branches.items()}
    best, score = max(scores.items(), key=lambda kv: kv[1])
    return best if score > 0 else "General"


def forced_destination(path_or_text: str, forced: Dict[str, str]) -> Optional[Tuple[str, str]]:
    low = path_or_text.lower()
    for pattern, dest in forced.items():
        if pattern.lower() in low:
            bits = [b.strip() for b in dest.split(">") if b.strip()]
            if bits:
                pillar_title = bits[0].lower()
                if "patty" in pillar_title:
                    pillar = "patty_intelligence"
                elif "skill" in pillar_title or "agent" in pillar_title or "platform" in pillar_title:
                    pillar = "agent_platform"
                elif "rms" in pillar_title or "inventory" in pillar_title or "purchas" in pillar_title or "recipe" in pillar_title:
                    pillar = "rms_os"
                elif "data" in pillar_title or "pipeline" in pillar_title:
                    pillar = "data_foundation"
                elif "execution" in pillar_title or "task" in pillar_title or "approval" in pillar_title:
                    pillar = "execution_loops"
                elif "restaurant" in pillar_title or "customer" in pillar_title or "owner" in pillar_title:
                    pillar = "customer_reality"
                else:
                    pillar = choose_pillar(dest)
                branch = bits[1] if len(bits) > 1 else "General"
                return pillar, branch
    return None


def doc_to_card(doc: Dict[str, Any], forced: Dict[str, str]) -> Tuple[str, str, Dict[str, Any]]:
    text = " ".join([doc.get("path", ""), doc.get("title", ""), doc.get("excerpt", "")])
    forced_dest = forced_destination(text, forced)
    pillar, branch = forced_dest if forced_dest else (choose_pillar(text), "")
    if not branch:
        branch = choose_branch(pillar, text)
    card = {
        "type": "doc",
        "title": doc["title"],
        "path": doc["path"],
        "excerpt": doc.get("excerpt", ""),
        "headings": doc.get("headings", []),
        "content": doc.get("content", ""),
        "lineCount": doc.get("lineCount"),
    }
    return pillar, branch, card


def pr_to_card(pr: Dict[str, Any], forced: Dict[str, str]) -> Tuple[str, str, Dict[str, Any]]:
    if pr.get("error"):
        text = pr.get("repo", "") + " " + pr.get("error", "")
        pillar = choose_pillar(text)
        return pillar, "PR source errors", {"type": "pr-error", **pr}
    labels = ", ".join([l.get("name", "") for l in pr.get("labels", []) if isinstance(l, dict)])
    text = " ".join([pr.get("repo", ""), pr.get("title", ""), pr.get("headRefName", ""), labels])
    forced_dest = forced_destination(text, forced)
    pillar, branch = forced_dest if forced_dest else (choose_pillar(text), "")
    if not branch:
        branch = choose_branch(pillar, text)
    card = {
        "type": "pr",
        "repo": pr.get("repo"),
        "number": pr.get("number"),
        "title": pr.get("title"),
        "url": pr.get("url"),
        "branch": pr.get("headRefName"),
        "base": pr.get("baseRefName"),
        "author": (pr.get("author") or {}).get("login") if isinstance(pr.get("author"), dict) else None,
        "updatedAt": pr.get("updatedAt"),
        "isDraft": pr.get("isDraft"),
        "labels": [l.get("name") for l in pr.get("labels", []) if isinstance(l, dict) and l.get("name")],
    }
    return pillar, branch, card


def build_tree(docs: List[Dict[str, Any]], prs: List[Dict[str, Any]], context_text: str, forced: Dict[str, str]) -> Dict[str, Any]:
    buckets: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    repo_names = set()
    for doc in docs:
        repo_names.add(doc["path"].split("/", 1)[0])
        pillar, branch, card = doc_to_card(doc, forced)
        buckets[pillar][branch].append(card)
    for pr in prs:
        if pr.get("repo"):
            repo_names.add(str(pr["repo"]).split("/")[-1])
        pillar, branch, card = pr_to_card(pr, forced)
        buckets[pillar][branch].insert(0, card)

    children = []
    for key in PILLARS.keys():
        spec = PILLARS[key]
        branch_nodes = []
        branch_order = list(spec["branches"].keys()) + ["General", "PR source errors"]
        seen = set()
        for branch in branch_order + sorted(buckets[key].keys()):
            if branch in seen:
                continue
            if branch not in buckets[key] and branch not in spec["branches"]:
                continue
            seen.add(branch)
            items = buckets[key][branch]
            prs_here = [i for i in items if i.get("type", "").startswith("pr")]
            docs_here = [i for i in items if i.get("type") == "doc"]
            concept_summary = (spec.get("branch_summaries") or {}).get(branch)
            evidence_bits = []
            if docs_here:
                evidence_bits.append(f"{len(docs_here)} docs")
            if prs_here:
                evidence_bits.append(f"{len(prs_here)} PRs")
            evidence = " · ".join(evidence_bits) if evidence_bits else "No direct evidence mapped yet"
            branch_nodes.append({
                "id": f"{key}:{branch.lower().replace(' ', '-')}",
                "title": branch,
                "summary": concept_summary or evidence,
                "evidenceSummary": evidence,
                "kind": "concept",
                "docs": docs_here[:24],
                "prs": prs_here[:24],
                "children": [],
            })
        children.append({
            "id": key,
            "title": spec["title"],
            "summary": spec["summary"],
            "kind": "system-layer",
            "docs": [],
            "prs": [],
            "children": branch_nodes,
        })
    return {
        "ok": True,
        "generated_at": int(time.time()),
        "base_path": str(DEFAULT_BASE),
        "context_path": str(CONTEXT_FILE),
        "data_path": str(DATA_FILE),
        "summary": {"docs": len(docs), "prs": len([p for p in prs if not p.get("error")]), "pr_errors": len([p for p in prs if p.get("error")]), "repos": len(repo_names)},
        "context_excerpt": context_text[:1200],
        "roadmap": {
            "id": "pathway_intelligence",
            "title": "Pathway Intelligence",
            "summary": "A mental model of Pathway Intelligence: restaurant reality → data foundation → RMS operating system → Patty intelligence → execution loops → agent platform. Docs and PRs are evidence attached to concepts, not the ontology itself.",
            "docs": [],
            "prs": [],
            "children": children,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    base = Path(args.base).expanduser().resolve()
    context_text, forced = read_context()
    docs = iter_docs(base)
    prs = active_prs(base)
    payload = build_tree(docs, prs, context_text, forced)
    DATA_FILE.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    if not args.quiet:
        print(json.dumps(payload["summary"], indent=2, sort_keys=True))
        print(str(DATA_FILE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
