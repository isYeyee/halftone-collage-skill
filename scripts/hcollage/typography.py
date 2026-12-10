"""Display title (SKILL.md §5.5)."""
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
