"""Torn-paper wash assets (`assets/wash/*.png`, SKILL.md §5.4).

The source PNGs are 100 % opaque scans of torn white paper on transparency.
They carry straight crop edges (bottom / sides), stray specks and thin scanner
lines; `load` removes the specks/lines and crops to the paper. Two uses:

- `band`  : a whole asset, freely stretched / flipped, laid along the bottom of
            the collage with every straight crop edge pushed outside the
            silhouette (so clipping hides it).
- `scrap` : a torn scrap assembled from four real torn edges cut out of the
            assets (top, bottom, left, right), so scraps share the exact edge
            character of the scans.

Opacity is never taken from the asset: callers multiply by the wash opacity.
"""
import functools

import cv2
import numpy as np
from PIL import Image

from . import constants as C

WASH_DIR = C.ROOT / "assets" / "wash"


def names():
    return sorted(p.stem for p in WASH_DIR.glob("*.png"))


@functools.lru_cache(maxsize=None)
def load(name):
    """→ (alpha, gray) float32, cropped to the paper, specks/lines removed,
    gray filled with the median paper tone outside the paper."""
    a = np.asarray(Image.open(WASH_DIR / f"{name}.png").convert("RGBA"))
    A = a[..., 3].astype(np.float32) / 255
    G = cv2.cvtColor(np.ascontiguousarray(a[..., :3]), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    n, lab, stats, _ = cv2.connectedComponentsWithStats((A > 0.5).astype(np.uint8), connectivity=8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = np.zeros(n, bool)
    keep[1:] = areas >= 0.005 * areas.max()
    core = keep[lab]
    near = cv2.dilate(core.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0  # keep AA fringe of kept paper
    A = A * near
    ys, xs = np.where(A > 0.02)
    A = A[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    G = G[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    med = float(np.median(G[A > 0.9]))
    G = np.where(A > 0.5, G, med).astype(np.float32)
    return A, G


def pick(spec_asset, rng):
    avail = names()
    if not avail:
        return None
    if spec_asset in (None, "auto"):
        return avail[int(rng.integers(len(avail)))]
    if spec_asset not in avail:
        raise FileNotFoundError(f"wash asset '{spec_asset}' not in {WASH_DIR} ({avail})")
    return spec_asset


def band_layer(name, flip, cbox_ss, height, shape, ss, pad):
    """Whole asset stretched to span the collage bbox (+pad each side), its flat
    bottom edge `pad` below the collage bottom, paper height `height` px."""
    A, G = load(name)
    if flip:
        A, G = A[:, ::-1], G[:, ::-1]
    x0, y0, x1, y1 = cbox_ss
    L, R, B = int(x0 - pad), int(x1 + pad), int(y1 + pad)
    w, h = max(2, R - L), max(2, int(height))
    a = cv2.resize(A, (w, h), interpolation=cv2.INTER_AREA)
    g = cv2.resize(G, (w, h), interpolation=cv2.INTER_AREA)
    out_a = np.zeros(shape, np.float32)
    out_g = np.ones(shape, np.float32)
    top = B - h
    ya, yb, xa, xb = max(0, top), min(shape[0], B), max(0, L), min(shape[1], R)
    out_a[ya:yb, xa:xb] = a[ya - top:yb - top, xa - L:xb - L]
    out_g[ya:yb, xa:xb] = g[ya - top:yb - top, xa - L:xb - L]
    out_a = cv2.GaussianBlur(out_a, (0, 0), 0.5 * ss)  # subtle feather, matching the scans' soft fringe
    return out_a, out_g, w / A.shape[1]


def _edge_window(A, rng, n_cols, depth, tries=1500):
    """A real torn edge from an asset: a window whose top row is open, bottom rows
    are solid paper, and each column is solid below its tear. The source window
    may be up to 3× narrower / taller than requested (it is stretched to fit —
    free non-uniform distortion of the assets is allowed)."""
    H, W = A.shape
    for _ in range(tries):
        n = int(n_cols / rng.uniform(1.0, 3.0))
        d = int(depth * rng.uniform(1.0, 3.0))
        if n < 8 or n >= W - 2 or d >= H - 2:
            continue
        c = int(rng.integers(0, W - n))
        r = int(rng.integers(0, H - d))
        win = A[r:r + d, c:c + n]
        sol = win > 0.5
        tail = max(2, d // 8)
        if sol[0].mean() > 0.05 or sol[-tail:].mean() < 0.97:
            continue
        first = np.argmax(sol, axis=0)
        if np.ptp(first) < 0.35 * d:
            continue  # too straight to read as a tear
        below = np.arange(d)[:, None] >= first[None, :]
        if sol[below].mean() < 0.94:
            continue
        return win
    return None


def scrap_layer(cx, cy, w, h, angle, shape, rng, f, ss):
    """Torn scrap w × h (canvas px) at (cx, cy), rotated `angle` (+ = CCW),
    edges cut from the assets at scale f (canvas px per asset px)."""
    w_i, h_i = max(8, int(w)), max(8, int(h))
    depth_c = max(4, int(0.4 * min(w_i, h_i)))
    depth_s = max(8, int(depth_c / f))
    assets = [load(n) for n in names()]
    if not assets:
        return None

    def edge(length_c):
        n = max(8, int(length_c / f))
        for k in rng.permutation(len(assets)):
            win = _edge_window(assets[k][0], rng, n, depth_s)
            if win is not None:
                return cv2.resize(win, (length_c, depth_c), interpolation=cv2.INTER_AREA)
        return None

    top, bot, left, right = edge(w_i), edge(w_i), edge(h_i), edge(h_i)
    if any(e is None for e in (top, bot, left, right)):
        return None
    a = np.ones((h_i, w_i), np.float32)
    a[:depth_c, :] *= top
    a[-depth_c:, :] *= bot[::-1, :]
    a[:, :depth_c] *= left.T
    a[:, -depth_c:] *= right.T[:, ::-1]
    Gs = assets[int(rng.integers(len(assets)))][1]
    gh, gw = min(Gs.shape[0], int(h_i / f) + 1), min(Gs.shape[1], int(w_i / f) + 1)
    gy, gx = int(rng.integers(0, Gs.shape[0] - gh + 1)), int(rng.integers(0, Gs.shape[1] - gw + 1))
    g = cv2.resize(Gs[gy:gy + gh, gx:gx + gw], (w_i, h_i), interpolation=cv2.INTER_AREA)
    M = cv2.getRotationMatrix2D((w_i / 2, h_i / 2), angle, 1.0)
    M[:, 2] += (cx - w_i / 2, cy - h_i / 2)
    H, W = shape
    out_a = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    out_g = cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=1)
    return cv2.GaussianBlur(out_a, (0, 0), 0.5 * ss), out_g
