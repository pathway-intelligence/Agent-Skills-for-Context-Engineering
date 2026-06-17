#!/usr/bin/env python3
"""Discover and bundle agent/Hermes/Claude skills across the Pathway org.

This script is intentionally deterministic:
- scans the org tree plus ~/.hermes/skills
- skips generated dependency/build/worktree trash
- copies real SKILL.md directories as bundled skills
- wraps Claude commands, Claude agents, CLAUDE.md, and AGENTS.md as valid Hermes skills
- writes a manifest with provenance and counts
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable

DEST_ROOT = Path(__file__).resolve().parents[1]
ORG_ROOT = Path(os.environ.get("PATHWAY_ORG_ROOT", DEST_ROOT.parent)).expanduser().resolve()
HERMES_SKILLS = Path(os.environ.get("HERMES_SKILLS_ROOT", Path.home() / ".hermes" / "skills")).expanduser().resolve()
HERMES_PLUGINS = Path(os.environ.get("HERMES_PLUGINS_ROOT", Path.home() / ".hermes" / "plugins")).expanduser().resolve()

# Hermes plugins that live inside service repos (and are deployed from there)
# rather than the local ~/.hermes/plugins install. Scanning these makes the
# pantry a complete consolidation of every Pathway Hermes plugin, not just the
# ones installed on this machine. Deduped by plugin name; ~/.hermes/plugins
# wins when a name appears in both.
SERVICE_PLUGIN_ROOTS = [
    ORG_ROOT / "patricia" / "hermes-patrick" / "plugins",
    ORG_ROOT / "patricia" / "hermes-patricia" / "plugins",
    ORG_ROOT / "patricia-dashboard-plugins" / "hermes-patricia" / "plugins",
    ORG_ROOT / "patty" / "hermes-patty" / "plugins",
]

SKIP_DIR_NAMES = {
    ".git",
    ".next",
    ".turbo",
    ".vercel",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "coverage",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}
SKIP_PATH_PARTS = {
    # Claude worktrees are stale copies by design. Importing them pollutes the kitchen.
    (".claude", "worktrees"),
    # This repo's own generated output must not re-ingest itself.
    ("pathway", "skills"),
}
GENERATED_ROOTS = {
    "agent-skills",
    "claude-agents",
    "claude-commands",
    "context",
    "hermes-patrick",
    "hermes-patty",
    "hermes-user",
    "my-video",
    "patricia-specific",
    "pathway-agents",
    "pathway-web",
    "patty-specific",
    "misc",
    "plugins",
}

@dataclass(frozen=True)
class Item:
    kind: str
    source: str
    category: str
    name: str
    dest: str
    sha256: str


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ORG_ROOT))
    except ValueError:
        try:
            return "~/" + str(path.resolve().relative_to(Path.home()))
        except ValueError:
            return str(path.resolve())


def slug(text: str, max_len: int = 64) -> str:
    s = text.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return (s or "unnamed")[:max_len].strip("-") or "unnamed"


def source_prefix(path: Path) -> str:
    r = rel(path)
    parts = Path(r).parts
    if r.startswith("~/.hermes/skills"):
        return "hermes-user"
    if len(parts) >= 2 and parts[0] == "pathway-web" and parts[1] == "my-app":
        return "pathway-web-my-app"
    if len(parts) >= 2 and parts[0] == "pathway-web" and parts[1] == "mobile-app":
        return "pathway-web-mobile"
    if len(parts) >= 2 and parts[0] == "pathway-agents" and parts[1] == "menu-manager-sdk":
        return "menu-manager-sdk"
    if parts:
        return slug(parts[0])
    return "root"


def category_for(path: Path, kind: str) -> str:
    r = rel(path).lower()
    if kind == "claude-command":
        return "claude-commands"
    if kind == "claude-agent":
        return "claude-agents"
    if r.startswith("~/.hermes/skills"):
        return "hermes-user"
    if "/hermes-patty/skills/" in r or "patty/hermes-patty/skills" in r:
        return "hermes-patty"
    if "/hermes-patrick/skills/" in r or "patricia/hermes-patrick/skills" in r:
        return "hermes-patrick"
    if "patty" in r or "menu-manager" in r or "purchase" in r or "sales" in r or "sku" in r or "invoice" in r or "restaurant" in r:
        return "patty-specific"
    if "patricia" in r or "patrick" in r or "patapop" in r:
        return "patricia-specific"
    if r.startswith("pathway-web/"):
        return "pathway-web"
    if r.startswith("pathway-agents/"):
        return "pathway-agents"
    if "/.agents/skills/" in r:
        return "agent-skills"
    if r.startswith("my-video/"):
        return "my-video"
    if kind == "context":
        return "context"
    return "misc"


def should_skip_dir(path: Path) -> bool:
    parts = path.parts
    if path.name in SKIP_DIR_NAMES:
        return True
    lowered = tuple(p.lower() for p in parts)
    for needle in SKIP_PATH_PARTS:
        n = tuple(p.lower() for p in needle)
        if any(lowered[i:i+len(n)] == n for i in range(0, len(lowered) - len(n) + 1)):
            return True
    # Do not traverse this output repo when scanning the org.
    try:
        path.resolve().relative_to(DEST_ROOT)
        return True
    except ValueError:
        pass
    return False


def walk_files(roots: Iterable[Path]) -> Iterable[Path]:
    for root in roots:
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            d = Path(dirpath)
            dirnames[:] = [name for name in dirnames if not should_skip_dir(d / name)]
            for f in filenames:
                yield d / f


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_sha(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file() and not should_skip_dir(x.parent)):
        h.update(str(p.relative_to(root)).encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def frontmatter_name(skill_md: Path) -> str | None:
    text = skill_md.read_text(errors="replace")
    if not text.startswith("---"):
        return None
    m = re.search(r"\n---\s*\n", text[3:])
    if not m:
        return None
    block = text[3:m.start() + 3]
    for line in block.splitlines():
        if line.strip().startswith("name:"):
            raw = line.split(":", 1)[1].strip().strip('"\'')
            return raw or None
    return None


def unique_dest(category: str, base_name: str, source: Path, used: set[tuple[str, str]]) -> tuple[str, Path]:
    base = slug(base_name)
    src = slug(source_prefix(source), 28)
    candidates = [base, f"{src}-{base}"] if not base.startswith(src) else [base]
    for c in candidates:
        key = (category, c)
        if key not in used:
            used.add(key)
            return c, DEST_ROOT / category / c
    digest = hashlib.sha1(rel(source).encode()).hexdigest()[:8]
    c = slug(f"{src}-{base}-{digest}")
    used.add((category, c))
    return c, DEST_ROOT / category / c


def copy_plugin_dir(plugin_dir: Path, used: set[tuple[str, str]]) -> Item:
    category = "plugins"
    final_name, dest = unique_dest(category, plugin_dir.name, plugin_dir, used)
    shutil.copytree(
        plugin_dir,
        dest,
        ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".DS_Store", "*.pyc"),
    )
    source_note = dest / "SOURCE.md"
    source_note.write_text(
        f"# Source\n\n"
        f"- kind: hermes-plugin\n"
        f"- source: `{rel(plugin_dir)}`\n"
        f"- bundled_at: `{dt.datetime.now(dt.UTC).isoformat()}`\n"
        f"- source_sha256: `{tree_sha(plugin_dir)}`\n",
        encoding="utf-8",
    )
    return Item("hermes-plugin", rel(plugin_dir), category, final_name, rel(dest), tree_sha(plugin_dir))


def copy_skill_dir(skill_md: Path, used: set[tuple[str, str]]) -> Item:
    src_dir = skill_md.parent
    category = category_for(skill_md, "skill")
    name = frontmatter_name(skill_md) or src_dir.name
    final_name, dest = unique_dest(category, name, src_dir, used)
    shutil.copytree(src_dir, dest, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".DS_Store"))
    dest_skill = dest / "SKILL.md"
    copied_text = dest_skill.read_text(errors="replace")
    if not copied_text.startswith("---"):
        title = next((line.lstrip("# ").strip() for line in copied_text.splitlines() if line.strip()), final_name)
        synthetic = (
            "---\n"
            f"name: {final_name}\n"
            f"description: \"Auto-bundled skill from {rel(src_dir)}. Original lacked Hermes frontmatter; bundled copy adds discovery metadata.\"\n"
            "version: 1.0.0\n"
            "author: Pathway skill bundler\n"
            "license: UNLICENSED\n"
            "metadata:\n"
            "  hermes:\n"
            "    tags: [imported, bundled, normalized]\n"
            f"    source_path: \"{rel(src_dir)}\"\n"
            "---\n\n"
        )
        dest_skill.write_text(synthetic + copied_text, encoding="utf-8")
    source_note = dest / "SOURCE.md"
    source_note.write_text(
        f"# Source\n\n"
        f"- kind: skill\n"
        f"- source: `{rel(src_dir)}`\n"
        f"- bundled_at: `{dt.datetime.now(dt.UTC).isoformat()}`\n"
        f"- source_sha256: `{tree_sha(src_dir)}`\n",
        encoding="utf-8",
    )
    return Item("skill", rel(src_dir), category, final_name, rel(dest), tree_sha(src_dir))


def write_wrapped_markdown(kind: str, source_file: Path, used: set[tuple[str, str]]) -> Item:
    source_stem = slug(source_file.stem)
    prefix = slug(source_prefix(source_file), 28)
    category = category_for(source_file, kind)
    base_name = f"{prefix}-{source_stem}" if category in {"claude-commands", "claude-agents", "context"} else source_stem
    final_name, dest = unique_dest(category, base_name, source_file, used)
    dest.mkdir(parents=True, exist_ok=True)
    refs = dest / "references"
    refs.mkdir(exist_ok=True)
    ref_name = {
        "claude-command": "CLAUDE_COMMAND.md",
        "claude-agent": "CLAUDE_AGENT.md",
        "context": "CONTEXT.md",
    }[kind]
    shutil.copy2(source_file, refs / ref_name)
    trigger = {
        "claude-command": f"Use when invoking the imported Claude command `{source_file.stem}` from `{rel(source_file.parent.parent)}`.",
        "claude-agent": f"Use when emulating or consulting the imported Claude subagent `{source_file.stem}` from `{rel(source_file.parent.parent)}`.",
        "context": f"Use when working in the source area `{rel(source_file.parent)}` and needing its project context.",
    }[kind]
    body = f"""---
