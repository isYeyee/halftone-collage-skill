# Claude Code Spec — Halftone Collage Generator

## 1. Overview & Roadmap

A monochrome halftone collage poster background generator. Given **4–7 local photos** and a **neighborhood/location name**, the system extracts visual elements, composes a dense asymmetric collage, applies unified halftone and typography treatments, and exports two PNG variants.

**Intended Audience:** Claude Code (coding & workflow agent).

- **Phase 1 (Current):** Build as a reusable Claude Code **Skill** (`SKILL.md` + `references/`).
- **Phase 2 (Target):** Evolve into a standalone automated generator tool (CLI / script / web app) using this spec as the single source of truth.

## 2. Input / Output Contract

### Inputs

| Input | Requirement | Edge-Case Handling |
| --- | --- | --- |
| **Source Photos** | 4–7 user-uploaded images | Must yield **5–8 independent cutout elements** total (see Section 4). |
| **Location Name** | Text string (neighborhood/area) | Adaptive sizing & non-uniform distortion rules apply (see Section 5.5). |

### Outputs (2 PNG Variants per Run)

1. **With Background (`<slug>_white_bg.png`)**: Flattened PNG on a pure white (`#FFFFFF`) canvas.
2. **Transparent Background (`<slug>_transparent.png`)**: PNG with the `#FFFFFF` base canvas removed (transparent alpha channel).
    - **Wash Clipping Requirement:** Clip the `65%–95%` white/light-gray washes to the collage silhouette mask (or apply soft feathered alpha falloff) so no hard rectangular white edges appear when placed over dark or colored backgrounds.
    - **Clean Alpha:** Keep the outer negative space fully transparent while preserving crisp edges on cutouts, halftone dots, display title, and micro-caption.

## 3. Canvas & Technical Specs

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

## 4. Subject Selection, Cutout & Element Logic

### Element Count & Reuse Policy

- Target **5–8 independent cutout elements** per poster.
- **Multi-Cutting & Recombining:** Do not treat 1 photo = 1 asset. Slice a single photo into 2–3 separate elements (e.g., separating a `STOP` sign from its background building, or splitting a street corridor into left/right halves and swapping them to flip a "high-sides, low-center" silhouette into a "high-center, low-sides" peak).
- **Fallback Reuse Rule:** If fewer than 5 usable elements can be extracted, existing elements may be reused under two strict conditions:
    1. Each element may be used **at most 2 times** total.
    2. Every reused duplicate **must be visibly transformed/distorted** (non-uniform stretch/compress, horizontal flip, scale change, or rotation)—never copy-pasted identically.

### Hierarchy & Scale

- **Hero Element (40–60% of collage mass):** Prioritize 1 iconic, irregular, character-rich building (murals/graffiti, stepped rooflines, distinctive facades) over plain generic buildings.
- **Secondary Structures (20–35%):** Bridges, murals, storefronts, taxis, food trucks.
- **Sticker-Like Supporting Details (5–20%):** Street signs (`E 21 St`, `STOP`), local landmarks/signage (`Domino Sugar`), vintage cars, mailboxes, streetlamps, sticker-covered utility posts.

### Cutout Style & Transform Rules

