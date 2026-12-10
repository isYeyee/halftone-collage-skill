"""Element rules, overlap tightening and safe-area fitting."""
import cv2
import numpy as np

from . import constants as C
from . import geometry as g
from .cutout import placement_matrix


class PlanError(ValueError):
    pass


# ---------------------------------------------------------------- validation
def _distinct(a, b):
    """SKILL.md §4 fallback reuse: a duplicate must be visibly transformed."""
    aspect_a, aspect_b = a.sx / a.sy, b.sx / b.sy
    return (a.flip != b.flip
            or abs(aspect_a / aspect_b - 1) >= 0.15
            or abs(a.rot - b.rot) >= 10
            or max(a.height, b.height) / min(a.height, b.height) >= 1.2
            or abs(a.shear - b.shear) >= 0.15)


def validate(elements, placements):
    errs, warns = [], []
    n = len(placements)
    if not (C.ELEMENT_RANGE[0] <= n <= C.ELEMENT_RANGE[1]):
        errs.append(f"{n} collage elements placed; the spec (SKILL.md §4) requires {C.ELEMENT_RANGE[0]}–{C.ELEMENT_RANGE[1]}.")
    uses = {}
    for p in placements:
        if p.element not in elements:
            errs.append(f"placement references unknown element '{p.element}'")
            continue
        uses.setdefault(p.element, []).append(p)
        if abs(p.rot) > C.MAX_ROT:
            errs.append(f"{p.element}: rotation {p.rot}° exceeds ±90°")
    for eid, ps in uses.items():
        if len(ps) > C.MAX_USES:
            errs.append(f"element '{eid}' used {len(ps)}× (max {C.MAX_USES})")
        if len(ps) == 2 and not _distinct(ps[0], ps[1]):
            errs.append(f"element '{eid}' reused without visible distortion "
                        "(need flip, ≥15% aspect change, ≥10° rotation, ≥1.2× scale or shear)")
    heroes = [p for p in placements if p.element in elements and elements[p.element].role == "hero"]
    if len(heroes) != 1:
        errs.append(f"exactly one hero placement required, found {len(heroes)}")
    for h in heroes:
        if abs(h.rot) > C.HERO_MAX_ROT:
            errs.append(f"hero rotation {h.rot}° — keep within ±{C.HERO_MAX_ROT}°")
    if len(uses) < C.ELEMENT_RANGE[0]:
        warns.append(f"only {len(uses)} unique cutouts; fallback reuse rule in effect")
    if errs:
        raise PlanError("\n".join(errs))
    return warns, {k: len(v) for k, v in uses.items()}


# ---------------------------------------------------------------- geometry
def plan_polys(elements, placements):
    out = []
    for p in placements:
        el = elements[p.element]
        pts = g.apply(placement_matrix(el, p), el.poly)
        out.append(pts)
    return out


def _raster(polys, box, scale):
    x0, y0, x1, y1 = box
    w = int((x1 - x0) * scale) + 4
    h = int((y1 - y0) * scale) + 4
    masks = []
    for pts in polys:
        m = np.zeros((h, w), np.uint8)
        q = np.round((pts - [x0, y0]) * scale * 16).astype(np.int32)
        cv2.fillPoly(m, [q], 1, shift=4)
        masks.append(m.astype(bool))
    return masks


def tighten(elements, placements, min_overlap=0.08, max_iter=80):
    """Pull pieces toward the hero until each overlaps the rest by ≥ min_overlap
    of its own area (SKILL.md §6: never scatter cutouts apart)."""
    hero_i = next(i for i, p in enumerate(placements) if elements[p.element].role == "hero")
    for _ in range(max_iter):
        polys = plan_polys(elements, placements)
        box = g.union_bbox([g.bbox(p) for p in polys])
        scale = 300.0 / max(box[2] - box[0], box[3] - box[1])
        masks = _raster(polys, box, scale)
        hero_c = np.array([placements[hero_i].cx, placements[hero_i].cy])
        moved = False
        for i, p in enumerate(placements):
            if i == hero_i:
                continue
            others = np.zeros_like(masks[i])
            for j, m in enumerate(masks):
                if j != i:
                    others |= m
            area = masks[i].sum()
            ov = (masks[i] & others).sum() / max(1, area)
            if ov < min_overlap:
                v = hero_c - [p.cx, p.cy]
                step = v * 0.06
                if np.hypot(*step) < 3:
                    step = v / max(1e-6, np.hypot(*v)) * 3
                p.cx += step[0]
                p.cy += step[1]
                moved = True
        if not moved:
            break
    return placements


