#!/usr/bin/env python3
"""Import Claude-style local skills into Hermes user-local skills.

Usage examples:
  python scripts/import_claude_skills.py --source ~/.claude/skills --category imported-claude-global
  python scripts/import_claude_skills.py --source .claude/skills --category imported-claude-repo-root
  python scripts/import_claude_skills.py --source my-app/.claude/skills --category imported-claude-repo

The script copies each child skill directory or top-level markdown file into:
  ~/.hermes/skills/<category>/<normalized-name>/SKILL.md

It normalizes frontmatter to Hermes' required shape and copies supporting files.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9_-]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-_")
    return value[:64] or "claude-skill"


def has_frontmatter(text: str) -> bool:
    return text.startswith("---") and re.search(r"\n---\s*\n", text[3:]) is not None


def strip_frontmatter(text: str) -> str:
    if not has_frontmatter(text):
        return text
    match = re.search(r"\n---\s*\n", text[3:])
    assert match is not None
    return text[match.end() + 3 :].lstrip()


def extract_name_desc(text: str, fallback: str) -> tuple[str, str]:
    name = fallback
    desc = f"Imported Claude skill: {fallback}."
    if has_frontmatter(text):
        match = re.search(r"\n---\s*\n", text[3:])
        assert match is not None
        frontmatter = text[3 : match.start() + 3]
        name_match = re.search(r"^name:\s*[\"']?([^\"'\n#]+)", frontmatter, re.M)
        desc_match = re.search(r"^description:\s*[\"']?([^\"'\n#]+)", frontmatter, re.M)
        if name_match:
            name = name_match.group(1).strip()
        if desc_match:
            desc = desc_match.group(1).strip()
    else:
        heading = re.search(r"^#\s+(.+)$", text, re.M)
        if heading:
            name = heading.group(1).strip()
    return slugify(name), desc.replace('"', "'").replace("\n", " ")[:1024]


def candidate_main(directory: pathlib.Path) -> pathlib.Path | None:
    for filename in ("SKILL.md", "skill.md", "CLAUDE.md", "README.md"):
        path = directory / filename
        if path.exists() and path.is_file():
            return path
    markdown = [path for path in directory.glob("*.md") if path.is_file()]
    return markdown[0] if len(markdown) == 1 else None


def hermes_skill_content(name: str, desc: str, body: str) -> str:
    body = body.rstrip() or f"# {name}\n\nImported Claude skill.\n"
    return (
        "---\n"
        f"name: {name}\n"
        f"description: \"{desc}\"\n"
        "version: 1.0.0\n"
        "author: Claude import\n"
        "license: private\n"
        "metadata:\n"
        "  hermes:\n"
        "    tags: [imported, claude]\n"
        "---\n\n"
        f"{body}\n"
    )


def copy_supporting_files(src_dir: pathlib.Path, dst_dir: pathlib.Path, main: pathlib.Path) -> None:
    for item in src_dir.iterdir():
        if item.name in {".DS_Store"} or item.resolve() == main.resolve():
            continue
        target = dst_dir / item.name
        if item.is_dir():
            shutil.copytree(item, target, ignore=shutil.ignore_patterns(".DS_Store", "__pycache__"))
        elif item.is_file():
            shutil.copy2(item, target)


def import_directory(src_dir: pathlib.Path, dst_parent: pathlib.Path) -> dict | None:
    main = candidate_main(src_dir)
    if main is None:
        return None
    text = main.read_text(errors="replace")
    name, desc = extract_name_desc(text, src_dir.name)
    dst = dst_parent / name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    copy_supporting_files(src_dir, dst, main)
    (dst / "SKILL.md").write_text(hermes_skill_content(name, desc, strip_frontmatter(text)))
    return {"source": str(src_dir), "dest": str(dst), "name": name, "main": str(main)}


def import_markdown_file(src_file: pathlib.Path, dst_parent: pathlib.Path) -> dict:
    text = src_file.read_text(errors="replace")
    name, desc = extract_name_desc(text, src_file.stem)
    dst = dst_parent / name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "SKILL.md").write_text(hermes_skill_content(name, desc, strip_frontmatter(text)))
    return {"source": str(src_file), "dest": str(dst), "name": name, "main": str(src_file)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Claude skills directory, e.g. ~/.claude/skills or .claude/skills")
    parser.add_argument("--category", required=True, help="Hermes category under ~/.hermes/skills, e.g. imported-claude-global")
    args = parser.parse_args()

    source = pathlib.Path(args.source).expanduser().resolve()
    destination_parent = pathlib.Path.home() / ".hermes" / "skills" / args.category
    if not source.exists():
        raise SystemExit(f"Source does not exist: {source}")
    destination_parent.mkdir(parents=True, exist_ok=True)

    results = []
    for child in sorted(source.iterdir()):
        if child.name.startswith("."):
            continue
        if child.is_dir():
            result = import_directory(child, destination_parent)
        elif child.is_file() and child.suffix.lower() == ".md":
            result = import_markdown_file(child, destination_parent)
        else:
            result = None
        if result:
            results.append(result)

    print(json.dumps({"imported_count": len(results), "imports": results}, indent=2))


if __name__ == "__main__":
    main()
