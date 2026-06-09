---
name: pixel-art
description: "Pixel art w/ era palettes (NES, Game Boy, PICO-8)."
version: 2.0.0
author: dodo-reach
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [creative, pixel-art, arcade, snes, nes, gameboy, retro, image, video]
    category: creative
    credits:
      - "Hardware palettes and animation loops ported from Synero/pixel-art-studio (MIT) — https://github.com/Synero/pixel-art-studio"
---

# Pixel Art

Convert any image into retro pixel art, then optionally animate it into a short
MP4 or GIF with era-appropriate effects (rain, fireflies, snow, embers).

Two scripts ship with this skill:

- `scripts/pixel_art.py` — photo → pixel-art PNG (Floyd-Steinberg dithering)
- `scripts/pixel_art_video.py` — pixel-art PNG → animated MP4 (+ optional GIF)

Each is importable or runnable directly. Presets snap to hardware palettes
when you want era-accurate colors (NES, Game Boy, PICO-8, etc.), or use
adaptive N-color quantization for arcade/SNES-style looks.

## When to Use

- User wants retro pixel art from a source image
- User asks for NES / Game Boy / PICO-8 / C64 / arcade / SNES styling
- User wants a short looping animation (rain scene, night sky, snow, etc.)
- Posters, album covers, social posts, sprites, characters, avatars

## Workflow

Before generating, confirm the style with the user. Different presets produce
very different outputs and regenerating is costly.

### Step 1 — Offer a style

Call `clarify` with 4 representative presets. Pick the set based on what the
user asked for — don't just dump all 14.

Default menu when the user's intent is unclear:

```python
clarify(
    question="Which pixel-art style do you want?",
    choices=[
        "arcade — bold, chunky 80s cabinet feel (16 colors, 8px)",
        "nes — Nintendo 8-bit hardware palette (54 colors, 8px)",
        "gameboy — 4-shade green Game Boy DMG",
        "snes — cleaner 16-bit look (32 colors, 4px)",
    ],
)
```

When the user already named an era (e.g. "80s arcade", "Gameboy"), skip
`clarify` and use the matching preset directly.

### Step 2 — Offer animation (optional)

If the user asked for a video/GIF, or the output might benefit from motion,
ask which scene:

```python
clarify(
    question="Want to animate it? Pick a scene or skip.",
    choices=[
        "night — stars + fireflies + leaves",
        "urban — rain + neon pulse",
        "snow — falling snowflakes",
        "skip — just the image",
    ],
)
```

Do NOT call `clarify` more than twice in a row. One for style, one for scene if
animation is on the table. If the user explicitly asked for a specific style
and scene in their message, skip `clarify` entirely.

### Step 3 — Generate

Run `pixel_art()` first; if animation was requested, chain into
`pixel_art_video()` on the result.

**"From scratch" requests (no source image).** This skill transforms an
EXISTING image into pixel art — it does not draw from a blank canvas. When the
user wants a character/mascot "from scratch", the pipeline is two stages:
generate a high-res source first (image_gen tool, or a delegated subagent that
has it, or curl → an image API like gpt-image-1), THEN pixelate that source.
Nail the source's character/composition before pixelating — garbage in, garbage
out, and pixelation amplifies a weak base. Pin down the brief explicitly with
the user (subject, expression, framing bust-vs-full-body, props, accent colors —
pull brand hex straight from the codebase/CSS rather than eyeballing) so the
costly generation step runs once.

## Two Different Jobs: "Pixelate a Photo" vs "Make a Mascot Sprite"

This skill's pipeline is a photo→blocks GRINDER (quantize + dither + downscale).
It is excellent at giving an existing image a retro crunch. It is **incapable**
of synthesizing clean Pokémon/mascot-style sprite art (bold outlines, flat
cel-shading, big readable shapes) from a photorealistic source — there is no
artist hand-placing blocks, it just quantizes whatever you feed it. Garbage in,
garbage out.

So first decide which job the user actually wants:

1. **Retro-crunch an existing image** → run `pixel_art()` on their source with
   an appropriately COARSE block (see Pitfalls). Done.

2. **Mascot / sprite / "Pokémon-style" / "cute character" look** → the source
   itself must be DESIGNED as a sprite. Workflow:
   a. Generate the source with an image model using a prompt that explicitly
      asks for: "clean video-game mascot sprite, BOLD thick black outline, FLAT
      cel-shaded coloring (simple shadow blocks, no gradients, no photorealism,
      no texture), [chibi: big head + small stubby body], simple flat solid
      background, lots of empty space, official sprite-sheet quality."
   b. THEN do a LIGHT pixel pass to lock the grid: use `preset="snes"`
      (32 colors, less contrast crush) over `arcade` — snes preserves flat
      cel-shading; arcade crushes it. Use a coarse-ish block (12-16 on a
      1024px source) so blocks are visible but outlines survive.
   c. Often the raw generated sprite (no pixel pass at all) is already the
      cleanest mascot — offer that as an option too.

   Generating multiple block grains (e.g. 85px / 64px / 48px) from the SAME
   source is free — only regenerating the source costs an image-gen call. Offer
   grains to the user without re-paying for generation.

