---
name: halftone-collage-poster
description: Generate a monochrome halftone collage poster background (1080×1920, white-bg + transparent PNG) from 4–7 local photos and a neighborhood/location name. Use when the user asks for a halftone collage, neighborhood poster, location poster background, or gives street photos plus a place name to turn into this poster style.
---

# Halftone Collage Poster (Phase 1 Skill)

`README.md` is the spec and single source of truth. This skill is the runtime
workflow: **you** (Claude) make the art-direction decisions and write a
`plan.json`; the deterministic renderer in `scripts/` does all pixel work and
enforces the hard rules; `scripts/qa.py` checks the README §6 checklist.

Requirements: Python ≥ 3.10 with `Pillow`, `numpy`, `opencv-python`. Fonts are
bundled in `assets/fonts/` (Libre Franklin Black, Inter ExtraLight).

## Inputs

- 4–7 photos (paths). Must yield 5–8 cutout elements.
- Location name (string). Slug defaults to a kebab-case of it.
- Output dir (default `<plan dir>/out/`).

## Workflow

### 1. Route references (keep context lean)
Read `references/INDEX.md` → **Quick Routing** only. Pick one row for the name
(word count / length) and at most one more for the composition you expect
(dark hero, vehicle base, bleed…). Open **2–4** images from
`references/01-final-clean/` — never `02-annotated-notes/` at runtime, never
all images. Borrow principles, not the exact silhouette, angle or lockup.

### 2. Survey photos
```bash
python scripts/grid_preview.py <photos...> --out <work>/grids
```
View each `*_grid.jpg` (EXIF-corrected, 0.05 grid, labels every 0.1).
Decide per README §4:
- **Hero** (one): the most iconic, irregular building — stepped roofline,
  murals, ornate cornice. Not a plain box.
- **Secondary** (20–35 % of mass): other buildings, bridges, storefronts, taxis, trucks.
- **Stickers** (5–20 %): street signs, local signage, lamps, signals, mailboxes.
- **Multi-cut**: slice one photo into 2–3 elements (sign vs. building; corridor
  left/right halves). Don't treat 1 photo = 1 element.
- **Even base**: plan which pieces form the bottom edge (a vehicle, a storefront
  row, a wide secondary) so their bottoms line up into one calm, roughly level
  baseline. Peaks and jutting signs belong at the top and sides, never pointing
  down into the bottom margin (that space is reserved for overlays).
- **Coarse dots**: the screen is 13+ px, so detail smaller than ~2 dot cells
  disappears. Favour subjects with big, simple forms (rooflines, window grids,
  arches, vehicle bodies, bold lettering) and give signs enough size.

### 3. Write `plan.json`
Polygons are in **normalized source coords** (0–1, origin top-left). Cut like
scissors: follow the subject loosely with straight segments, keep a sliver of
context (sky behind a roofline, sidewalk under a pedestrian). One deliberate
straight photo edge is fine; avoid pixel-tight tracing.

```jsonc
{
  "location": "SoHo", "slug": "soho", "seed": 11,
  "photos": {"s1": "../../samples/sample-1.jpg"},          // relative to plan file
  "elements": [
    {"id": "wedge", "role": "hero|secondary|sticker", "photo": "s1",
     "label": "what it is", "polygon": [[x,y], ...], "outline": 0}
  ],
  "placements": [   // 5–8 entries; plan-space px (auto-fitted later, ~1000 px tall collage)
    {"element": "wedge", "cx": 620, "cy": 700, "height": 960,
     "sx": 1, "sy": 1, "rot": 2, "shear": 0, "flip": false, "z": 2,
     "gamma": 1, "contrast": 1, "tone": 0}      // optional per-cutout tone fixes
  ],
  "layout": {"top": 230, "bottom": 460, "side": 36, "x_bias": 0, "bleed": null, "tighten": true,
             "even_bottom": true},
  "halftone": {"scale": 2.2, "angle": 45, "grain": 0.06},
  "washes": [
    {"style": "band", "asset": "auto|wash-01|wash-02", "flip": false, "cover": 0.12, "opacity": 0.7}
  ],
  "title": {
    "pieces": [{"text": "SOHO", "x": 0.44, "y": 0.84, "w": 0.55,
                "h_left": 0.07, "h_right": 0.115, "rise": 0.03}],
    "blur_angle": 29, "blur_len": 22, "tone": "auto|dark|light",
    "wash": false
  },
  "caption": {"anchor": "upper-right"}
}
```