- **Hard-Edged, Complete Cutouts:** Always use crisp, hard edges (no feathering). Retain small bits of natural context (a sliver of sidewalk, passing pedestrians, slight backing behind lettering) so cutouts feel organic rather than stiff.
- **Non-Uniform Distortion:** Freely stretch, compress, or flip cutouts non-uniformly to fill compositional gaps and intentionally break photographic realism.
- **Rotation:** Unrestricted up to `±90°` (hero stays closer to upright; supporting pieces tilt more freely).
- **Dense Overlap:** Tightly lock elements together into one cohesive asymmetric mass (e.g., bridge cutting across a building's lower half; food truck overlapping a mural).

## 5. Rendering Pipeline (Layer Order: Bottom → Top)

Execute in this exact layer order:

1. **Base Canvas:** Pure white `#FFFFFF` (omitted in the transparent PNG variant).
2. **Color Cutout Assembly:** Composite hero + overlapping/underlapping secondary and sticker elements inside the vertical safe area (`top: 160–360 px`, `bottom: 440–480 px`).
3. **Unified Monochrome Halftone:** Convert the entire assembled collage uniformly into **coarse monochrome circular-dot halftone**.
    - **Dot Shape:** Circular dots.
    - **Dot Size:** Bold, coarse print texture at **`200%–300%`** of the `~6 px` reference screen pitch. Default `~220%` (`13.2 px`), sweet spot `220%–250%`. **Hard bounds: never below `180%` (`10.8 px`), never above `300%` (`18 px`).**
    - **Coarseness Guardrail:** Within those bounds, keep roughly **80% of subject forms clearly recognizable** (boost local contrast rather than global contrast).
    - **Tone:** Soft, muted **medium-gray** collage. Reduce contrast and lift harsh pure-black shadows before screening so that the darkest areas stay as open dots (no solid black). This applies to the collage only; the display title keeps its full contrast.
4. **Softening Washes:** Layer semi-transparent white / light-gray washes (**opacity `65%–95%`**) over the halftone collage—especially along lower/side edges to soften transitions and **underneath the display title** as a readability buffer. For the transparent PNG variant, clip washes to the collage mask (or feather edges smoothly) to prevent hard white boxes.
    - **Torn-Paper Shapes Only:** Every wash is hand-torn paper in the style of the scans in `assets/wash/`. Either use those assets directly (freely scaled, non-uniformly stretched or compressed, flipped or rotated to fit) or generate shapes closely matching them. Never build washes from arranged or overlapping ellipses.
    - **Opacity:** The `assets/wash/` files are **100% opaque**; always reduce their opacity when compositing (within `65%–95%`) so the halftone collage softly shows through.
    - **Bottom Wash & Coverage Cap:** Position the wash along the bottom edge of the collage to lightly soften the lower transition. **Hard limit: washes cover no more than `15%` of the collage area.** Place the display title over the bottom wash when it needs a readability buffer.
5. **Display Title (Location Name):**
    - **Font:** `Libre Franklin Black`.
    - **Effect Chain:** Apply **Motion Blur** (angle **`±29°`**, offset/distance **`15–25 px`**) → **Halftone** for a gritty spray-painted texture.
    - **Contrast:** Significantly darker and heavier than the collage (or occasionally inverted to light white-to-gray when placed over a very dark architectural mass). Keep the title at full high contrast even though the collage is muted gray, so the typography pops.
    - **Adaptive Layout & Non-Uniform Typography:**
        - *Long single word:* Scale down font size to fit cleanly.
        - *Long multi-word name:* Split across multiple lines / diagonal layout (reference: *East Village*).
        - *Short name:* Scale up and/or apply non-uniform stretch/distortion to anchor visual weight.
        - Placement and distortion are flexible (upright, tilted, skewed, perspective-tapered, stretched/compressed—non-uniform scaling allowed). Slightly overlap the collage edge without completely obscuring the hero focal point.
6. **Micro-Caption (Hardcoded):**
    - **Exact String:** `© 2026 - 3361. All rights reserved` *(Fixed constant—never alter year, number, or wording.)*
    - **Font & Treatment:** `Inter ExtraLight`, tiny, razor-sharp, **zero texture / blur / halftone**.
    - **Placement:** Negative space (tucked near title, upper-right, or far canvas corner) to counterbalance the collage silhouette.

## 6. Hard Constraints (Never Do) & QA Checklist

### Never Do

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

### Post-Generation QA Checklist

- [ ]  Both `white_bg.png` and `transparent.png` exported at `1080 × 1920 px` (`144 PPI`).
- [ ]  `5–8` collage elements present; any reused element appears `≤ 2` times with visible distortion.
- [ ]  Top margin within `160–360 px`; bottom margin within `440–480 px` (top < bottom).
- [ ]  Bottom silhouette forms an even baseline with no downward protrusions.
- [ ]  Zero colored pixels, zero drop shadows, zero feathered cutout edges.
- [ ]  Circular-dot halftone applied uniformly at `200%–300%` (never `<180%` / `>300%`) of the reference dot size; ~80% of subject forms remain recognizable.
- [ ]  Collage reads muted medium-gray (no solid-black shadows); display title keeps full contrast.
- [ ]  Torn-paper washes (`assets/wash/` style) at `65%–95%` opacity along the collage bottom, covering `≤ 15%` of the collage; cleanly masked/feathered in `transparent.png`.
- [ ]  Display title uses `Libre Franklin Black` + `±29°` (`15–25 px`) motion blur + halftone, readable and not fully blocking hero.
- [ ]  Exact crisp `Inter ExtraLight` micro-caption `© 2026 - 3361. All rights reserved` included.

## 7. Repository & Reference Assets Structure

Keep reference images organized by purpose in GitHub. During **initial Skill/tool development**, prioritize reviewing `02-annotated-notes/` first, then review the remaining reference images in batches (5–8 at a time) to distill implicit visual patterns into code and `references/INDEX.md`. During **runtime generation**, load only the 2–4 matching clean examples from `01-final-clean/` via `INDEX.md` to keep context lean.

```
.
├── README.md
├── SKILL.md                       # Phase 1: Claude Code Skill entrypoint
├── assets/
│   ├── fonts/                     # LibreFranklin-Black.ttf, Inter-ExtraLight.ttf
│   └── wash/                      # Torn-paper wash scans (RGBA, 100% opaque — always composited at 65–95%)
└── references/
    ├── INDEX.md                   # 1-line label per image (what each image demonstrates)
    ├── 01-final-clean/            # Clean finished posters (visual target & QA reference; incl. East Village, inverted title)
    ├── 02-annotated-notes/        # Final posters with designer notes/callouts (logic & intent ONLY — never render notes/arrows)
    ├── 03-subject-cutouts/        # Before/after multi-cutting & recombining examples
    └── 04-collage-logic/          # Layering, overlap, wash, and margin breakdowns
```