3. **Brand a generated character with a REAL logo** → don't ask the image model
   to invent the logo (it only approximates). Render the actual brand SVG with
   cairosvg, recolor it to the brand hex, and alpha-composite it onto the source
   before the pixel pass. See `scripts/composite_logo.py` (re-runnable). Get the
   paste coordinates + safe patch width from your vision tool ("center of
   left-chest panel on a 1024px image, width that won't overlap buttons").

### Generating the source when no `image_gen` tool is exposed

`image_gen` may be enabled in config yet NOT loaded into the current session's
toolset. Don't fake a placeholder. Working fallbacks, in order:
1. `delegate_task` to a subagent with `toolsets=["image_gen", ...]`.
2. Direct API call — e.g. curl/urllib → OpenAI `gpt-image-1`
   (`POST /v1/images/generations`, save `data[0].b64_json` base64 → PNG).
   Build the request JSON in a Python script (NOT a bash one-liner — colons in
   inline JSON get word-split and mangled by the shell). Verify the key works
   first with `GET /v1/models/gpt-image-1`.
Aux `vision` failing with a 404 about a model that doesn't exist on the provider
means `auxiliary.vision.model` is unset and the main model name leaks through —
fix: `hermes config set auxiliary.vision.model gpt-4o` (provider openai) and
start a fresh session.



| Preset | Era | Palette | Block | Best for |
|--------|-----|---------|-------|----------|
| `arcade` | 80s arcade | adaptive 16 | 8px | Bold posters, hero art |
| `snes` | 16-bit | adaptive 32 | 4px | Characters, detailed scenes |
| `nes` | 8-bit | NES (54) | 8px | True NES look |
| `gameboy` | DMG handheld | 4 green shades | 8px | Monochrome Game Boy |
| `gameboy_pocket` | Pocket handheld | 4 grey shades | 8px | Mono GB Pocket |
| `pico8` | PICO-8 | 16 fixed | 6px | Fantasy-console look |
| `c64` | Commodore 64 | 16 fixed | 8px | 8-bit home computer |
| `apple2` | Apple II hi-res | 6 fixed | 10px | Extreme retro, 6 colors |
| `teletext` | BBC Teletext | 8 pure | 10px | Chunky primary colors |
| `mspaint` | Windows MS Paint | 24 fixed | 8px | Nostalgic desktop |
| `mono_green` | CRT phosphor | 2 green | 6px | Terminal/CRT aesthetic |
| `mono_amber` | CRT amber | 2 amber | 6px | Amber monitor look |
| `neon` | Cyberpunk | 10 neons | 6px | Vaporwave/cyber |
| `pastel` | Soft pastel | 10 pastels | 6px | Kawaii / gentle |

Named palettes live in `scripts/palettes.py` (see `references/palettes.md` for
the complete list — 28 named palettes total). Any preset can be overridden:

```python
pixel_art("in.png", "out.png", preset="snes", palette="PICO_8", block=6)
```

## Scene Catalog (for video)

| Scene | Effects |
|-------|---------|
| `night` | Twinkling stars + fireflies + drifting leaves |
| `dusk` | Fireflies + sparkles |
| `tavern` | Dust motes + warm sparkles |
| `indoor` | Dust motes |
| `urban` | Rain + neon pulse |
| `nature` | Leaves + fireflies |
| `magic` | Sparkles + fireflies |
| `storm` | Rain + lightning |
| `underwater` | Bubbles + light sparkles |
| `fire` | Embers + sparkles |
| `snow` | Snowflakes + sparkles |
| `desert` | Heat shimmer + dust |

## Invocation Patterns

### Python (import)

```python
import sys
sys.path.insert(0, "/home/teknium/.hermes/skills/creative/pixel-art/scripts")
from pixel_art import pixel_art
from pixel_art_video import pixel_art_video

# 1. Convert to pixel art
pixel_art("/path/to/photo.jpg", "/tmp/pixel.png", preset="nes")

# 2. Animate (optional)
pixel_art_video(
    "/tmp/pixel.png",
    "/tmp/pixel.mp4",
    scene="night",
    duration=6,
    fps=15,
    seed=42,
    export_gif=True,
)
```

### CLI

```bash
cd /home/teknium/.hermes/skills/creative/pixel-art/scripts

python pixel_art.py in.jpg out.png --preset gameboy
python pixel_art.py in.jpg out.png --preset snes --palette PICO_8 --block 6

python pixel_art_video.py out.png out.mp4 --scene night --duration 6 --gif
```

## Pipeline Rationale

**Pixel conversion:**
1. Boost contrast/color/sharpness (stronger for smaller palettes)
2. Posterize to simplify tonal regions before quantization
3. Downscale by `block` with `Image.NEAREST` (hard pixels, no interpolation)
4. Quantize with Floyd-Steinberg dithering — against either an adaptive
   N-color palette OR a named hardware palette
5. Upscale back with `Image.NEAREST`

Quantizing AFTER downscale keeps dithering aligned with the final pixel grid.
Quantizing before would waste error-diffusion on detail that disappears.

**Video overlay:**
- Copies the base frame each tick (static background)
- Overlays stateless-per-frame particle draws (one function per effect)
- Encodes via ffmpeg `libx264 -pix_fmt yuv420p -crf 18`
- Optional GIF via `palettegen` + `paletteuse`

## Dependencies

- Python 3.9+
- Pillow — `pip install Pillow`
- ffmpeg on PATH (only needed for video — Hermes installs package this)

**PEP 668 on macOS / modern Debian:** a bare `pip install Pillow` against the
system Python fails with `error: externally-managed-environment`. Do NOT pass
`--break-system-packages`. Instead spin up a throwaway venv and run the skill's
scripts through it — the venv interpreter has Pillow, the system one does not:

```bash
python3 -m venv /tmp/pxvenv && /tmp/pxvenv/bin/pip install -q Pillow
cd /path/to/skills/creative/pixel-art/scripts
/tmp/pxvenv/bin/python pixel_art.py in.png out.png --preset arcade
```

## Pitfalls

- Pallet keys are case-sensitive (`"NES"`, `"PICO_8"`, `"GAMEBOY_ORIGINAL"`).
- Very small sources (<100px wide) collapse under 8-10px blocks. Upscale the
  source first if it's tiny.
- **Block size must be tuned to SOURCE resolution, not used blindly.** The
  default 8px block on a 1024px source = 128 logical pixels across, which reads
  as "a photo with crunchy resolution," NOT real pixel art. Real pixel art lives
  at a COARSE logical grid: roughly 40-90 px across the whole image. Compute
  `block = source_width / target_logical_px`. For a 1024px source: block=12 →
  ~85px (subtle), block=16 → 64px (classic sprite), block=21 → ~48px (chunky),
  block=32 → 32px (super-chunky icon). If a user says "that's not pixel art,
  that's just art pixelified" — your block is too small. Go coarser.
- Fractional `block` or `palette` will break quantization — keep them positive ints.
- Animation particle counts are tuned for ~640x480 canvases. On very large
  images you may want a second pass with a different seed for density.
- `mono_green` / `mono_amber` force `color=0.0` (desaturate). If you override
  and keep chroma, the 2-color palette can produce stripes on smooth regions.
- `clarify` loop: call it at most twice per turn (style, then scene). Don't
  pepper the user with more picks.
- Re-grinding the SAME source through a different preset is essentially free —
  no regeneration cost. So when reviewing output with the user, separate the two
  questions: is the SOURCE character right (if not, regenerate the source), or
  is only the pixel FLAVOR off (if so, just re-run a different preset on the
  existing source). Don't regenerate a good source just to try `snes` vs `arcade`.
- **Character iteration is normal and cheap to manage well.** Mascot briefs
  drift across turns ("give her a ladle", "make it a girl", "younger"). Keep the
  image-gen call in a small standalone script that builds the JSON prompt
  natively (NOT a bash one-liner — colons in inline JSON get word-split and
  mangled by the shell). For each tweak, `patch` only the changed prompt lines
  AND bump the output path (e.g. `patty_source.png` -> `patty_ladle_source.png`
  -> `patty_young_source.png`) so every previous keeper survives and the user
  can compare. Fix pronouns when you flip gender. After each regen, re-run the
  two chosen block grains so the user always has source + 2 pixel options.

## Verification

- PNG is created at the output path
- Clear square pixel blocks visible at the preset's block size
- Color count matches preset (eyeball the image or run `Image.open(p).getcolors()`)
- Video is a valid MP4 (`ffprobe` can open it) with non-zero size

## Attribution

Named hardware palettes and the procedural animation loops in `pixel_art_video.py`
are ported from [pixel-art-studio](https://github.com/Synero/pixel-art-studio)
(MIT). See `ATTRIBUTION.md` in this skill directory for details.
