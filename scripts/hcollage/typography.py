"""Display title (SKILL.md §5.5) and hardcoded micro-caption (SKILL.md §5.6)."""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import constants as C
from . import geometry as g
from .halftone import spot_threshold


# ---------------------------------------------------------------- display title
def text_mask(text, size=640):
    font = ImageFont.truetype(str(C.FONT_TITLE), size)
    b = font.getbbox(text)
    im = Image.new("L", (b[2] - b[0] + 40, b[3] - b[1] + 40), 0)
    ImageDraw.Draw(im).text((20 - b[0], 20 - b[1]), text, font=font, fill=255)
    a = np.asarray(im)
    ys, xs = np.where(a > 0)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.float32) / 255


def auto_pieces(location):
    """Adaptive layout fallback (SKILL.md §5.5) when the plan gives no pieces.
    Units: x, w = fraction of collage bbox width; y (baseline-left), h_left,
    h_right, rise = fraction of collage bbox height."""
    words = location.upper().split()
    if len(words) >= 2:  # multi-word → stacked, proportion contrast
        first, rest = words[0], " ".join(words[1:])
        return [{"text": first, "x": 0.52, "y": 0.90, "w": 0.40, "h_left": 0.11, "h_right": 0.11},
                {"text": rest, "x": 0.06, "y": 0.985, "w": 0.88, "h_left": 0.06, "h_right": 0.06}]
    name = words[0]
    if len(name) <= 5:  # short → oversize + expanding perspective
        return [{"text": name, "x": 0.42, "y": 0.70, "w": 0.66, "h_left": 0.08, "h_right": 0.17, "rise": -0.03}]
    if len(name) <= 9:  # medium → upright, overlaps base
        return [{"text": name, "x": 0.22, "y": 0.985, "w": 0.80, "h_left": 0.09, "h_right": 0.09}]
    return [{"text": name, "x": 0.0, "y": 1.0, "w": 1.0, "h_left": 0.10, "h_right": 0.06, "rise": 0.05}]


def piece_quads(pieces, cbox):
    """Plan-space quads for each title piece, relative to the collage bbox."""
    x0, y0, x1, y1 = cbox
    bw, bh = x1 - x0, y1 - y0
    out = []
    for p in pieces:
        if "quad" in p:  # explicit absolute fractions [[x,y]*4] TL,TR,BR,BL
            q = np.array(p["quad"], float) * [bw, bh] + [x0, y0]
        else:
            q = g.quad_from(x0 + p["x"] * bw, y0 + p["y"] * bh, p["w"] * bw,
                            p["h_left"] * bh, p.get("h_right", p["h_left"]) * bh, p.get("rise", 0) * bh)
        out.append(q)
    return out


def motion_blur(m, angle_deg, length):
    k = int(round(length)) | 1
    ker = np.zeros((k, k), np.float32)
    c = (k - 1) / 2
    a = np.deg2rad(angle_deg)
    dx, dy = np.cos(a) * c, -np.sin(a) * c
    cv2.line(ker, (int(round(c - dx)), int(round(c - dy))), (int(round(c + dx)), int(round(c + dy))), 1.0, 1, cv2.LINE_AA)
    ker /= ker.sum()
    return cv2.filter2D(m, -1, ker, borderType=cv2.BORDER_CONSTANT)


def render_title(pieces, quads_canvas, shape, ss, rng, blur_angle, blur_len, density=0.9, pitch=4.0):
    """Libre Franklin Black → quad warp (non-uniform) → motion blur → gritty halftone.
    Returns (ink alpha, sharp coverage mask) at SS resolution."""
    Hc, Wc = shape
    cov = np.zeros(shape, np.float32)
    piece_masks = []
    for p, q in zip(pieces, quads_canvas):
        tm = text_mask(p["text"])
        h, w = tm.shape
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        P = cv2.getPerspectiveTransform(src, np.float32(q))
        pm = cv2.warpPerspective(tm, P, (Wc, Hc), flags=cv2.INTER_LINEAR)
        piece_masks.append(pm)
        cov = np.maximum(cov, pm)
    sharp = cov.copy()
    # Photoshop-style motion blur: uniform smear over the full distance, then a
    # second half-distance pass so the streak tails off like spray-paint overspray.
    blurred = motion_blur(cov, blur_angle, blur_len * ss)
    blurred = 0.7 * blurred + 0.3 * motion_blur(blurred, blur_angle, blur_len * ss * 0.5)
    # gritty halftone: fine round-dot screen mixed with stochastic grain
    T = 0.35 * spot_threshold(shape, pitch * ss, 45.0) + 0.65 * rng.random(shape, dtype=np.float32)
    ink = np.clip((blurred * density - T) / 0.1 + 0.5, 0, 1)
    ink *= np.clip(blurred * 4, 0, 1)  # no stray specks outside the blur footprint
    return ink, sharp, piece_masks