def overlap_report(elements, placements):
    polys = plan_polys(elements, placements)
    box = g.union_bbox([g.bbox(p) for p in polys])
    scale = 400.0 / max(box[2] - box[0], box[3] - box[1])
    masks = _raster(polys, box, scale)
    rep = []
    union = np.zeros_like(masks[0])
    for i, m in enumerate(masks):
        others = np.zeros_like(m)
        for j, o in enumerate(masks):
            if j != i:
                others |= o
        rep.append(round(float((m & others).sum() / max(1, m.sum())), 3))
        union |= m
    n, _ = cv2.connectedComponents(union.astype(np.uint8))
    return rep, n - 1


def fit_transform(content_box, layout):
    """Plan space → canvas (1x). Scales the collage+title bbox into the safe area:
    bottom margin pinned to layout.bottom, height fills to layout.top, width capped
    by side margins unless one side bleeds."""
    top = float(layout.get("top", C.DEFAULT_TOP))
    bottom = float(layout.get("bottom", C.DEFAULT_BOTTOM))
    side = float(layout.get("side", C.DEFAULT_SIDE))
    bleed = layout.get("bleed")  # None | "left" | "right"
    x0, y0, x1, y1 = content_box
    cw, ch = x1 - x0, y1 - y0
    s = (C.H - top - bottom) / ch
    if not bleed:
        s = min(s, (C.W - 2 * side) / cw)
    out_h = ch * s
    ty = C.H - bottom - y1 * s
    out_w = cw * s
    if bleed == "left":
        tx = -float(layout.get("bleed_px", 60)) - x0 * s
    elif bleed == "right":
        tx = C.W + float(layout.get("bleed_px", 60)) - x1 * s
    else:
        free = C.W - out_w
        bias = float(layout.get("x_bias", 0.0))  # -1 hug left margin … +1 hug right margin
        left = side + (free - 2 * side) * (1 + bias) / 2 if free >= 2 * side else free / 2
        tx = left - x0 * s
    info = {"scale": s, "top_margin": C.H - bottom - out_h, "bottom_margin": bottom,
            "width": out_w, "height": out_h}
    return g.T(tx, ty) @ g.S(s, s), info


def bottom_cut(polys, rng, base_pct=C.BOTTOM_BASE_PCT, tol=C.BOTTOM_TOL, jitter=0.004):
    """Even out the collage's bottom edge (SKILL.md §4: calm base for overlays).

    Baseline = `base_pct` percentile of the per-column bottom edge over the central
    84 % of the collage width. Anything reaching more than `tol` × collage height
    below it is trimmed by a hard, very slightly irregular scissor line (plan space).
    Returns (cut_polyline (N,2) or None, trimmed_bbox).
    """
    box = g.union_bbox([g.bbox(p) for p in polys])
    x0, y0, x1, y1 = box
    scale = 600.0 / max(x1 - x0, y1 - y0)
    union = np.zeros_like(_raster(polys[:1], box, scale)[0])
    for m in _raster(polys, box, scale):
        union |= m
    cols = np.where(union.any(0))[0]
    h = union.shape[0]
    bottoms = h - 1 - np.argmax(union[::-1, cols], axis=0)
    c0, c1 = cols.min(), cols.max()
    span = (cols >= c0 + 0.08 * (c1 - c0)) & (cols <= c1 - 0.08 * (c1 - c0))
    base = np.percentile(bottoms[span], base_pct)
    ch = y1 - y0
    cut_y = y0 + base / scale + tol * ch
    if y1 <= cut_y + 1e-6:
        return None, box
    n = 16
    xs = np.linspace(x0 - 0.05 * (x1 - x0), x1 + 0.05 * (x1 - x0), n)
    ys = cut_y + rng.normal(0, jitter * ch, n) + np.linspace(-1, 1, n) * rng.uniform(-0.004, 0.004) * ch
    line = np.c_[xs, ys]
    return line, (x0, y0, x1, min(y1, float(ys.max())))


def cut_mask(line_canvas, shape):
    """Boolean mask of everything *above* a canvas-space cut polyline (kept area)."""
    H, W = shape
    pts = np.vstack([line_canvas, [[line_canvas[-1, 0], H + 10], [line_canvas[0, 0], H + 10]]])
    below = np.zeros(shape, np.uint8)
    cv2.fillPoly(below, [np.round(pts * 16).astype(np.int32)], 1, shift=4)
    return below == 0
