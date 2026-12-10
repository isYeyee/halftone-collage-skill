"""3x3 homogeneous transform helpers (image coords: x right, y down)."""
import numpy as np


def T(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], float)


def S(sx, sy):
    return np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], float)


def R(deg):
    """Positive degrees = counter-clockwise on screen."""
    a = np.deg2rad(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]], float)


def Sh(k):
    """Horizontal shear: x += k * y."""
    return np.array([[1, k, 0], [0, 1, 0], [0, 0, 1]], float)


def apply(M, pts):
    pts = np.asarray(pts, float)
    hom = np.c_[pts, np.ones(len(pts))]
    out = hom @ M.T
    return out[:, :2]


def bbox(pts):
    pts = np.asarray(pts, float)
    return pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()


def union_bbox(boxes):
    b = np.array(boxes, float)
    return b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()


def quad_from(x, y, w, h_left, h_right, rise=0.0):
    """Baseline runs from (x, y) to (x+w, y-rise); letter heights h_left → h_right.

    Covers upright (rise=0, hl=hr), skew (rise≠0), taper (hl>hr) and expanding
    perspective (hl<hr). Returns TL, TR, BR, BL.
    """
    bl = (x, y)
    br = (x + w, y - rise)
    tr = (x + w, y - rise - h_right)
    tl = (x, y - h_left)
    return np.array([tl, tr, br, bl], float)