Field notes:
- `height` sets uniform scale; `sx`/`sy` then distort non-uniformly. `rot` in
  degrees, + = counter-clockwise, ±90 max, hero ±15 max. `z` = stacking.
- **Reuse** (only when < 5 usable cutouts): same `element` in two placements,
  max 2 uses, and the duplicate must differ by flip, ≥ 15 % aspect, ≥ 10° rot,
  ≥ 1.2× scale or shear — the renderer refuses otherwise.
- `tighten` pulls pieces toward the hero until each overlaps the rest by ≥ 8 %.
  Then the whole collage + title is scaled so the bottom margin = `layout.bottom`
  and the top margin = `layout.top` (width-limited layouts get a larger top
  margin → make the arrangement taller/narrower if QA fails on top > 360).
- Washes and title pieces use **fractions of the collage bbox**: `x`, `w` of
  its width; `y`, `h_*`, `rise` of its height. Title `y` is the left end of the
  baseline; the baseline rises by `rise` to the right; letter height goes
  `h_left → h_right`. Pieces may extend past the bbox (title breaking the silhouette).
- **Halftone** `scale` = dot pitch as a multiple of the 6 px reference screen.
  Hard bounds 1.8–3.0 (10.8–18 px; out-of-range values are clamped with a
  warning). Default 2.2 (13.2 px); stay in 2.2–2.5. Go coarser only if ~80 % of
  the forms still read in the QA preview at phone size.
- **Collage tone** is muted medium-gray by default: local contrast is boosted
  at 1.5 and 5 dot cells (`local`, `local_wide`) and then everything is
  compressed into `tone_range` [0.24, 0.97], so shadows stay open dots (≤ ~78 %
  ink, never solid black). The title is rendered separately at full black;
  don't try to darken the collage to match it.
- **Bottom edge** (`even_bottom`, default on): the renderer takes the median
  bottom of the collage and scissor-trims anything more than 1.5 % of the
  collage height below it with a hard cut. It warns if this removes more than
  25 % of a piece. That means the plan should be recomposed (move pieces up or
  down), not left to the trim.
- **Washes = the torn-paper scans in `assets/wash/`** (never ellipses or
  blobs). `band` lays one asset along the bottom of the collage:
  - It is freely stretched to the collage width and flipped (`flip`), with
    `asset` either named or `"auto"` (picked by seed).
  - Its straight scan edges (bottom and sides) are pushed outside the
    silhouette, so only the real torn contour shows.
  - The assets are 100 % opaque, so opacity is always applied: 0.65–0.95,
    default 0.70, so the halftone softly shows through.
  - Its height is solved so the wash covers `cover` of the collage area
    (default 0.12).
  - **Hard cap: all washes together cover ≤ 15 %.** The band shrinks to fit
    whatever scraps already use.
  - Washes are clipped to the hard silhouette (zero alpha outside).
- Optional `scrap` washes: x, y, w, h (fractions of the bbox) plus `angle`.
  They are assembled from four real torn edges cut from the assets. They spend
  the same 15 % budget, so use them sparingly and never over signage you want
  legible.
- **Title buffer:** put the title low enough to sit on the bottom band (title
  `y` ≈ 0.9–0.95), so the paper is its readability buffer. Title
  `wash: "auto"` (off by default) adds an asset-edge scrap behind any title
  word that isn't on the band, but it eats the wash budget.
- New wash scans dropped into `assets/wash/*.png` (RGBA, torn paper on
  transparency) are picked up automatically. Specks and scanner lines are
  removed on load.

