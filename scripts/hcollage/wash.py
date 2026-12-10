"""Torn-paper softening washes (SKILL.md §5.4).

Primary source: the scanned torn-paper assets in `assets/wash/` (see paper.py),
used directly for the bottom band and cut into edges for scraps. The procedural
generator below is only a fallback when no asset fits.

Every wash is a piece of hand-torn white paper laid over the halftone: a polygon
whose torn edges are noise-displaced, jagged contours, with a brighter torn rim,
short paper fibres reaching past the tear and a very slight (sub-2 px) feather.
No ellipses, no rectangles. Two styles:

- ``band``  : bottom strip whose top edge is torn; sized so it covers
              ``cover`` (10–20 %) of the collage area. Sides/bottom run past
              the silhouette and are clipped away.
- ``scrap`` : a torn scrap (all four edges torn) centred at x, y (fractions of
              the collage bbox), w × h, rotated by ``angle`` (deg, + = CCW).

Everything is clipped to the hard collage silhouette, so the transparent export
never shows a white box; cutout edges themselves stay hard.
"""
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from . import constants as C
from . import paper


def torn_profile(n, step, rng, amp):
    """1-D torn-edge displacement for n samples spaced `step` px apart.

    Smooth low-frequency wander + progressively jaggier octaves (linear
    interpolation of random control points gives the sharp kinks of a tear).
    """
    L = n * step
    x = np.arange(n) * step
    prof = np.zeros(n)
    for wl, a, smooth in ((L / 2.2, 0.7, True), (120, 0.55, True), (40, 0.45, False),
                          (13, 0.32, False), (4, 0.18, False)):
        k = max(3, int(L / wl) + 2)
        ctrl = rng.normal(0, 1, k)
        p = np.interp(x, np.linspace(0, L, k), ctrl)
        if smooth:
            p = gaussian_filter1d(p, max(1.0, wl / step / 6))
        prof += a * p
    # occasional small notch where the paper tore unevenly
    for _ in range(rng.integers(1, 4)):
        c = rng.uniform(0.1, 0.9) * n
        w = rng.uniform(4, 14) / step
        prof += rng.uniform(0.6, 1.4) * np.exp(-0.5 * ((np.arange(n) - c) / max(w, 1)) ** 2)
    prof /= max(1e-6, np.abs(prof).max())
    return prof * amp


def _torn_polygon(corners, torn, rng, amp, step):
    """corners TL, TR, BR, BL (px). torn: 4 flags for edges top, right, bottom, left.
    Torn edges are displaced along their outward normal."""
    pts = []
    for e in range(4):
        a, b = np.asarray(corners[e], float), np.asarray(corners[(e + 1) % 4], float)
        d = b - a
        L = float(np.hypot(*d))
        n = max(2, int(L / step))
        t = np.linspace(0, 1, n, endpoint=False)
        seg = a + t[:, None] * d
        if torn[e]:
            nrm = np.array([d[1], -d[0]]) / max(L, 1e-6)  # outward for clockwise (screen) order
            prof = torn_profile(n, L / n, rng, amp)
            taper = np.clip(np.minimum(t, 1 - t) * L / (2.5 * amp + 1e-6), 0, 1)
            seg = seg + (prof * taper)[:, None] * nrm
        pts.append(seg)
    return np.vstack(pts)


def _fibres(shape, rng, ss):
    """Two anisotropic fibre textures (vertical-ish, horizontal-ish), unit-std."""
    nz = rng.random(shape, dtype=np.float32)
    v = cv2.GaussianBlur(nz, (0, 0), sigmaX=0.45 * ss, sigmaY=3.5 * ss)
    h = cv2.GaussianBlur(nz, (0, 0), sigmaX=3.5 * ss, sigmaY=0.45 * ss)
    v = (v - v.mean()) / (v.std() + 1e-6)
    h = (h - h.mean()) / (h.std() + 1e-6)
    return v, h