name: {final_name}
description: "{trigger[:1000].replace('"', "'")}"
version: 1.0.0
author: Pathway skill bundler
license: UNLICENSED
metadata:
  hermes:
    tags: [imported, bundled, {kind.replace('-', '_')}]
    source_path: "{rel(source_file)}"
---

# {final_name}

This is an auto-bundled wrapper around `{rel(source_file)}`.

## How to Use

Read `references/{ref_name}` and follow that source material exactly where relevant. The wrapper exists so Hermes can discover it as a normal skill without mutating the original Claude/agent file.

## Source

- kind: {kind}
- path: `{rel(source_file)}`
- sha256: `{file_sha(source_file)}`
"""
    (dest / "SKILL.md").write_text(body, encoding="utf-8")
    return Item(kind, rel(source_file), category, final_name, rel(dest), file_sha(source_file))


def clean_generated() -> None:
    for child in DEST_ROOT.iterdir():
        if child.name in GENERATED_ROOTS and child.is_dir():
            shutil.rmtree(child)
    manifest = DEST_ROOT / "MANIFEST.json"
    if manifest.exists():
        manifest.unlink()


def discover() -> tuple[list[Path], list[Path], list[Path], list[Path], list[Path]]:
    roots = [ORG_ROOT]
    if HERMES_SKILLS.exists():
        roots.append(HERMES_SKILLS)
    skill_files: list[Path] = []
    claude_commands: list[Path] = []
    claude_agents: list[Path] = []
    contexts: list[Path] = []
    plugin_dirs: list[Path] = []
    for f in walk_files(roots):
        if f.name == "SKILL.md":
            skill_files.append(f)
        elif f.suffix == ".md" and f.parent.name == "commands" and f.parent.parent.name == ".claude":
            claude_commands.append(f)
        elif f.suffix == ".md" and f.parent.name == "agents" and f.parent.parent.name == ".claude":
            claude_agents.append(f)
        elif f.name in {"CLAUDE.md", "AGENTS.md"}:
            contexts.append(f)
    if HERMES_PLUGINS.exists():
        for child in sorted(HERMES_PLUGINS.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                plugin_dirs.append(child)
    # Also bundle plugins that live in service repos (not installed locally),
    # deduped by name so ~/.hermes/plugins wins. Skip symlinks to avoid the
    # dangling back-links install_bundled_skills.py creates into this repo.
    seen_plugin_names = {p.name for p in plugin_dirs}
    for root in SERVICE_PLUGIN_ROOTS:
        if not root.exists() or not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if child.is_symlink() or not child.is_dir() or child.name.startswith("."):
                continue
            if child.name in seen_plugin_names:
                continue
            seen_plugin_names.add(child.name)
            plugin_dirs.append(child)
    # If both .agents/skills and .claude/skills are symlink/copy duplicates, keep both; provenance matters.
    return sorted(skill_files), sorted(claude_commands), sorted(claude_agents), sorted(contexts), sorted(plugin_dirs)


def run_git(args: list[str], cwd: Path = DEST_ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=str(cwd), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=check)


def ensure_git_repo() -> None:
    if not (DEST_ROOT / ".git").exists():
        run_git(["init"])
        run_git(["config", "user.name", "Pathway Skill Bundler"])
        run_git(["config", "user.email", "skills-bundler@localhost"])


def commit_if_changed(message: str) -> bool:
    ensure_git_repo()
    run_git(["add", "."])
    diff = run_git(["diff", "--cached", "--quiet"], check=False)
    if diff.returncode == 0:
        return False
    run_git(["commit", "-m", message])
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true", help="git commit changes after sync")
    ap.add_argument("--message", default=None, help="commit message")
    ns = ap.parse_args()

    clean_generated()
    used: set[tuple[str, str]] = set()
    items: list[Item] = []
    skill_files, commands, agents, contexts, plugin_dirs = discover()
    for f in skill_files:
        items.append(copy_skill_dir(f, used))
    for f in commands:
        items.append(write_wrapped_markdown("claude-command", f, used))
    for f in agents:
        items.append(write_wrapped_markdown("claude-agent", f, used))
    for f in contexts:
        items.append(write_wrapped_markdown("context", f, used))
    for d in plugin_dirs:
        items.append(copy_plugin_dir(d, used))

    by_category: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for i in items:
        by_category[i.category] = by_category.get(i.category, 0) + 1
        by_kind[i.kind] = by_kind.get(i.kind, 0) + 1
    manifest = {
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "org_root": str(ORG_ROOT),
        "hermes_skills_root": str(HERMES_SKILLS),
        "hermes_plugins_root": str(HERMES_PLUGINS),
        "destination": str(DEST_ROOT),
        "counts": {"total": len(items), "by_kind": by_kind, "by_category": by_category},
        "skip_rules": {"dir_names": sorted(SKIP_DIR_NAMES), "path_parts": [list(x) for x in sorted(SKIP_PATH_PARTS)]},
        "items": [asdict(i) for i in sorted(items, key=lambda x: (x.category, x.name, x.source))],
    }
    (DEST_ROOT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(manifest["counts"], indent=2))
    if ns.commit:
        changed = commit_if_changed(ns.message or "chore: sync bundled skills")
        print("committed=true" if changed else "committed=false")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
