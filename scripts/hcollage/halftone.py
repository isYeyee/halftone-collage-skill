"""Unified circular-dot AM halftone (SKILL.md §5.3)."""
import cv2
import numpy as np


def spot_threshold(shape, pitch, angle_deg, origin=(0.0, 0.0)):
    """Round-dot spot function, rank-linearised so coverage == ink fraction.

    Dots grow as discs until they touch (≈78.5 %), then the white holes shrink.
    """
    h, w = shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x -= origin[0]
    y -= origin[1]
    a = np.deg2rad(angle_deg)
    u = (x * np.cos(a) + y * np.sin(a)) / pitch
    v = (-x * np.sin(a) + y * np.cos(a)) / pitch
    fx = (u - np.floor(u)) * 2 - 1
    fy = (v - np.floor(v)) * 2 - 1
    rho2 = fx * fx + fy * fy
    rho = np.sqrt(rho2)
    inner = np.pi * rho2 / 4
    inv = np.clip(1.0 / np.maximum(rho, 1e-6), -1, 1)
    outer = np.sqrt(np.maximum(rho2 - 1, 0)) + rho2 * (np.pi / 4 - np.arccos(inv))
    return np.where(rho <= 1, inner, outer).astype(np.float32)


def prepare_tone(gray, mask, ss, pitch, contrast=0.9, gamma=1.0, local=1.4, local_wide=1.0,
                 brightness=0.0, tone_range=(0.24, 0.97)):
    """gray: float32 0..1 (1 = white). Returns tone map ready for screening.

    Coarse dots (13+ px) can only carry structure a couple of cells wide, so
    recognisability comes from *local* contrast, not global contrast:
    `local` boosts detail at ~1.5 dot cells (windows, lettering, fire escapes),
    `local_wide` at ~5 cells (facade planes, vehicle bodies). The result is then
    compressed into `tone_range` so the collage reads muted medium-gray: deepest
    shadows stay open dots (no solid black), highlights keep a few fine dots.
    """
    t = gray.astype(np.float32)
    cell = pitch * ss
    if local:
        t = t + local * (t - cv2.GaussianBlur(t, (0, 0), cell * 1.5))
    if local_wide:
        t = t + local_wide * (t - cv2.GaussianBlur(gray.astype(np.float32), (0, 0), cell * 5))
    t = np.clip(t, 0, 1)
    vals = t[mask]
    if vals.size:
        lo, hi = np.percentile(vals, [1.5, 98.5])
        t = np.clip((t - lo) / max(1e-3, hi - lo), 0, 1)
    t = np.clip((t - 0.5) * contrast + 0.5 + brightness, 0, 1)
    if gamma != 1.0:
        t = t ** gamma
    lo_t, hi_t = tone_range
    t = lo_t + (hi_t - lo_t) * t
    return cv2.GaussianBlur(t, (0, 0), cell * 0.12)


def screen(tone, mask, ss, pitch, angle, rng, grain=0.06, ink_max=0.97, aa=0.07):
    """tone 0..1 (1=white) → ink alpha 0..1 (black dots), clipped to mask."""
    cov = (1 - tone) * ink_max
    if grain > 0:
        cov = cov + rng.normal(0, grain, cov.shape).astype(np.float32)
    T = spot_threshold(tone.shape, pitch * ss, angle)
    ink = np.clip((cov - T) / aa + 0.5, 0, 1)
    return ink * mask.astype(np.float32)