def paper_alpha(poly, shape, op, rng, ss, fib, fibre_px=C.TORN_FIBER):
    """Alpha of one torn paper piece: flat body at `op`, brighter torn rim,
    fibres beyond the tear, subtle sub-2 px feather."""
    inside = np.zeros(shape, np.uint8)
    cv2.fillPoly(inside, [np.round(poly * 16).astype(np.int32)], 1, lineType=cv2.LINE_AA, shift=4)
    ins = inside.astype(bool)
    if not ins.any():
        return np.zeros(shape, np.float32)
    d_out = cv2.distanceTransform((~ins).astype(np.uint8), cv2.DIST_L2, 5)
    d_in = cv2.distanceTransform(ins.astype(np.uint8), cv2.DIST_L2, 5)
    # fibres run roughly perpendicular to the tear
    soft = cv2.GaussianBlur(ins.astype(np.float32), (0, 0), 3 * ss)
    gx = cv2.Sobel(soft, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(soft, cv2.CV_32F, 0, 1, ksize=3)
    wv = gy * gy / (gx * gx + gy * gy + 1e-9)
    fv, fh = fib
    f = wv * fv + (1 - wv) * fh
    reach = fibre_px * ss
    fibres = np.clip((f - 1.1) / 0.7, 0, 1) * np.clip(1 - d_out / reach, 0, 1) ** 1.4
    rim = np.clip(1 - d_in / (3.0 * ss), 0, 1)                      # whiter torn edge
    grain = cv2.GaussianBlur(rng.normal(0, 1, shape).astype(np.float32), (0, 0), 3 * ss)
    grain /= grain.std() + 1e-6
    body = ins * np.clip(op + 0.03 * grain + 0.12 * rim, 0, C.WASH_OPACITY[1])
    a = np.maximum(body, fibres * op * 0.9 * (~ins))
    return cv2.GaussianBlur(a.astype(np.float32), (0, 0), 0.7 * ss)


def _band_poly(cbox_ss, edge_y, rng, amp, step, tilt_deg):
    x0, y0, x1, y1 = cbox_ss
    pad = 0.08 * (x1 - x0)
    dy = np.tan(np.radians(tilt_deg)) * (x1 - x0) / 2
    tl = (x0 - pad, edge_y + dy)
    tr = (x1 + pad, edge_y - dy)
    far = y1 + 200
    return _torn_polygon([tl, tr, (x1 + pad, far), (x0 - pad, far)], (True, False, False, False), rng, amp, step)


def _band_edge_for_cover(collage_mask, cover):
    """Row above which the collage area below equals `cover` of the total."""
    rows = collage_mask.sum(1).astype(np.float64)
    cum = np.cumsum(rows[::-1])
    target = cover * cum[-1]
    k = int(np.searchsorted(cum, target))
    return collage_mask.shape[0] - 1 - k


def _cover(a, collage_mask, cm_area):
    return float(((a > C.WASH_VISIBLE) & collage_mask).sum() / cm_area)


def render(washes, cbox, collage_mask, ss, rng, extra=()):
    """washes: plan wash specs (+ `extra` canvas-space title scraps from the pipeline).

    Scraps are rendered first so the bottom band can be sized to the remaining
    coverage budget: all washes together cover ≤ C.WASH_COVER_MAX of the collage.
    Returns (alpha, tone, used, total_cover) at SS resolution.
    """
    shape = collage_mask.shape
    x0, y0, x1, y1 = [v * ss for v in cbox]
    bw, bh = x1 - x0, y1 - y0
    cm_area = max(1, int(collage_mask.sum()))
    specs = list(washes) + list(extra)
    layers = [None] * len(specs)
    fib = None
    band_f = None  # asset scale used by the band, reused so scrap tears match its grain

    def opacity(wsp, style):
        d = C.BAND_OPACITY_DEFAULT if style == "band" else C.SCRAP_OPACITY_DEFAULT
        return float(np.clip(float(wsp.get("opacity", d)), *C.WASH_OPACITY))

    def style_of(wsp):
        st = wsp.get("style", "scrap")
        return "scrap" if st in ("torn", "streaky") else st  # legacy names

    # --- bottom band(s): sized later; first pick asset + scale for scrap edges
    for i, wsp in enumerate(specs):
        if style_of(wsp) == "band":
            name = paper.pick(wsp.get("asset", "auto"), rng) if wsp.get("asset", "auto") else None
            wsp = dict(wsp, _asset=name, _flip=bool(wsp.get("flip", bool(rng.integers(2)))))
            specs[i] = wsp
            if name and band_f is None:
                A, _ = paper.load(name)
                band_f = (bw + 2 * C.BAND_PAD * bw) / A.shape[1]
    f = band_f or 0.6 * ss

    # --- scraps
    scrap_union = np.zeros(shape, bool)
    for i, wsp in enumerate(specs):
        st = style_of(wsp)
        if st == "band":
            continue
        op = opacity(wsp, st)
        if "poly_canvas" in wsp:
            cx, cy, w, h, ang = wsp["poly_canvas"]
        else:
            cx, cy = x0 + float(wsp["x"]) * bw, y0 + float(wsp["y"]) * bh
            w, h, ang = float(wsp["w"]) * bw, float(wsp["h"]) * bh, float(wsp.get("angle", 0.0))
        res = paper.scrap_layer(cx, cy, w, h, ang, shape, rng, f, ss) if paper.names() else None
        src = "asset-edges"
        if res is None:  # fallback: procedural torn scrap in the same spirit
            fib = fib if fib is not None else _fibres(shape, rng, ss)
            r = np.radians(ang)
            u, v, c = np.array([np.cos(r), -np.sin(r)]), np.array([np.sin(r), np.cos(r)]), np.array([cx, cy])
            corners = [c - u * w / 2 - v * h / 2, c + u * w / 2 - v * h / 2,
                       c + u * w / 2 + v * h / 2, c - u * w / 2 + v * h / 2]
            poly = _torn_polygon(corners, (True,) * 4, rng, min(C.TORN_ROUGH * ss, 0.18 * min(w, h)), 1.5 * ss)
            a, g, src = paper_alpha(poly, shape, 1.0, rng, ss, fib), np.full(shape, 0.95, np.float32), "procedural"
        else:
            a, g = res
        a = a * op * collage_mask
        layers[i] = (a, g, {"style": "scrap", "source": src, "opacity": op, "angle": round(ang, 1),
                            "cover": round(_cover(a, collage_mask, cm_area), 4)})
        scrap_union |= (a > C.WASH_VISIBLE) & collage_mask
    scrap_cover = float(scrap_union.sum() / cm_area)

    # --- bottom band: fit its height to the coverage budget (bisection)
    for i, wsp in enumerate(specs):
        if style_of(wsp) != "band":
            continue
        op = opacity(wsp, "band")
        want = float(np.clip(float(wsp.get("cover", C.BAND_COVER_DEFAULT)), *C.BAND_COVER))
        target = min(want, C.WASH_COVER_MAX - scrap_cover - 0.005)  # the 15 % cap is absolute
        if target < 0.01:
            layers[i] = None
            continue
        name = wsp["_asset"]
        if name:
            def make(hgt):
                a_, g_, _ = paper.band_layer(name, wsp["_flip"], (x0, y0, x1, y1), hgt, shape, ss,
                                             C.BAND_PAD * bw)
                a_ = a_ * op * collage_mask
                # union with scraps for the true total
                return a_, g_, float((((a_ > C.WASH_VISIBLE) & collage_mask) | scrap_union).sum() / cm_area) - scrap_cover
            lo, hi = 0.02 * bh, 1.3 * bh
            for _ in range(14):
                mid = (lo + hi) / 2
                if make(mid)[2] > target:
                    hi = mid
                else:
                    lo = mid
            a, g, got = make(lo)
            info = {"style": "band", "source": f"asset:{name}", "flip": wsp["_flip"], "opacity": op,
                    "cover_target": round(target, 3), "cover": round(got, 4)}
        else:  # procedural fallback
            fib = fib if fib is not None else _fibres(shape, rng, ss)
            edge = _band_edge_for_cover(collage_mask, target)
            for _ in range(4):
                poly = _band_poly((x0, y0, x1, y1), edge, np.random.default_rng(7), C.TORN_ROUGH * ss, 1.5 * ss, 0.0)
                a = paper_alpha(poly, shape, op, rng, ss, fib) * collage_mask
                got = _cover(a, collage_mask, cm_area)
                edge += (got - target) * bh * 0.9 if got > target else 0
                if got <= target:
                    break
            g = np.full(shape, 0.95, np.float32)
            info = {"style": "band", "source": "procedural", "opacity": op,
                    "cover_target": round(target, 3), "cover": round(got, 4)}
        layers[i] = (a, g, info)

    # --- composite in spec order
    alpha = np.zeros(shape, np.float32)
    tone = np.ones(shape, np.float32)
    used = []
    for a, g, info in [l for l in layers if l is not None]:
        new_alpha = a + alpha * (1 - a)
        tone = np.where(new_alpha > 1e-4, (g * a + tone * alpha * (1 - a)) / np.maximum(new_alpha, 1e-4), tone)
        alpha = new_alpha
        used.append(info)
    alpha = np.minimum(alpha, C.WASH_OPACITY[1]) * collage_mask  # hard silhouette clip: nothing outside
    return alpha.astype(np.float32), tone.astype(np.float32), used, _cover(alpha, collage_mask, cm_area)
