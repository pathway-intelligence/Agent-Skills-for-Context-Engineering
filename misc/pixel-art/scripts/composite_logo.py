#!/usr/bin/env python3
"""Composite a real brand SVG logo onto a generated character/sprite as a patch.

WHY THIS EXISTS
Asking a text-to-image model to "add this exact logo" is unreliable — it can
only approximate a described mark, never reproduce a real brand asset. To put a
FAITHFUL logo on a generated character, render the real SVG yourself and
alpha-composite it onto the source image BEFORE the pixel pass.

Workflow that produced this:
  1. Find the brand SVG in the codebase (search_files for *.svg under public/).
  2. Render it to a transparent PNG with cairosvg (NOT a guess from the model).
  3. Recolor every visible pixel to the brand hex so it reads on the garment
     (e.g. a light-green logo washes out on a white coat — force deep brand
     green). Preserve the original alpha so the mark's shape is untouched.
  4. Ask your vision tool for approximate paste coordinates + a safe patch width
     on the target image (e.g. "center of left-chest panel, px on a 1024 image,
     width that won't overlap buttons/neckerchief").
  5. alpha_composite at those coords, save, THEN run the pixel pass on the result.

NOTE: at coarse pixel-pass grids a small intricate logo gets abstracted. If the
logo must stay crisp AND you want the sprite look, composite the patch ON TOP of
the already-pixelated image at higher res instead of before the pass.

Deps: cairosvg + Pillow. Under PEP 668 use a throwaway venv:
  python3 -m venv /tmp/pxvenv && /tmp/pxvenv/bin/pip install -q cairosvg Pillow
  /tmp/pxvenv/bin/python composite_logo.py
"""
import io
import sys

import cairosvg
from PIL import Image


def composite_logo(
    base_path: str,
    svg_path: str,
    out_path: str,
    *,
    center_xy=(550, 500),   # from vision tool: center of target garment panel
    patch_w: int = 95,      # patch width in px on the base image
    recolor=(27, 67, 50),   # brand hex as RGB, e.g. #1B4332; None = keep original
):
    # Render SVG at 4x then downscale → crisp anti-aliased edges.
    png_bytes = cairosvg.svg2png(
        url=svg_path, output_width=patch_w * 4, output_height=patch_w * 4
    )
    logo = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    logo = logo.resize((patch_w, patch_w), Image.LANCZOS)

    if recolor is not None:
        px = logo.load()
        w, h = logo.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 0:                       # only recolor visible pixels
                    px[x, y] = (recolor[0], recolor[1], recolor[2], a)

    base = Image.open(base_path).convert("RGBA")
    cx, cy = center_xy
    tlx, tly = cx - patch_w // 2, cy - patch_w // 2
    base.alpha_composite(logo, (tlx, tly))      # logo's own alpha is the mask
    base.convert("RGB").save(out_path)
    print(f"SAVED: {out_path}  (patch at {(tlx, tly)} size {patch_w}px)")


if __name__ == "__main__":
    # Edit these or wire to argv as needed.
    composite_logo(
        base_path=sys.argv[1] if len(sys.argv) > 1 else "source.png",
        svg_path=sys.argv[2] if len(sys.argv) > 2 else "logo.svg",
        out_path=sys.argv[3] if len(sys.argv) > 3 else "branded.png",
    )
