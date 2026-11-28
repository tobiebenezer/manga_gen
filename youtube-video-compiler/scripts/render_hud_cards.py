#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pillow>=10.0.0",
# ]
# ///
"""
Render every [ON-SCREEN / QUANT LEDGER] / [ON-SCREEN / SYSTEM UI] cue from
production_manifest.json into crisp, translucent dark-obsidian diegetic HUD PNGs
(1920x1080 for long-form and 1080x1920 for vertical Shorts) with zero AI text typos.
"""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
]
FONT_CANDIDATES_MONO = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
]


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_hud(label: str, text: str, out_path: Path, vertical: bool = False) -> None:
    w, h = (1080, 1920) if vertical else (1920, 1080)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Choose crimson accent for alerts/defaults/warnings, gold accent for ledger/profit
    low = text.lower()
    is_alert = any(k in low for k in ["missing", "default", "frozen", "red gate", "margin call", "wipe", "deficit", "collapsed", "penalty", "debt"])
    accent = (232, 68, 76, 255) if is_alert else (238, 192, 84, 255)
    glow = (232, 68, 76, 55) if is_alert else (238, 192, 84, 55)

    # Split pipe-separated metrics into crisp rows
    clean_text = text.replace("**", "").replace("`", "")
    fields = [f.strip() for f in clean_text.split("|") if f.strip()]
    wrapped_rows: list[str] = []
    wrap_w = 34 if vertical else 58
    for f in fields:
        wrapped_rows.extend(textwrap.wrap(f, width=wrap_w) or [f])
    if not wrapped_rows:
        wrapped_rows = [label or "SYSTEM UPDATE"]

    title_font = load_font(FONT_CANDIDATES_BOLD, 24 if not vertical else 26)
    body_font = load_font(FONT_CANDIDATES_MONO, 27 if not vertical else 28)

    pad_x = 34
    pad_y = 22
    line_h = 38 if not vertical else 42
    header_h = 36

    card_w = (w - 110) if vertical else min(1160, max(680, max(len(r) for r in wrapped_rows) * 18 + pad_x * 2 + 24))
    card_h = pad_y * 2 + header_h + len(wrapped_rows) * line_h + 10

    # Place cleanly in bottom-third safe zone so central character art stays unobstructed
    x0 = (w - card_w) // 2
    y0 = (h - card_h - 190) if vertical else (h - card_h - 54)
    x1, y1 = x0 + card_w, y0 + card_h

    # Soft outer glow + obsidian glass background
    draw.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], radius=16, fill=glow)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=14, fill=(10, 13, 20, 224), outline=accent, width=3)

    # Left vertical accent bar
    draw.rounded_rectangle([x0 + 10, y0 + 14, x0 + 18, y1 - 14], radius=4, fill=accent)

    # Header badge
    badge_text = f"◆  {label.upper()}"
    draw.text((x0 + pad_x, y0 + pad_y - 4), badge_text, font=title_font, fill=accent)
    draw.line([(x0 + pad_x, y0 + pad_y + 30), (x1 - pad_x, y0 + pad_y + 30)], fill=(255, 255, 255, 48), width=1)

    # Metric rows
    cy = y0 + pad_y + header_h + 6
    for row in wrapped_rows:
        draw.text((x0 + pad_x, cy), row, font=body_font, fill=(244, 246, 250, 255))
        cy += line_h

    img.save(out_path, "PNG")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render diegetic HUD ledger PNG overlays.")
    parser.add_argument("story_dir", type=Path)
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    manifest = json.loads((prod_dir / "production_manifest.json").read_text(encoding="utf-8"))
    hud_dir = prod_dir / "assets" / "hud"
    hud_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for part in manifest["parts"]:
        for h in part["huds"]:
            render_hud(h["label"], h["text"], hud_dir / f"{h['id']}.png", vertical=False)
            count += 1
    if manifest.get("teaser_short"):
        for h in manifest["teaser_short"]["huds"]:
            render_hud(h["label"], h["text"], hud_dir / f"{h['id']}.png", vertical=True)
            count += 1

    print(json.dumps({"status": "ok", "rendered_hud_cards": count, "output_dir": str(hud_dir)}, indent=2))


if __name__ == "__main__":
    main()
