#!/usr/bin/env python3
"""Install the Pathway bundled skill pantry into local AI-agent runtimes.

Targets:
- Hermes: category symlinks under ~/.hermes/skills + plugins under ~/.hermes/plugins
- Claude: flat skill symlinks under ~/.claude/skills, commands under ~/.claude/commands, agents under ~/.claude/agents
- Codex: flat skill symlinks under ~/.codex/skills
- Daily sync: crontab entry that pulls, re-bundles, re-links, and commits changes
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEDULE = "15 3 * * *"
MARKER_BEGIN = "# BEGIN PATHWAY_SKILL_BUNDLE_SYNC"
MARKER_END = "# END PATHWAY_SKILL_BUNDLE_SYNC"
CURATOR_MARKER_BEGIN = "# BEGIN PATHWAY_SKILL_BUNDLE_CURATOR"
CURATOR_MARKER_END = "# END PATHWAY_SKILL_BUNDLE_CURATOR"
DEFAULT_CURATOR_SCHEDULE = "30 4 * * 1"
SKIP_TOP_LEVEL = {".git", "logs", "scripts", "plugins", "__pycache__"}


def log(msg: str) -> None:
    print(msg)


def home_path(*parts: str) -> Path:
    return Path.home().joinpath(*parts)


def slug(s: str) -> str:
    import re
    value = re.sub(r"[^a-zA-Z0-9._-]+", "-", s.strip()).strip("-").lower()
    return value or "unnamed"


def is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()


def run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=check)


def has_remote(repo: Path) -> bool:
    if not is_git_repo(repo):
        return False
    cp = run(["git", "remote"], cwd=repo, check=False)
    return cp.returncode == 0 and bool(cp.stdout.strip())


def ensure_git(repo: Path) -> None:
    if is_git_repo(repo):
        return
    run(["git", "init"], cwd=repo)
    run(["git", "config", "user.name", "Pathway Skill Bundler"], cwd=repo, check=False)
    run(["git", "config", "user.email", "skills-bundler@localhost"], cwd=repo, check=False)


def read_skill_name(skill_md: Path) -> str | None:
    try:
        for line in skill_md.read_text(encoding="utf-8", errors="ignore").splitlines()[:40]:
            if line.startswith("name:"):
                return line.split(":", 1)[1].strip().strip('"').strip("'") or None
    except OSError:
        return None
    return None


def skill_dirs() -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for category in sorted(p for p in REPO_ROOT.iterdir() if p.is_dir() and p.name not in SKIP_TOP_LEVEL and not p.name.startswith(".")):
        for child in sorted(p for p in category.iterdir() if p.is_dir()):
            if (child / "SKILL.md").exists():
                out.append((category.name, child))
    return out


def repo_skill_names() -> set[str]:
    names: set[str] = set()
    for _category, skill in skill_dirs():
        name = read_skill_name(skill / "SKILL.md")
        if name:
            names.add(name)
    return names


def category_dirs() -> list[Path]:
    cats: list[Path] = []
    for category in sorted(p for p in REPO_ROOT.iterdir() if p.is_dir() and p.name not in SKIP_TOP_LEVEL and not p.name.startswith(".")):
        if any((child / "SKILL.md").exists() for child in category.iterdir() if child.is_dir()):
            cats.append(category)
    return cats


def backup_path(dest: Path) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return home_path(".pathway-skill-bundle", "backups", stamp, *dest.parts[1:]) if dest.is_absolute() else home_path(".pathway-skill-bundle", "backups", stamp, str(dest))


def remove_or_backup(dest: Path, source: Path, dry_run: bool) -> None:
    if not dest.exists() and not dest.is_symlink():
        return
    if dest.is_symlink():
        try:
            if dest.resolve() == source.resolve():
                return
        except FileNotFoundError:
            pass
        log(f"replace stale symlink: {dest}")
        if not dry_run:
            dest.unlink()
        return
    backup = backup_path(dest)
    log(f"backup existing path: {dest} -> {backup}")
    if not dry_run:
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dest), str(backup))


def link_or_copy(source: Path, dest: Path, copy: bool, dry_run: bool) -> None:
    remove_or_backup(dest, source, dry_run)
    if dest.exists() or dest.is_symlink():
        log(f"ok already linked: {dest}")
        return
    log(("copy" if copy else "link") + f": {dest} -> {source}")
    if dry_run:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if copy:
        if source.is_dir():
            shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store", "*.pyc"))
        else:
            shutil.copy2(source, dest)
    else:
        try:
            os.symlink(source, dest, target_is_directory=source.is_dir())
        except OSError as exc:
            log(f"symlink failed ({exc}); falling back to copy: {dest}")
            if source.is_dir():
                shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store", "*.pyc"))
            else:
                shutil.copy2(source, dest)


def is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def shadow_hermes_duplicate_skills(hermes_skills: Path, dry_run: bool) -> int:
    """Hide non-repo Hermes skills whose `name:` collides with this repo bundle.

    The Pathway bundle is linked into Hermes as `pathway-<category>` symlinks.
    If an older copy of the same skill still exists elsewhere under
    `~/.hermes/skills`, bare `hermes -s <name>` can fail or load the wrong copy.

    Do NOT delete or move the old skill directory. Instead, rename only its
    `SKILL.md` to `SKILL.md.pathway-shadowed` and leave all references/scripts
    in place. Hermes only indexes files named exactly `SKILL.md`, so the repo
    copy becomes the sole active one while the original remains restorable.
    """
    if not hermes_skills.exists():
        return 0

    names = repo_skill_names()
    duplicate_files: list[tuple[str, Path]] = []
    for skill_md in sorted(hermes_skills.rglob("SKILL.md")):
        if is_under(skill_md, REPO_ROOT):
            continue
        name = read_skill_name(skill_md)
        if name and name in names:
            duplicate_files.append((name, skill_md))

    for name, skill_md in duplicate_files:
        shadowed = skill_md.with_name("SKILL.md.pathway-shadowed")
        if shadowed.exists():
            suffix = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            shadowed = skill_md.with_name(f"SKILL.md.pathway-shadowed-{suffix}")
        log(f"shadow duplicate Hermes skill '{name}': {skill_md} -> {shadowed}")
        if dry_run:
            continue
        skill_md.rename(shadowed)
    return len(duplicate_files)


def install_skills(copy: bool, dry_run: bool) -> dict[str, int]:
    counts = {"hermes_categories": 0, "hermes_duplicate_skills_shadowed": 0, "claude_skills": 0, "codex_skills": 0, "claude_commands": 0, "claude_agents": 0, "hermes_plugins": 0}

    # Hermes understands category/skill/SKILL.md, so link whole bundle categories.
    hermes_skills = Path(os.environ.get("HERMES_HOME", str(home_path(".hermes")))) / "skills"
    counts["hermes_duplicate_skills_shadowed"] = shadow_hermes_duplicate_skills(hermes_skills, dry_run)
    for category in category_dirs():
        link_or_copy(category, hermes_skills / f"pathway-{category.name}", copy, dry_run)
        counts["hermes_categories"] += 1

    # Claude and Codex skill libraries are flat, so flatten category+name.
    for category, skill in skill_dirs():
        flat_name = slug(f"pathway-{category}-{skill.name}")
        link_or_copy(skill, home_path(".claude", "skills", flat_name), copy, dry_run)
        counts["claude_skills"] += 1
        link_or_copy(skill, home_path(".codex", "skills", flat_name), copy, dry_run)
        counts["codex_skills"] += 1

    # Claude commands and agents should be native command/agent files too.
    commands_root = REPO_ROOT / "claude-commands"
    if commands_root.exists():
        for wrapper in sorted(p for p in commands_root.iterdir() if p.is_dir()):
            source = wrapper / "references" / "CLAUDE_COMMAND.md"
            if source.exists():
                link_or_copy(source, home_path(".claude", "commands", f"pathway-{wrapper.name}.md"), copy, dry_run)
                counts["claude_commands"] += 1

    agents_root = REPO_ROOT / "claude-agents"
    if agents_root.exists():
        for wrapper in sorted(p for p in agents_root.iterdir() if p.is_dir()):
            source = wrapper / "references" / "CLAUDE_AGENT.md"
            if source.exists():
                link_or_copy(source, home_path(".claude", "agents", f"pathway-{wrapper.name}.md"), copy, dry_run)
                counts["claude_agents"] += 1

    plugins_root = REPO_ROOT / "plugins"
    hermes_plugins = Path(os.environ.get("HERMES_HOME", str(home_path(".hermes")))) / "plugins"
    if plugins_root.exists():
        for plugin in sorted(p for p in plugins_root.iterdir() if p.is_dir() and not p.name.startswith(".")):
            link_or_copy(plugin, hermes_plugins / f"pathway-{plugin.name}", copy, dry_run)
            counts["hermes_plugins"] += 1

    return counts


def write_sync_wrapper(schedule: str, org_root: str | None, push: bool, dry_run: bool) -> Path:
    target = home_path(".pathway-skill-bundle", "sync-and-commit.sh")
    env_org = org_root or str(REPO_ROOT.parent)
    content = f"""#!/usr/bin/env bash
