#!/usr/bin/env python3
"""
render.py — helper for the /price-optimization skill.

Reads an HTML template and a JSON data file, substitutes placeholders, writes
the resulting HTML to a temp file, and shells out to Chrome headless to print
a PDF.

The template uses Python str.format() style placeholders ({restaurant_name},
{recommendations_html}, etc.). Any '{' and '}' that should be literal in the
template (e.g., CSS braces) must be doubled as '{{' and '}}'.

Usage
-----
    render.py --template <html-template> --data <data.json> --output <out.pdf>

The JSON must have keys matching every placeholder in the template. Missing
keys raise a KeyError so you notice before producing a half-baked PDF.

Returns 0 on success, non-zero on any error.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_chrome() -> str:
    for p in CHROME_PATHS:
        if os.path.exists(p):
            return p
    sys.stderr.write("render.py: cannot find Chrome/Chromium. Install Chrome or update CHROME_PATHS.\n")
    sys.exit(2)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--template", required=True, type=Path, help="Path to the HTML template")
    ap.add_argument("--data", required=True, type=Path, help="Path to the JSON data file")
    ap.add_argument("--output", required=True, type=Path, help="Output PDF path")
    args = ap.parse_args()

    if not args.template.exists():
        sys.stderr.write(f"render.py: template not found: {args.template}\n")
        return 2
    if not args.data.exists():
        sys.stderr.write(f"render.py: data not found: {args.data}\n")
        return 2

    template = args.template.read_text()
    data = json.loads(args.data.read_text())

    try:
        rendered = template.format(**data)
    except KeyError as e:
        sys.stderr.write(f"render.py: data is missing required placeholder: {e}\n")
        return 3
    except IndexError as e:
        sys.stderr.write(f"render.py: template has malformed positional placeholder ({e}); did you forget to escape '{{' as '{{{{'?\n")
        return 3

    # Write to a temp file Chrome can read.
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(rendered)
        tmp_path = Path(f.name)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    chrome = find_chrome()
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=2000",
        f"--print-to-pdf={args.output}",
        f"file://{tmp_path}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(f"render.py: chrome exited {proc.returncode}\n")
        sys.stderr.write(proc.stderr)
        return proc.returncode

    if not args.output.exists() or args.output.stat().st_size == 0:
        sys.stderr.write("render.py: PDF was not produced or is empty\n")
        return 4

    print(f"rendered: {args.output} ({args.output.stat().st_size:,} bytes)")
    try:
        tmp_path.unlink()
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
