"""Photo loading, polygon cutouts and per-placement transforms."""
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import geometry as g

MAX_SRC = 3000  # long side; halftone at 6 px pitch never needs more


def load_photo(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    s = min(1.0, MAX_SRC / max(im.size))
    if s < 1.0:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    return np.asarray(im)


@dataclass
class Element:
    id: str
    role: str            # hero | secondary | sticker
    photo: str
    poly: np.ndarray     # source pixels (N x 2)
    outline: float = 0.0  # px of retained context band around the cut, at 1x canvas scale
    label: str = ""


@dataclass
class Placement:
    element: str
    cx: float
    cy: float
    height: float
    sx: float = 1.0
    sy: float = 1.0
    rot: float = 0.0
    shear: float = 0.0
    flip: bool = False
    z: int = 0
    index: int = 0
    extra: dict = field(default_factory=dict)


def element_from_spec(spec, photos):
    img = photos[spec["photo"]]
    h, w = img.shape[:2]
    poly = np.array(spec["polygon"], float)
    if poly.max() <= 1.0001:  # normalized coords
        poly = poly * [w, h]
    return Element(id=spec["id"], role=spec.get("role", "secondary"), photo=spec["photo"],
                   poly=poly, outline=float(spec.get("outline", 0)), label=spec.get("label", ""))


def placement_matrix(el: Element, pl: Placement):
    """Source px → plan space. Uniform scale from `height`, then sx/sy distortion,
    shear, rotation, translate so the cut's bbox centre lands on (cx, cy)."""
    x0, y0, x1, y1 = g.bbox(el.poly)
    c0 = ((x0 + x1) / 2, (y0 + y1) / 2)
    k = pl.height / max(1.0, (y1 - y0))
    fx = -1.0 if pl.flip else 1.0
    return (g.T(pl.cx, pl.cy) @ g.R(pl.rot) @ g.Sh(pl.shear)
            @ g.S(fx * k * pl.sx, k * pl.sy) @ g.T(-c0[0], -c0[1]))


def render_placement(img, el: Element, M_canvas, shape, ss):
    """Warp a cutout onto a canvas of `shape` (H, W). Returns (rgb, binary mask)."""
    Hc, Wc = shape
    rgb = cv2.warpAffine(img, M_canvas[:2], (Wc, Hc), flags=cv2.INTER_AREA
                         if abs(np.linalg.det(M_canvas[:2, :2])) < 1 else cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)
    pts = g.apply(M_canvas, el.poly)
    mask = np.zeros((Hc, Wc), np.uint8)
    cv2.fillPoly(mask, [np.round(pts * 16).astype(np.int32)], 255, lineType=cv2.LINE_8, shift=4)
    if el.outline > 0:
        r = max(1, int(round(el.outline * ss)))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        mask = cv2.dilate(mask, k)
    return rgb, mask > 0
