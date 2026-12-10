---
name: halftone-collage-poster
description: Generate a monochrome halftone collage poster background (1080×1920, white-bg + transparent PNG) from 4–7 local photos and a neighborhood/location name. Use when the user asks for a halftone collage, neighborhood poster, location poster background, or gives street photos plus a place name to turn into this poster style.
---

# Halftone Collage Poster

This file is the **single source of truth** for Claude. Part A is the design
spec (the rules every poster must follow). Part B is the runtime workflow:
**you** (Claude) make the art-direction decisions and write a `plan.json`, the
deterministic renderer in `scripts/` does all the pixel work and enforces the
hard rules, and `scripts/qa.py` checks the §6 checklist. `README.md` is the
human-facing introduction and is not needed at runtime.

Requirements: Python ≥ 3.10 with the packages in `requirements.txt` (Pillow,
numpy, opencv-python, scipy). Fonts are bundled in `assets/fonts/`.

---

## Part A — Spec

### §1 Overview & Roadmap

A monochrome halftone collage poster background generator. Given **4–7 local photos** and a **neighborhood/location name**, the system extracts visual elements, composes a dense asymmetric collage, applies unified halftone and typography treatments, and exports two PNG variants.

- **Phase 1 (Current):** Build as a reusable Claude Code **Skill** (`SKILL.md` + `references/`).
- **Phase 2 (Target):** Evolve into a standalone automated generator tool (CLI / script / web app) using this spec (Part A of this file) as the single source of truth.

### §2 Input / Output Contract

#### Inputs

| Input | Requirement | Edge-Case Handling |
| --- | --- | --- |
| **Source Photos** | 4–7 user-uploaded images | Must yield **5–8 independent cutout elements** total (see §4). |
| **Location Name** | Text string (neighborhood/area) | Adaptive sizing & non-uniform distortion rules apply (see §5, step 5). |

#### Outputs (2 PNG Variants per Run)

1. **With Background (`<slug>_white_bg.png`)**: Flattened PNG on a pure white (`#FFFFFF`) canvas.
2. **Transparent Background (`<slug>_transparent.png`)**: PNG with the `#FFFFFF` base canvas removed (transparent alpha channel).
    - **Wash Clipping Requirement:** Clip the `65%–95%` white/light-gray washes to the collage silhouette mask (or apply soft feathered alpha falloff) so no hard rectangular white edges appear when placed over dark or colored backgrounds.
    - **Clean Alpha:** Keep the outer negative space fully transparent while preserving crisp edges on cutouts, halftone dots, display title, and micro-caption.

### §3 Canvas & Technical Specs

- **Dimensions:** `1080 × 1920 px` (standard Instagram Story 9:16)
- **Resolution:** `144 PPI`
- **Color Mode:** Strictly monochrome (black, white, halftone grays); `#FFFFFF` base background (white-bg variant); **zero accent colors**.
- **Safe Area Margins (Strictly Enforced):**
    - **Top margin:** `160–360 px`
    - **Bottom margin:** `440–480 px`
    - Top margin must always be noticeably smaller than the bottom margin to leave calm, open space at the bottom for future overlay elements.
    - **Even bottom silhouette:** The collage's bottom edge must form a relatively even, balanced baseline. No cutout may jut or poke far downward into the bottom margin. Compose the base so the bottoms line up; residual protrusions (more than `1.5%` of collage height below the median bottom edge) are trimmed with a hard scissor cut.
    - Horizontal margins/bleeds are flexible (mostly floating with margins on all four sides; occasionally bleeding off one side if visually balanced).
- **Fonts (bundle locally in `assets/fonts/` for deterministic rendering):**
    - Display Title: `Libre Franklin` — **Black**
    - Micro-Caption: `Inter` — **ExtraLight**

### §4 Subject Selection, Cutout & Element Logic

#### Element Count & Reuse Policy

- Target **5–8 independent cutout elements** per poster.
- **Multi-Cutting & Recombining:** Do not treat 1 photo = 1 asset. Slice a single photo into 2–3 separate elements (e.g., separating a `STOP` sign from its background building, or splitting a street corridor into left/right halves and swapping them to flip a "high-sides, low-center" silhouette into a "high-center, low-sides" peak).
- **Fallback Reuse Rule:** If fewer than 5 usable elements can be extracted, existing elements may be reused under two strict conditions:
    1. Each element may be used **at most 2 times** total.
    2. Every reused duplicate **must be visibly transformed/distorted** (non-uniform stretch/compress, horizontal flip, scale change, or rotation)—never copy-pasted identically.