### Title recipes (README §5.5 adaptive layout)
| Name | Recipe (pieces) | Refs |
| --- | --- | --- |
| Short (≤ 5) | One piece, oversized; expanding (`h_left < h_right`) or receding perspective, or split the first letter into its own giant piece | SOHO-1/-3/-4 |
| Medium (6–9) | One piece upright (`rise 0`, equal heights) overlapping the collage base, or skew-taper (`rise 0.03–0.08`, `h_left > h_right`) | Bushwick-1…4 |
| Long (≥ 10) | Scale down; full-width skew-taper across the base, or upright under the collage | williamsburg-2/-3 |
| Multi-word | One piece per word: stacked (wide-flat line + tall-narrow line), opposing warps, or diagonal split across opposite corners | EastVillage-1…4 |

`tone: auto` switches to the inverted white→gray title only when the title sits
mostly on a very dark mass. `blur_angle` must be ±29, `blur_len` 15–25.
Omit `pieces` to get a sensible automatic layout from the name.

### Caption
The string `© 2026 - 3361. All rights reserved` is hardcoded in
`scripts/hcollage/constants.py`; never put it in the plan. Choose only placement:
`upper-right`, `upper-left`, `below-collage-right`, `under-title`
(`"angle": "title"` to follow a skewed title), `title-baseline-opposite`,
`corner-top-right`, `corner-bottom-right`, `corner-bottom-left`, or explicit
`{"x", "y", "angle"}` (centre, 1080×1920 px). It is auto-nudged into free
negative space. The caption is exempt from the safe-area margins.

### 4. Render
```bash
python scripts/grid_preview.py --plan <plan.json> --out <work>/cuts   # check polygons first
python scripts/render.py <plan.json>
```
Outputs `<slug>_white_bg.png`, `<slug>_transparent.png`, `<slug>_manifest.json`,
plus `debug/` (colour draft, gray, tone, ink, wash alpha).

### 5. QA loop (mandatory, max ~4 iterations)
```bash
python scripts/qa.py <out>/<slug>_manifest.json
```
Fix every `FAIL`, then **look at** `<slug>_qa_preview.png` (white-bg,
transparent over black / colour / checker, 1:1 halftone, title, caption) and
judge the VISUAL items yourself:
- Each landmark, building and sign recognizable through the dots? Faded or
  glare-washed signage → raise that placement's `gamma` (2–3) / `contrast`, or enlarge it.
- One cohesive, tightly locked, asymmetric mass — not a grid, not scattered,
  not all the same scale? A boxy silhouette → flip/rotate edge pieces, let a
  sign or lamp jut out as a peak *at the top or sides*.
- Bottom edge level and calm, with no piece poking down? Large steps
  (`spread` in the bottom-edge row) → move the high pieces down or the low ones up.
- Collage reads soft medium-gray while the title stays solid black? Bottom band
  reads as the torn-paper scan, sits along the bottom only, covers ≤ 15 %, and
  things under it are still softly visible?
- Title darker/heavier than the collage (or inverted over a dark mass),
  readable, not hiding the hero focal point?
- Transparent variant: no white boxes or hard straight wash edges on black/colour.

Common fixes: top margin > 360 → layout too wide (narrow it, make it taller);
hero share off → change hero `height` or cover it less; stickers > 20 % → shrink them;
bottom protrusion / heavy trim warning → raise the low piece or lower its neighbours;
a subject lost in the dots → enlarge it, or raise its placement `gamma`/`contrast`.

### 6. Report
Give both PNG paths, the QA table (PASS/FAIL per README checklist item), what
you checked visually, and any trade-offs (e.g. a sign only partly legible).

## Never
Colour, drop shadows, feathered cutout edges, scattered pieces, edge-to-edge
fills ignoring top/bottom space, symmetric/grid layouts, uniform element scale,
pieces jutting down into the bottom margin, ellipse/blob washes, solid-black
collage shadows, halftone dots outside 180–300 % of 6 px, an altered caption,
rectangular wash edges in the transparent PNG, or anything copied from
`references/02-annotated-notes/` (text, arrows, redlines).