def light_ramp(shape, quads_canvas, hi=250, lo=185):
    """White-to-gray ramp across the title for the inverted treatment."""
    b = g.union_bbox([g.bbox(q) for q in quads_canvas])
    x = np.arange(shape[1], dtype=np.float32)
    t = np.clip((x - b[0]) / max(1, b[2] - b[0]), 0, 1)
    row = (hi + (lo - hi) * t) / 255
    return np.broadcast_to(row, shape).astype(np.float32)


# ---------------------------------------------------------------- micro-caption
def caption_image(ss, angle=0.0):
    """Crisp Inter ExtraLight caption, no texture/blur/halftone. Returns alpha (float)."""
    font = ImageFont.truetype(str(C.FONT_CAPTION), C.CAPTION_SIZE * ss)
    b = font.getbbox(C.CAPTION)
    pad = 4 * ss
    im = Image.new("L", (b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - b[0], pad - b[1]), C.CAPTION, font=font, fill=255)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    return np.asarray(im).astype(np.float32) / 255


def caption_size_1x():
    font = ImageFont.truetype(str(C.FONT_CAPTION), C.CAPTION_SIZE)
    b = font.getbbox(C.CAPTION)
    return b[2] - b[0], b[3] - b[1]


def place_caption(spec, occupancy, cbox, tbox, title_angle):
    """Choose the caption centre (1x px) in negative space.

    occupancy: bool (H, W) at 1x of collage ∪ title ink (already dilated).
    Anchors: upper-right, upper-left, below-collage-right, under-title,
    title-baseline-opposite, corner-top-right, corner-bottom-right,
    corner-bottom-left. Or explicit {"x", "y"} centre.
    """
    cw, ch = caption_size_1x()
    angle = title_angle if spec.get("angle") == "title" else float(spec.get("angle", 0.0))
    if "x" in spec and "y" in spec:
        return float(spec["x"]), float(spec["y"]), angle, "explicit"
    anchor = spec.get("anchor", "upper-right")
    edge = 36
    cx0, cy0, cx1, cy1 = cbox
    tx0, ty0, tx1, ty1 = tbox if tbox is not None else cbox

    def free(x, y):
        hw, hh = cw / 2 + 6, ch / 2 + 6
        xa, xb, ya, yb = int(x - hw), int(x + hw), int(y - hh), int(y + hh)
        if xa < 8 or ya < 8 or xb > C.W - 8 or yb > C.H - 8:
            return False
        return occupancy[ya:yb, xa:xb].mean() < 0.005

    cands = []
    if anchor == "corner-top-right":
        cands = [(C.W - edge - cw / 2, edge + ch / 2)]
    elif anchor == "corner-bottom-right":
        cands = [(C.W - edge - cw / 2, C.H - edge - ch / 2)]
    elif anchor == "corner-bottom-left":
        cands = [(edge + cw / 2, C.H - edge - ch / 2)]
    elif anchor == "upper-right":
        for y in np.arange(cy0 + ch, cy0 + 0.45 * (cy1 - cy0), 6):
            for x in (min(cx1, C.W - 40) - cw / 2, C.W - 48 - cw / 2):
                cands.append((x, y))
    elif anchor == "upper-left":
        for y in np.arange(cy0 + ch, cy0 + 0.45 * (cy1 - cy0), 6):
            for x in (max(cx0, 40) + cw / 2, 48 + cw / 2):
                cands.append((x, y))
    elif anchor == "below-collage-right":
        for dy in range(14, 120, 4):
            cands.append((min(cx1, C.W - 40) - cw / 2, max(cy1, ty1) + dy))
    elif anchor == "under-title":
        a = np.deg2rad(title_angle)
        for d in range(10, 120, 4):
            x = tx1 - cw / 2 * np.cos(a) - 10
            y = ty1 + d - (cw / 2) * np.sin(a)
            cands.append((x, y))
    elif anchor == "title-baseline-opposite":
        left_side = (tx0 + tx1) / 2 > C.W / 2
        for dx in range(0, 300, 6):
            x = (cx0 + cw / 2 + dx) if left_side else (cx1 - cw / 2 - dx)
            cands.append((x, ty1 - ch / 2))
    for x, y in cands:
        if free(x, y):
            return float(x), float(y), angle, anchor
    # fallback: far corner always exists
    return float(C.W - edge - cw / 2), float(C.H - edge - ch / 2), 0.0, "corner-bottom-right(fallback)"
