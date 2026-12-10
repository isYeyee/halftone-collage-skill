#!/usr/bin/env python3
"""Make gridded previews of source photos so polygons can be authored in
normalized coordinates (0–1, origin top-left, EXIF orientation applied).

    python scripts/grid_preview.py samples/*.jpg --out work/grids
    python scripts/grid_preview.py --plan plan.json --out work/grids   # + overlays the plan's polygons
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = Path(__file__).resolve().parents[1] / "assets/fonts/Inter/static/Inter_18pt-Regular.ttf"
COLORS = [(255, 0, 80), (0, 200, 255), (255, 200, 0), (0, 255, 120), (200, 80, 255), (255, 120, 0), (255, 255, 255), (0, 120, 255)]


def grid(path, out, polys=(), long_side=1100, step=0.05):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    s = long_side / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    w, h = im.size
    d = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.truetype(str(FONT), 14)
    n = round(1 / step)
    for i in range(n + 1):
        v = i * step
        major = i % 2 == 0
        col = (255, 255, 0, 200) if major else (255, 255, 255, 90)
        d.line([(v * w, 0), (v * w, h)], fill=col, width=1)
        d.line([(0, v * h), (w, v * h)], fill=col, width=1)
        if major and 0 < i < n:
            d.text((v * w + 2, 2), f"{v:.1f}", font=f, fill=(255, 255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((2, v * h + 2), f"{v:.1f}", font=f, fill=(255, 255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    for k, (eid, pts) in enumerate(polys):
        c = COLORS[k % len(COLORS)]
        xy = [(x * w, y * h) for x, y in pts]
        d.polygon(xy, outline=c + (255,), fill=c + (50,), width=3)
        d.text(xy[0], eid, font=f, fill=c + (255,), stroke_width=2, stroke_fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    print(out, f"(source {Image.open(path).size}, exif-corrected)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photos", nargs="*")
    ap.add_argument("--plan")
    ap.add_argument("--out", default="work/grids")
    a = ap.parse_args()
    out = Path(a.out)
    if a.plan:
        plan = json.loads(Path(a.plan).read_text())
        base = Path(a.plan).resolve().parent
        for pid, p in plan["photos"].items():
            pp = Path(p) if Path(p).is_absolute() else (base / p if (base / p).exists() else Path(p))
            polys = [(e["id"], e["polygon"]) for e in plan["elements"] if e["photo"] == pid]
            grid(pp, out / f"{pid}_cuts.jpg", polys)
    for p in a.photos:
        grid(Path(p), out / f"{Path(p).stem}_grid.jpg")
    if not a.plan and not a.photos:
        sys.exit("give photos or --plan")


if __name__ == "__main__":
    main()