set -euo pipefail
REPO={str(REPO_ROOT)!r}
LOG_DIR="$REPO/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/share-sync-$(date +%Y%m%d).log"
export PATHWAY_ORG_ROOT={env_org!r}
{{
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] starting shared Pathway skill bundle sync"
  cd "$REPO"
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if [ -n "$(git remote 2>/dev/null | head -1)" ]; then
      git pull --ff-only || true
    fi
  fi
  python3 "$REPO/scripts/sync_skill_bundles.py" --commit --message "chore: sync bundled skills ($(date +%Y-%m-%d))"
  python3 "$REPO/scripts/install_bundled_skills.py" --no-schedule {('--copy' if False else '')}
  if [ {('1' if push else '0')} = 1 ] && git rev-parse --is-inside-work-tree >/dev/null 2>&1 && [ -n "$(git remote 2>/dev/null | head -1)" ]; then
    git push || true
  fi
  echo "[$(date '+%Y-%m-%dT%H:%M:%S%z')] done"
}} >> "$LOG" 2>&1
"""
    log(f"write sync wrapper: {target}")
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        target.chmod(0o755)
    return target


def install_crontab_block(wrapper: Path, schedule: str, marker_begin: str, marker_end: str, dry_run: bool) -> bool:
    if platform.system().lower().startswith("win"):
        log("skip crontab on Windows; run the wrapper from Task Scheduler instead")
        return False
    existing = run(["crontab", "-l"], check=False)
    current = existing.stdout if existing.returncode == 0 else ""
    lines = current.splitlines()
    cleaned: list[str] = []
    in_block = False
    for line in lines:
        if line.strip() == marker_begin:
            in_block = True
            continue
        if line.strip() == marker_end:
            in_block = False
            continue
        if not in_block:
            cleaned.append(line)
    block = [marker_begin, f"{schedule} {wrapper}", marker_end]
    new_text = "\n".join([*cleaned, *block]).strip() + "\n"
    log(f"install crontab schedule: {schedule} {wrapper}")
    if dry_run:
        return True
    cp = subprocess.run(["crontab", "-"], input=new_text, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if cp.returncode != 0:
        log("crontab install failed:\n" + cp.stdout)
        return False
    return True


def install_crontab(wrapper: Path, schedule: str, dry_run: bool) -> bool:
    return install_crontab_block(wrapper, schedule, MARKER_BEGIN, MARKER_END, dry_run)


def install_curator_crontab(schedule: str, dry_run: bool) -> bool:
    wrapper = REPO_ROOT / "scripts" / "curate-skill-bundle.sh"
    return install_crontab_block(wrapper, schedule, CURATOR_MARKER_BEGIN, CURATOR_MARKER_END, dry_run)


def main() -> int:
    ap = argparse.ArgumentParser(description="Connect Pathway bundled skills to Hermes, Claude, and Codex.")
    ap.add_argument("--copy", action="store_true", help="copy instead of symlink (symlink is default and recommended)")
    ap.add_argument("--dry-run", action="store_true", help="show actions without writing")
    ap.add_argument("--no-schedule", action="store_true", help="do not install/update the daily crontab sync")
    ap.add_argument("--no-curator", action="store_true", help="do not install/update the weekly Hermes skill curator crontab")
    ap.add_argument("--schedule", default=DEFAULT_SCHEDULE, help=f"cron expression for daily sync (default: {DEFAULT_SCHEDULE})")
    ap.add_argument("--curator-schedule", default=DEFAULT_CURATOR_SCHEDULE, help=f"cron expression for weekly curator (default: {DEFAULT_CURATOR_SCHEDULE})")
    ap.add_argument("--org-root", default=os.environ.get("PATHWAY_ORG_ROOT"), help="org root to scan during future syncs; default is repo parent")
    ap.add_argument("--push", action="store_true", help="daily sync also git push if a remote exists")
    args = ap.parse_args()

    ensure_git(REPO_ROOT)
    counts = install_skills(copy=args.copy, dry_run=args.dry_run)
    wrapper = write_sync_wrapper(schedule=args.schedule, org_root=args.org_root, push=args.push, dry_run=args.dry_run)
    scheduled = False if args.no_schedule else install_crontab(wrapper, args.schedule, dry_run=args.dry_run)
    curator_scheduled = False if args.no_curator else install_curator_crontab(args.curator_schedule, dry_run=args.dry_run)

    log("\nSummary:")
    for key, value in counts.items():
        log(f"  {key}: {value}")
    log(f"  repo: {REPO_ROOT}")
    log(f"  git_remote: {'yes' if has_remote(REPO_ROOT) else 'no'}")
    log(f"  daily_sync: {'installed' if scheduled else 'not installed'}")
    log(f"  weekly_curator: {'installed' if curator_scheduled else 'not installed'}")
    if not has_remote(REPO_ROOT):
        log("\nNo git remote configured. Auto-commit works locally; auto-pull/push needs a remote. Add one with: git remote add origin <url>")
    log("\nRestart Claude/Codex/Hermes or run Hermes /reload-skills to see new skills.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
