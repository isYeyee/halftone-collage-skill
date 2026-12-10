"""Fixed constants from SKILL.md Part A (the spec). Do not make these configurable."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Canvas (SKILL.md §3)
W, H = 1080, 1920
DPI = 144
SS = 2  # internal supersampling factor; everything renders at (W*SS, H*SS) then downsamples

# Safe area (SKILL.md §3). Applies to collage + display title; micro-caption is exempt.
TOP_RANGE = (160, 360)
BOTTOM_RANGE = (440, 480)
DEFAULT_TOP = 250
DEFAULT_BOTTOM = 460
DEFAULT_SIDE = 40

# Elements (SKILL.md §4)
ELEMENT_RANGE = (5, 8)
MAX_USES = 2
HERO_MAX_ROT = 15.0
MAX_ROT = 90.0

# Washes (SKILL.md §5.4) — torn paper from assets/wash/ (100 % opaque scans: opacity always applied here)
WASH_OPACITY = (0.65, 0.95)
WASH_COVER_MAX = 0.15        # HARD cap: all washes together cover ≤ 15 % of the collage area
WASH_VISIBLE = 0.02          # alpha above this counts as covered
BAND_COVER = (0.05, 0.15)
BAND_COVER_DEFAULT = 0.12
BAND_PAD = 0.04              # band asset overhangs the collage bbox by 4 % per side / below
BAND_OPACITY_DEFAULT = 0.70  # halftone stays softly visible through the paper
SCRAP_OPACITY_DEFAULT = 0.75
TORN_ROUGH = 16.0            # px (1x) amplitude of the torn contour
TORN_FIBER = 7.0             # px (1x) reach of paper fibres beyond the tear

# Bottom silhouette (SKILL.md §4): protrusions below the averaged baseline are scissor-trimmed
BOTTOM_BASE_PCT = 50         # baseline = median column bottom (central span)
BOTTOM_TOL = 0.015           # allowed dip below baseline, fraction of collage height
BOTTOM_MAX_PROTRUSION = 0.03 # QA limit, fraction of collage height

# Display title (SKILL.md §5.5)
FONT_TITLE = ROOT / "assets/fonts/Libre_Franklin/static/LibreFranklin-Black.ttf"
BLUR_ANGLE = 29.0
BLUR_LEN = (15, 25)
# Dark title ink: deep charcoal, not pure black, so it sits with the muted collage
# while staying clearly darker than it (QA: title core ≥ TITLE_MIN_CONTRAST darker
# in luminance than the collage's mean).
TITLE_INK = 0x3C                 # #3C3C3C default
TITLE_INK_RANGE = (0x2D, 0x4E)   # #2D2D2D – #4E4E4E
TITLE_MIN_CONTRAST = 0.25

# Micro-caption (SKILL.md §5.6) — hardcoded, never alter.
CAPTION = "© 2026 - 3361. All rights reserved"
FONT_CAPTION = ROOT / "assets/fonts/Inter/static/Inter_18pt-ExtraLight.ttf"
CAPTION_SIZE = 16          # px at 1x → ~247 px wide, matching the references
CAPTION_GRAY = 30          # near-black; ExtraLight strokes read as mid-gray at this size

# Halftone (SKILL.md §5.3). Base pitch distilled from the references (~6 px at 1080 w);
# the production screen is 180–300 % of it, default ≈233 % (14 px).
HT_PITCH_BASE = 6.0
HT_SCALE_RANGE = (1.8, 3.0)  # hard bounds — never coarser/finer than this
HT_SCALE = 2.2               # 13.2 px
HT_PITCH = HT_PITCH_BASE * HT_SCALE
HT_ANGLE = 45.0

# Collage tone (SKILL.md §5.3): muted medium-gray before screening. Tone 1 = white.
# Floor 0.24 → max ~74 % ink, so shadows stay open dots instead of solid black.
# The display title is rendered separately and keeps full-black contrast.
COLLAGE_TONE_RANGE = (0.24, 0.97)
COLLAGE_CONTRAST = 0.9
COLLAGE_MAX_INK = 0.82       # QA limit for the 99th-pct local ink density of the collage