#### Hierarchy & Scale

- **Hero Element (40–60% of collage mass):** Prioritize 1 iconic, irregular, character-rich building (murals/graffiti, stepped rooflines, distinctive facades) over plain generic buildings.
- **Secondary Structures (20–35%):** Bridges, murals, storefronts, taxis, food trucks.
- **Sticker-Like Supporting Details (5–20%):** Street signs (`E 21 St`, `STOP`), local landmarks/signage (`Domino Sugar`), vintage cars, mailboxes, streetlamps, sticker-covered utility posts.

#### Cutout Style & Transform Rules

- **Hard-Edged, Complete Cutouts:** Always use crisp, hard edges (no feathering). Retain small bits of natural context (a sliver of sidewalk, passing pedestrians, slight backing behind lettering) so cutouts feel organic rather than stiff.
- **Non-Uniform Distortion:** Freely stretch, compress, or flip cutouts non-uniformly to fill compositional gaps and intentionally break photographic realism.
- **Rotation:** Unrestricted up to `±90°` (hero stays closer to upright; supporting pieces tilt more freely).
- **Dense Overlap:** Tightly lock elements together into one cohesive asymmetric mass (e.g., bridge cutting across a building's lower half; food truck overlapping a mural).

### §5 Rendering Pipeline (Layer Order: Bottom → Top)

Execute in this exact layer order:

1. **Base Canvas:** Pure white `#FFFFFF` (omitted in the transparent PNG variant).
2. **Color Cutout Assembly:** Composite hero + overlapping/underlapping secondary and sticker elements inside the vertical safe area (`top: 160–360 px`, `bottom: 440–480 px`).
3. **Unified Monochrome Halftone:** Convert the entire assembled collage uniformly into **coarse monochrome circular-dot halftone**.
    - **Dot Shape:** Circular dots.
    - **Dot Size:** Bold, coarse print texture at **`200%–300%`** of the `~6 px` reference screen pitch. Default `~220%` (`13.2 px`), sweet spot `220%–250%`. **Hard bounds: never below `180%` (`10.8 px`), never above `300%` (`18 px`).**
    - **Coarseness Guardrail:** Within those bounds, keep roughly **80% of subject forms clearly recognizable** (boost local contrast rather than global contrast).
    - **Tone:** Soft, muted **medium-gray** collage. Reduce contrast and lift harsh pure-black shadows before screening so that the darkest areas stay as open dots (no solid black). This applies to the collage only; the display title is handled in step 5.
4. **Softening Washes:** Layer semi-transparent white / light-gray washes (**opacity `65%–95%`**) over the halftone collage—especially along lower/side edges to soften transitions and **underneath the display title** as a readability buffer. For the transparent PNG variant, clip washes to the collage mask (or feather edges smoothly) to prevent hard white boxes.
    - **Torn-Paper Shapes Only:** Every wash is hand-torn paper in the style of the scans in `assets/wash/`. Either use those assets directly (freely scaled, non-uniformly stretched or compressed, flipped or rotated to fit) or generate shapes closely matching them. Never build washes from arranged or overlapping ellipses.
    - **Opacity:** The `assets/wash/` files are **100% opaque**; always reduce their opacity when compositing (within `65%–95%`) so the halftone collage softly shows through.
    - **Bottom Wash & Coverage Cap:** Position the wash along the bottom edge of the collage to lightly soften the lower transition. **Hard limit: washes cover no more than `15%` of the collage area.** Place the display title over the bottom wash when it needs a readability buffer.
5. **Display Title (Location Name):**
    - **Font:** `Libre Franklin Black`.
    - **Effect Chain:** Apply **Motion Blur** (angle **`±29°`**, offset/distance **`15–25 px`**) → **Halftone** for a gritty spray-painted texture.
    - **Contrast:** Significantly darker and heavier than the collage (or occasionally inverted to light white-to-gray when placed over a very dark architectural mass). Render the dark title in **deep charcoal**, not pure black: ink `#2D2D2D`–`#4E4E4E` (default `#3C3C3C`), so it sits with the muted gray collage instead of looking harsh or pasted on. It must still read **clearly darker** than the collage (letter cores at least `0.25` darker in luminance than the collage's mean), so the name stays effortlessly legible and anchors the composition.
    - **Adaptive Layout & Non-Uniform Typography:**
        - *Long single word:* Scale down font size to fit cleanly.
        - *Long multi-word name:* Split across multiple lines / diagonal layout (reference: *East Village*).
        - *Short name:* Scale up and/or apply non-uniform stretch/distortion to anchor visual weight.
        - Placement and distortion are flexible (upright, tilted, skewed, perspective-tapered, stretched/compressed—non-uniform scaling allowed). Slightly overlap the collage edge without completely obscuring the hero focal point.
6. **Micro-Caption (Hardcoded):**
    - **Exact String:** `© 2026 - 3361. All rights reserved` *(Fixed constant—never alter year, number, or wording.)*
    - **Font & Treatment:** `Inter ExtraLight`, tiny, razor-sharp, **zero texture / blur / halftone**.
    - **Placement:** Negative space (tucked near title, upper-right, or far canvas corner) to counterbalance the collage silhouette.

### §6 Hard Constraints (Never Do) & QA Checklist

#### Never Do

- Never use any color (strictly monochrome).
- Never use drop shadows.
- Never use soft or feathered cutout edges.
- Never scatter cutouts apart without tight overlapping.
- Never fill the canvas edge-to-edge without respecting top/bottom white space.
- Never use perfectly symmetrical or rigid grid layouts.
- Never make all elements the same scale.
- Never alter the micro-caption string `© 2026 - 3361. All rights reserved`.
- Never leave hard rectangular wash edges in the transparent PNG variant.
- Never build washes from ellipses or blobs; use torn-paper shapes (`assets/wash/`).
- Never composite the wash assets at 100% opacity, and never let washes cover more than `15%` of the collage.
- Never let cutouts jut downward from the collage's bottom edge.
- Never use halftone dots outside `180%–300%` of the reference pitch, and never let collage shadows go solid black.
- Never copy annotation text, arrows, callouts, or redlines from `references/02-annotated-notes/` into generated outputs.

#### Post-Generation QA Checklist

- [ ]  Both `white_bg.png` and `transparent.png` exported at `1080 × 1920 px` (`144 PPI`).
- [ ]  `5–8` collage elements present; any reused element appears `≤ 2` times with visible distortion.
- [ ]  Top margin within `160–360 px`; bottom margin within `440–480 px` (top < bottom).
- [ ]  Bottom silhouette forms an even baseline with no downward protrusions.
- [ ]  Zero colored pixels, zero drop shadows, zero feathered cutout edges.
- [ ]  Circular-dot halftone applied uniformly at `200%–300%` (never `<180%` / `>300%`) of the reference dot size; ~80% of subject forms remain recognizable.
- [ ]  Collage reads muted medium-gray (no solid-black shadows); display title is deep charcoal (`#2D2D2D`–`#4E4E4E`) and clearly darker than the collage.
- [ ]  Torn-paper washes (`assets/wash/` style) at `65%–95%` opacity along the collage bottom, covering `≤ 15%` of the collage; cleanly masked/feathered in `transparent.png`.
- [ ]  Display title uses `Libre Franklin Black` + `±29°` (`15–25 px`) motion blur + halftone, readable and not fully blocking hero.
- [ ]  Exact crisp `Inter ExtraLight` micro-caption `© 2026 - 3361. All rights reserved` included.

### §7 Reference Assets — How to Use Them

- `references/INDEX.md`: one row per reference image (what it demonstrates) plus a **Quick Routing** table.
- `references/01-final-clean/`: clean finished posters (visual target and QA reference, incl. East Village and an inverted title).
- `references/02-annotated-notes/`: the same posters with designer callouts. They explain **logic and intent only**. Never render their notes, arrows or redlines.
- `references/03-subject-cutouts/`: before/after examples of multi-cutting and recombining.
- `references/04-collage-logic/`: layering, overlap, wash and margin breakdowns.
- `assets/wash/`: torn-paper wash scans (RGBA, 100 % opaque; always composited at 65–95 %).
- `assets/fonts/`: Libre Franklin Black (title) and Inter ExtraLight (caption), bundled for deterministic rendering.

**When developing the skill or renderer:** review `02-annotated-notes/` first, then the other reference folders in batches of 5–8 images, and distil the implicit patterns into code and `INDEX.md`.

**At runtime (generating a poster):** load only the 2–4 matching clean examples from `01-final-clean/` via `INDEX.md` to keep context lean (Part B, step 1).

---

## Part B — Runtime Workflow

### Inputs

- 4–7 photos (paths). Must yield 5–8 cutout elements.
- Location name (string). Slug defaults to a kebab-case of it.
- Output dir (default `<plan dir>/out/`).

### Steps

Every §6 "Never Do" rule applies throughout; the renderer refuses or clamps
what it can, and the rest is on you.

#### 1. Route references (keep context lean)
Read `references/INDEX.md` → **Quick Routing** only. Pick one row for the name
(word count / length) and at most one more for the composition you expect
(dark hero, vehicle base, bleed…). Open **2–4** images from
`references/01-final-clean/` — never `02-annotated-notes/` at runtime, never
all images. Borrow principles, not the exact silhouette, angle or lockup.

#### 2. Survey photos
```bash
python scripts/grid_preview.py <photos...> --out <work>/grids
```
View each `*_grid.jpg` (EXIF-corrected, 0.05 grid, labels every 0.1).
Decide per §4:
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

#### 3. Write `plan.json`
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
    "blur_angle": 29, "blur_len": 22, "tone": "auto|dark|light", "ink": "#3C3C3C",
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
  ink, never solid black). The title is rendered separately in deep charcoal;
  don't try to darken the collage to match it.
- **Title `ink`** (dark title only): `#2D2D2D`–`#4E4E4E`, default `#3C3C3C`;
  out-of-range values are clamped with a warning. Go darker if the title sinks
  into a busy, dark patch of collage; lighter only if it still looks pasted on.
  QA requires the letter cores to be ≥ 0.25 darker than the collage mean.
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

#### Title recipes (§5 step 5, adaptive layout)
| Name | Recipe (pieces) | Refs |
| --- | --- | --- |
| Short (≤ 5) | One piece, oversized; expanding (`h_left < h_right`) or receding perspective, or split the first letter into its own giant piece | SOHO-1/-3/-4 |
| Medium (6–9) | One piece upright (`rise 0`, equal heights) overlapping the collage base, or skew-taper (`rise 0.03–0.08`, `h_left > h_right`) | Bushwick-1…4 |
| Long (≥ 10) | Scale down; full-width skew-taper across the base, or upright under the collage | williamsburg-2/-3 |
| Multi-word | One piece per word: stacked (wide-flat line + tall-narrow line), opposing warps, or diagonal split across opposite corners | EastVillage-1…4 |

`tone: auto` switches to the inverted white→gray title only when the title sits
mostly on a very dark mass. `blur_angle` must be ±29, `blur_len` 15–25.
Omit `pieces` to get a sensible automatic layout from the name.

#### Caption
The string `© 2026 - 3361. All rights reserved` is hardcoded in
`scripts/hcollage/constants.py`; never put it in the plan. Choose only placement:
`upper-right`, `upper-left`, `below-collage-right`, `under-title`
(`"angle": "title"` to follow a skewed title), `title-baseline-opposite`,
`corner-top-right`, `corner-bottom-right`, `corner-bottom-left`, or explicit
`{"x", "y", "angle"}` (centre, 1080×1920 px). It is auto-nudged into free
negative space. The caption is exempt from the safe-area margins.

#### 4. Render
```bash
python scripts/grid_preview.py --plan <plan.json> --out <work>/cuts   # check polygons first
python scripts/render.py <plan.json>
```
Outputs `<slug>_white_bg.png`, `<slug>_transparent.png`, `<slug>_manifest.json`,
plus `debug/` (colour draft, gray, tone, ink, wash alpha).

#### 5. QA loop (mandatory, max ~4 iterations)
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
- Collage reads soft medium-gray while the charcoal title stays clearly darker,
  legible and anchoring, without looking pasted on? Bottom band
  reads as the torn-paper scan, sits along the bottom only, covers ≤ 15 %, and
  things under it are still softly visible?
- Title darker/heavier than the collage (or inverted over a dark mass),
  readable, not hiding the hero focal point?
- Transparent variant: no white boxes or hard straight wash edges on black/colour.

Common fixes: top margin > 360 → layout too wide (narrow it, make it taller);
hero share off → change hero `height` or cover it less; stickers > 20 % → shrink them;
bottom protrusion / heavy trim warning → raise the low piece or lower its neighbours;
a subject lost in the dots → enlarge it, or raise its placement `gamma`/`contrast`.

#### 6. Report
Give both PNG paths, the QA table (PASS/FAIL per §6 checklist item), what
you checked visually, and any trade-offs (e.g. a sign only partly legible).
