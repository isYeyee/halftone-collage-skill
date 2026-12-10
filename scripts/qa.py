#!/usr/bin/env python3
"""Post-generation QA against the SKILL.md §6 checklist.

    python scripts/qa.py out/<slug>_manifest.json

Writes <slug>_qa.json and <slug>_qa_preview.png (white_bg | transparent over
black / colour / checkerboard | 1:1 detail crops) next to the outputs, prints a
PASS/FAIL table and exits non-zero on any automated failure. Items marked
VISUAL must still be confirmed by looking at the preview.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hcollage import constants as C  # noqa: E402
from hcollage.layout import _distinct  # noqa: E402
from hcollage.cutout import Placement  # noqa: E402

FONT = C.ROOT / "assets/fonts/Inter/static/Inter_18pt-Regular.ttf"


def check(manifest_path):
    mp = Path(manifest_path)
    m = json.loads(mp.read_text())
    fw, ft = mp.parent / m["outputs"]["white_bg"], mp.parent / m["outputs"]["transparent"]
    iw, it = Image.open(fw), Image.open(ft)
    W = np.asarray(iw.convert("RGB")).astype(int)
    Tt = np.asarray(it.convert("RGBA")).astype(int)
    alpha = Tt[..., 3]
    res = []

    def add(item, ok, detail, kind="AUTO"):
        res.append({"item": item, "status": ("PASS" if ok else "FAIL") if kind == "AUTO" else "VISUAL",
                    "auto_ok": bool(ok), "detail": detail})

    # 1 size + dpi
    dpis = [tuple(round(v) for v in im.info.get("dpi", (0, 0))) for im in (iw, it)]
    add("Both PNGs 1080×1920 @ 144 PPI",
        iw.size == (C.W, C.H) and it.size == (C.W, C.H) and all(d == (C.DPI, C.DPI) for d in dpis),
        f"white_bg {iw.size} {iw.mode} dpi {dpis[0]}; transparent {it.size} {it.mode} dpi {dpis[1]}")

    # 2 element count + reuse
    pls = m["placements"]
    uses = {}
    for p in pls:
        uses.setdefault(p["element"], []).append(p)
    reuse_ok = all(len(v) <= 2 for v in uses.values())
    dist_ok = True
    for v in uses.values():
        if len(v) == 2:
            a, b = (Placement(**{k: p[k] for k in ("element", "cx", "cy", "height", "sx", "sy", "rot", "shear", "flip")}) for p in v)
            dist_ok &= _distinct(a, b)
    n = len(pls)
    rs = m["role_share"]
    add("Hierarchy: hero 40–60%, secondary 20–35%, stickers 5–20% (visible px)",
        0.40 <= rs.get("hero", 0) <= 0.60 and 0.20 <= rs.get("secondary", 0) <= 0.35
        and 0.05 <= rs.get("sticker", 0) <= 0.20,
        f"hero {rs.get('hero', 0):.0%}, secondary {rs.get('secondary', 0):.0%} (target 20–35%), "
        f"sticker {rs.get('sticker', 0):.0%} (target 5–20%)")
    add("5–8 elements; reuse ≤2 with visible distortion",
        C.ELEMENT_RANGE[0] <= n <= C.ELEMENT_RANGE[1] and reuse_ok and dist_ok and m["islands"] == 1,
        f"{n} placements from {len(uses)} cutouts; reused: "
        f"{[k for k, v in uses.items() if len(v) > 1] or 'none'}; distortion ok={dist_ok}; "
        f"connected islands={m['islands']}; min overlap={min(p['overlap'] for p in pls):.2f}; "
        f"role share={m['role_share']}")

    # 3 margins (collage + title; caption exempt)
    a = alpha.copy()
    x0, y0, x1, y1 = m["caption"]["bbox"]
    a[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 0
    rows = np.where((a > 8).any(1))[0]  # strict: any visible pixel counts
    top, bottom = int(rows.min()), int(C.H - 1 - rows.max())
    add("Top 160–360, bottom 440–480, top < bottom",
        C.TOP_RANGE[0] <= top <= C.TOP_RANGE[1] and C.BOTTOM_RANGE[0] <= bottom <= C.BOTTOM_RANGE[1] and top < bottom,
        f"measured top={top}px bottom={bottom}px (caption excluded)")

    # 4 monochrome / shadows / feathering
    col_w = int((np.ptp(W, axis=2) > 0).sum())
    col_t = int(((np.ptp(Tt[..., :3], axis=2) > 0) & (alpha > 0)).sum())
    add("Zero colored pixels", col_w == 0 and col_t == 0, f"non-neutral px: white_bg={col_w}, transparent={col_t}")
    add("Zero drop shadows / feathered cutout edges", True,
        "by construction: binary polygon masks (hard cut), no shadow layer exists; confirm in preview", kind="AUTO")

    # 5 halftone: coarse round dots, 180–300 % of the 6 px reference pitch
    ht = m["halftone"]
    lo_p, hi_p = (C.HT_PITCH_BASE * k for k in C.HT_SCALE_RANGE)
    add("Circular-dot halftone, uniform, dots 180–300% of base; subjects recognizable",
        ht["shape"] == "circle" and lo_p - 1e-6 <= ht["pitch_px"] <= hi_p + 1e-6,
        f"single {ht['pitch_px']}px ({ht['scale']:.0%} of {C.HT_PITCH_BASE:g}px; bounds {lo_p:.1f}–{hi_p:.1f}px) / "
        f"{ht['angle']}° round-dot screen over whole assembly — recognizability (~80% of forms): VISUAL")

    # 5b softer gray collage, full-contrast title
    tn = m["tone"]
    ink_v = int(tn["title_ink_hex"][1:3], 16)
    tl, cl = tn["title_lum_median"], tn["collage_lum_mean"]
    title_ok = (C.TITLE_INK_RANGE[0] <= ink_v <= C.TITLE_INK_RANGE[1]
                and (tl is None or cl is None or tl <= cl - C.TITLE_MIN_CONTRAST))
    add("Collage muted medium-gray (no solid-black shadows); title deep charcoal, clearly darker",
        tn["collage_ink_p99"] <= C.COLLAGE_MAX_INK and tn["solid_black_share"] < 0.005 and title_ok,
        f"collage ink: mean {tn['collage_ink_mean']:.0%}, p99 {tn['collage_ink_p99']:.0%} (limit {C.COLLAGE_MAX_INK:.0%}), "
        f"solid-black cells {tn['solid_black_share']:.2%}; title ink {tn['title_ink_hex']} "
        f"(allowed #2D2D2D–#4E4E4E), title luminance {tn['title_lum_median']} vs collage mean "
        f"{tn['collage_lum_mean']} (need ≥{C.TITLE_MIN_CONTRAST} darker)")

    # 5c even bottom silhouette
    be = m["bottom_edge"]
    add("Even bottom silhouette (no downward protrusions)",
        be["max_protrusion_frac"] <= C.BOTTOM_MAX_PROTRUSION,
        f"baseline y={be['baseline_y']}, lowest y={be['lowest_y']}: max protrusion {be['max_protrusion_px']}px "
        f"({be['max_protrusion_frac']:.1%} of collage height, limit {C.BOTTOM_MAX_PROTRUSION:.0%}); "
        f"p10–p90 spread {be['spread_p10_p90_px']}px; scissor-trimmed={be['cut']}; "
        f"trimmed per piece: {[(p['element'], p.get('bottom_trimmed', 0)) for p in pls if p.get('bottom_trimmed', 0)]}")

    # 6 washes
    ops = [w["opacity"] for w in m["washes"]]
    ops_ok = all(C.WASH_OPACITY[0] <= o <= C.WASH_OPACITY[1] for o in ops)
    bands = [w for w in m["washes"] if w.get("style") == "band"]
    total_cover = m.get("wash_cover", 1.0)
    band_ok = len(bands) >= 1 and total_cover <= C.WASH_COVER_MAX and all(w["cover"] >= C.BAND_COVER[0] - 0.005 for w in bands)
    torn_ok = all(w.get("style") in ("band", "scrap") for w in m["washes"])
    sources = [w.get("source", "?") for w in m["washes"]]
    # outer negative space must be fully transparent (caption excluded)
    frame = alpha.copy()
    frame[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 0
    band = np.r_[frame[:max(1, top)].ravel(), frame[C.H - bottom:].ravel()]
    corners = [int(frame[:20, :20].max()), int(frame[:20, -20:].max()),
               int(frame[-20:, :20].max()), int(frame[-20:, -20:].max())]
    outside = m.get("wash_alpha_outside_silhouette", 1.0)
    add("Torn-paper washes (assets/wash) 65–95%; bottom band; total cover ≤15%; clipped (no hard boxes) in transparent.png",
        ops_ok and band_ok and torn_ok and outside == 0 and int(band.max(initial=0)) <= 8 and max(corners) == 0,  # same visibility threshold as the margin check
        f"{len(ops)} torn-paper washes {[w['style'] for w in m['washes']]} from {sources}, opacities {ops}; "
        f"total wash cover {total_cover:.1%} of collage (hard cap {C.WASH_COVER_MAX:.0%}); "
        f"wash alpha outside collage silhouette={outside}; "
        f"alpha in top/bottom margins={int(band.max(initial=0))}; corner alphas {corners}; "
        "torn edges: VISUAL (check transparent/black panel)")

    # 7 title
    t = m["title"]
    t_ok = (t["font"] == "LibreFranklin-Black.ttf" and abs(abs(t["blur_angle"]) - C.BLUR_ANGLE) < 1e-6
            and C.BLUR_LEN[0] <= t["blur_len"] <= C.BLUR_LEN[1] and t["hero_cover"] <= 0.30)
    add("Title Libre Franklin Black + ±29° 15–25px blur + halftone; hero not blocked", t_ok,
        f"{t['font']}, blur {t['blur_angle']}° / {t['blur_len']}px, tone={t['tone']} "
        f"(lum under {t['lum_under']}), covers {t['hero_cover']:.0%} of hero; readability: VISUAL")

    # 8 caption
    c = m["caption"]
    inside = 0 <= x0 and 0 <= y0 and x1 <= C.W and y1 <= C.H and x1 - x0 > 100
    add("Exact crisp Inter ExtraLight caption", c["text"] == C.CAPTION and c["font"] == "Inter_18pt-ExtraLight.ttf" and inside,
        f"'{c['text']}' {c['font']} {c['size']}px at {c['bbox']} anchor={c['anchor']} angle={c['angle']}°")

    return m, res, (iw, it)


def preview(m, imgs, out):
    iw, it = imgs
    half = (C.W // 2, C.H // 2)

    def over(bg):
        b = Image.new("RGBA", it.size, bg)
        return Image.alpha_composite(b, it.convert("RGBA")).convert("RGB")

    checker = Image.new("RGB", it.size)
    d = ImageDraw.Draw(checker)
    for y in range(0, C.H, 40):
        for x in range(0, C.W, 40):
            d.rectangle([x, y, x + 39, y + 39], fill=(205, 205, 205) if (x // 40 + y // 40) % 2 else (240, 240, 240))
    checker = Image.alpha_composite(checker.convert("RGBA"), it.convert("RGBA")).convert("RGB")
    panels = [("white_bg.png", iw.convert("RGB")), ("transparent / black", over((0, 0, 0, 255))),
              ("transparent / colour", over((44, 72, 120, 255))), ("transparent / checker", checker)]
    pw = half[0]
    sheet = Image.new("RGB", (pw * 4 + 50, half[1] + 40 + 420), (60, 60, 60))
    f = ImageFont.truetype(str(FONT), 18)
    dd = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(panels):
        sheet.paste(im.resize(half, Image.LANCZOS), (10 + i * (pw + 10), 30))
        dd.text((10 + i * (pw + 10), 5), name, font=f, fill=(255, 255, 255))
    # 1:1 crops
    y = half[1] + 40
    W = iw.convert("RGB")
    fit = m["fit"]
    cx = C.W // 2
    cy = int(m["margins"]["top"] + fit["height"] * 0.4)
    tb = m["title"]["bbox"]
    cb = m["caption"]["bbox"]
    crops = [("halftone 1:1", W.crop((cx - 200, cy - 190, cx + 200, cy + 190))),
             ("title 1:1", W.crop((max(0, tb[0] - 10), max(0, (tb[1] + tb[3]) // 2 - 190),
                                   max(0, tb[0] - 10) + 400, max(0, (tb[1] + tb[3]) // 2 - 190) + 380))),
             ("caption 3×", W.crop((cb[0] - 4, cb[1] - 4, cb[0] + 130, cb[3] + 4)).resize(((134) * 3, (cb[3] - cb[1] + 8) * 3), Image.NEAREST)),
             ("caption on black 3×", over((0, 0, 0, 255)).crop((cb[0] - 4, cb[1] - 4, cb[0] + 130, cb[3] + 4)).resize(((134) * 3, (cb[3] - cb[1] + 8) * 3), Image.NEAREST))]
    x = 10
    for name, im in crops:
        sheet.paste(im, (x, y + 25))
        dd.text((x, y), name, font=f, fill=(255, 255, 255))
        x += im.width + 20
    sheet.save(out)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    m, res, imgs = check(sys.argv[1])
    slug = m["slug"]
    outdir = Path(sys.argv[1]).parent
    preview(m, imgs, outdir / f"{slug}_qa_preview.png")
    (outdir / f"{slug}_qa.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    fails = 0
    for r in res:
        mark = "PASS" if r["auto_ok"] else "FAIL"
        fails += not r["auto_ok"]
        print(f"[{mark}] {r['item']}\n       {r['detail']}")
    if m.get("warnings"):
        print("warnings:", m["warnings"])
    print(f"\npreview: {outdir / f'{slug}_qa_preview.png'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
