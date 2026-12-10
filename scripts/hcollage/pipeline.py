"""plan.json → <slug>_white_bg.png + <slug>_transparent.png + manifest.json.

Layer order (SKILL.md §5): base canvas → colour cutout assembly → unified halftone →
washes → display title → micro-caption.
"""
import copy
import json
import os
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import constants as C
from . import geometry as g
from . import halftone, layout, typography, wash
from .cutout import Placement, element_from_spec, load_photo, placement_matrix, render_placement


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "poster"


def _resolve(p, base):
    p = Path(p)
    if p.is_absolute():
        return p
    for root in (base, Path.cwd(), C.ROOT):
        if (root / p).exists():
            return root / p
    raise FileNotFoundError(p)


def _premul_over(P, A, value, alpha):
    """Composite a gray layer (value, alpha) over premultiplied (P, A)."""
    return value * alpha + P * (1 - alpha), alpha + A * (1 - alpha)


def _down(arr):
    return cv2.resize(arr, (C.W, C.H), interpolation=cv2.INTER_AREA)


def _save_png(path, arr8, mode):
    Image.fromarray(arr8, mode).save(path, dpi=(C.DPI, C.DPI), optimize=True)


def render(plan_path, out_dir=None, debug=True):
    plan_path = Path(plan_path).resolve()
    plan = json.loads(plan_path.read_text())
    base = plan_path.parent
    location = plan["location"]
    slug = plan.get("slug") or slugify(location)
    out = Path(out_dir) if out_dir else base / "out"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(int(plan.get("seed", 7)))
    ss = C.SS
    shape = (C.H * ss, C.W * ss)

    # ------------------------------------------------------------ elements
    photos = {k: load_photo(_resolve(v, base)) for k, v in plan["photos"].items()}
    elements = {e["id"]: element_from_spec(e, photos) for e in plan["elements"]}
    placements = []
    for i, p in enumerate(plan["placements"]):
        q = {k: v for k, v in p.items() if k in Placement.__dataclass_fields__}
        placements.append(Placement(**q, index=i))
    warns, uses = layout.validate(elements, placements)

    lay = plan.get("layout", {})
    if lay.get("tighten", True):
        layout.tighten(elements, placements, float(lay.get("min_overlap", 0.08)))
    overlaps, n_islands = layout.overlap_report(elements, placements)

    # ------------------------------------------------------------ even bottom edge (SKILL.md §4)
    polys = layout.plan_polys(elements, placements)
    cut_line = None
    if lay.get("even_bottom", True):
        cut_line, cbox_plan = layout.bottom_cut(polys, rng, tol=float(lay.get("bottom_tol", C.BOTTOM_TOL)))
    else:
        cbox_plan = g.union_bbox([g.bbox(p) for p in polys])

    # ------------------------------------------------------------ fit to safe area
    tspec = plan.get("title", {})
    pieces = tspec.get("pieces") or typography.auto_pieces(location)
    for p in pieces:
        p.setdefault("text", location.upper())
    tquads_plan = typography.piece_quads(pieces, cbox_plan)
    content_box = g.union_bbox([cbox_plan] + [g.bbox(q) for q in tquads_plan])
    G, fit = layout.fit_transform(content_box, lay)
    Gss = g.S(ss, ss) @ G
    keep = layout.cut_mask(g.apply(Gss, cut_line), shape) if cut_line is not None else np.ones(shape, bool)
    trimmed = {}

    # ------------------------------------------------------------ colour assembly (layer 2)
    rgb = np.full(shape + (3,), 255, np.uint8)
    gray = np.ones(shape, np.float32)
    cmask = np.zeros(shape, bool)
    label = np.full(shape, -1, np.int16)
    order = sorted(range(len(placements)), key=lambda i: (placements[i].z, i))
    for i in order:
        pl = placements[i]
        el = elements[pl.element]
        M = Gss @ placement_matrix(el, pl)
        crgb, m = render_placement(photos[el.photo], el, M, shape, ss)
        full = int(m.sum())
        m &= keep
        trimmed[i] = round(1 - m.sum() / max(1, full), 3)
        if trimmed[i] > 0.25:
            warns.append(f"bottom trim removed {trimmed[i]:.0%} of '{pl.element}' — recompose a flatter base")
        rgb[m] = crgb[m]
        # per-cutout auto-levels so mixed sources halftone uniformly
        cg = cv2.cvtColor(crgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        if m.any():
            lo, hi = np.percentile(cg[m], [1, 99])
            cg = np.clip((cg - lo) / max(0.05, hi - lo), 0, 1)
            spec_i = plan["placements"][i]
            # optional per-cutout local contrast (rescues low-contrast signage) and tone shift
            gm = float(spec_i.get("gamma", 1.0))  # >1 pulls faded/glared mid-tones (e.g. signage) darker
            if gm != 1.0:
                cg = cg ** gm
            k = float(spec_i.get("contrast", 1.0))
            if k != 1.0:
                cg = np.clip((cg - 0.5) * k + 0.5, 0, 1)
            cg = np.clip(cg * 0.94 + 0.03 + float(spec_i.get("tone", 0.0)), 0, 1)
        gray[m] = cg[m]
        cmask |= m
        label[m] = i

    # ------------------------------------------------------------ halftone (layer 3)
    hts = plan.get("halftone", {})
    # dot size: `scale` × the 6 px reference pitch, hard-bounded to 180–300 %
    scale_req = float(hts["scale"]) if "scale" in hts else (
        float(hts["pitch"]) / C.HT_PITCH_BASE if "pitch" in hts else C.HT_SCALE)
    ht_scale = float(np.clip(scale_req, *C.HT_SCALE_RANGE))
    if abs(ht_scale - scale_req) > 1e-6:
        warns.append(f"halftone scale {scale_req:.2f} clamped to {ht_scale:.2f} (bounds 1.8–3.0)")
    pitch = C.HT_PITCH_BASE * ht_scale
    angle = float(hts.get("angle", C.HT_ANGLE))
    trange = tuple(hts.get("tone_range", C.COLLAGE_TONE_RANGE))
    tone = halftone.prepare_tone(gray, cmask, ss, pitch, contrast=float(hts.get("contrast", C.COLLAGE_CONTRAST)),
                                 gamma=float(hts.get("gamma", 1.0)), local=float(hts.get("local", 1.4)),
                                 local_wide=float(hts.get("local_wide", 1.0)),
                                 brightness=float(hts.get("brightness", 0.0)), tone_range=trange)
    ink = halftone.screen(tone, cmask, ss, pitch, angle, rng, grain=float(hts.get("grain", 0.1)))

    # ------------------------------------------------------------ title geometry (needed for title wash)
    tquads = [g.apply(Gss, q) for q in tquads_plan]
    cb = np.argwhere(cmask)
    cbox_canvas = (cb[:, 1].min() / ss, cb[:, 0].min() / ss, cb[:, 1].max() / ss, cb[:, 0].max() / ss)

    # ------------------------------------------------------------ title masks (drawn at layer 5; needed for the title wash)
    blur_angle = float(tspec.get("blur_angle", C.BLUR_ANGLE))
    blur_len = float(tspec.get("blur_len", 20))
    tink, tsharp, tpieces = typography.render_title(pieces, tquads, shape, ss, rng, blur_angle, blur_len,
                                                    density=float(tspec.get("density", 0.9)))

    # ------------------------------------------------------------ washes (layer 4) — torn paper
    wspecs = list(plan.get("washes", []))
    wseed = int(plan.get("seed", 7)) + 1  # same seed for both passes → identical band shape
    walpha, wtone, wused, wcover = wash.render(wspecs, cbox_canvas, cmask, ss, np.random.default_rng(wseed))
    # Optional title buffer (SKILL.md §5.4): "wash": "auto" adds a torn scrap (cut from the
    # wash assets) behind each title piece that is not already on the bottom band.
    tw = tspec.get("wash", False)  # opt-in: the bottom band is the default buffer; scraps eat the 15 % budget
    if tw:
        tw = {"opacity": float(tw)} if isinstance(tw, (int, float)) and not isinstance(tw, bool) else (
            tw if isinstance(tw, dict) else {})
        extra = []
        for k, q in enumerate(tquads):
            pm = (tpieces[k] > 0.5) & cmask
            if tspec.get("wash", "auto") == "auto" and pm.any() and (walpha[pm] > 0.4).mean() >= 0.6:
                continue
            if not pm.any():
                continue
            q = np.asarray(q, float)
            top_v = q[1] - q[0]
            ang = float(np.degrees(np.arctan2(-top_v[1], top_v[0])))
            w_ = float(np.hypot(*top_v)) * float(tw.get("grow_w", 1.04))
            h_ = float((np.hypot(*(q[3] - q[0])) + np.hypot(*(q[2] - q[1]))) / 2) * float(tw.get("grow_h", 1.15))
            c = q.mean(0)
            extra.append({"style": "scrap", "poly_canvas": (c[0], c[1], w_, h_, ang),
                          "opacity": float(tw.get("opacity", C.SCRAP_OPACITY_DEFAULT))})
        if extra:
            walpha, wtone, wused, wcover = wash.render(wspecs, cbox_canvas, cmask, ss,
                                               np.random.default_rng(wseed), extra=extra)

    # ------------------------------------------------------------ title (layer 5)
    # Tone per piece: inverted light (white→gray) only when that word sits almost
    # entirely on a very dark mass (SKILL.md §5.5); otherwise dark ink.
    lum = (1 - ink) * (1 - walpha) + wtone * walpha
    lum_k = cv2.blur(lum, (int(pitch * ss * 3),) * 2)
    ramp = typography.light_ramp(shape, tquads)
    ink_req = tspec.get("ink", C.TITLE_INK)  # 0–255 or "#3c3c3c"
    ink_req = int(ink_req.lstrip("#")[:2], 16) if isinstance(ink_req, str) else int(ink_req)
    title_ink = int(np.clip(ink_req, *C.TITLE_INK_RANGE))
    if title_ink != ink_req:
        warns.append(f"title ink {ink_req} clamped to {title_ink} (#2D2D2D–#4E4E4E)")
    tval = np.full(shape, title_ink / 255, np.float32)  # dark pieces: deep charcoal
    modes, overs, lums = [], [], []
    for k, pm in enumerate(tpieces):
        under = pm > 0.5
        oc = float((under & cmask).sum() / max(1, under.sum()))
        mu = float(lum_k[under & cmask].mean()) if (under & cmask).any() else 1.0
        md = pieces[k].get("tone", tspec.get("tone", "auto"))
        if md == "auto":
            md = "light" if (oc > 0.85 and mu < 0.42) else "dark"
        if md == "light":
            foot = typography.motion_blur(pm, blur_angle, blur_len * ss * 1.5) > 0.01
            tval[foot] = ramp[foot]
        modes.append(md)
        overs.append(round(oc, 3))
        lums.append(round(mu, 3))
    mode = "/".join(modes)
    over_collage, mean_under = min(overs), min(lums)

    # ------------------------------------------------------------ compose (layers 2-5)
    P = np.zeros(shape, np.float32)
    A = np.zeros(shape, np.float32)
    P, A = _premul_over(P, A, 0.0, ink)
    P, A = _premul_over(P, A, wtone, walpha)
    P, A = _premul_over(P, A, tval, tink)
    P1, A1 = _down(P), _down(A)

    # ------------------------------------------------------------ caption (layer 6) — composited at 1x for crispness
    occ = _down(((ink > 0.05) | cmask | (tink > 0.05)).astype(np.float32)) > 0.01
    occ = cv2.dilate(occ.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool)
    tb1 = g.union_bbox([g.bbox(q / ss) for q in tquads])
    q0 = tquads[0] / ss
    title_angle = float(np.degrees(np.arctan2(-(q0[2][1] - q0[3][1]), q0[2][0] - q0[3][0])))
    cspec = plan.get("caption", {"anchor": "upper-right"})
    ccx, ccy, cang, cused = typography.place_caption(cspec, occ, cbox_canvas, tb1, title_angle)
    cap = typography.caption_image(ss, cang)
    cap1 = cv2.resize(cap, (max(1, round(cap.shape[1] / ss)), max(1, round(cap.shape[0] / ss))), interpolation=cv2.INTER_AREA)
    ch, cw = cap1.shape
    x0, y0 = int(round(ccx - cw / 2)), int(round(ccy - ch / 2))
    capA = np.zeros((C.H, C.W), np.float32)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(C.W, x0 + cw), min(C.H, y0 + ch)
    capA[ya:yb, xa:xb] = cap1[ya - y0:yb - y0, xa - x0:xb - x0]
    P1, A1 = _premul_over(P1, A1, C.CAPTION_GRAY / 255, capA)

    # ------------------------------------------------------------ export
    white = P1 + (1 - A1)  # over #FFFFFF
    w8 = np.clip(np.round(white * 255), 0, 255).astype(np.uint8)
    val = np.where(A1 > 1e-4, P1 / np.maximum(A1, 1e-4), 0)
    v8 = np.clip(np.round(val * 255), 0, 255).astype(np.uint8)
    a8 = np.clip(np.round(A1 * 255), 0, 255).astype(np.uint8)
    f_white = out / f"{slug}_white_bg.png"
    f_trans = out / f"{slug}_transparent.png"
    _save_png(f_white, np.dstack([w8] * 3), "RGB")
    _save_png(f_trans, np.dstack([v8, v8, v8, a8]), "RGBA")

    # ------------------------------------------------------------ measurements for QA
    lab1 = cv2.resize(label, (C.W, C.H), interpolation=cv2.INTER_NEAREST)
    vis = {i: int((lab1 == i).sum()) for i in range(len(placements))}
    tot = max(1, sum(vis.values()))
    role_share = {}
    for i, p in enumerate(placements):
        r = elements[p.element].role
        role_share[r] = role_share.get(r, 0) + vis[i] / tot
    hero_i = next(i for i, p in enumerate(placements) if elements[p.element].role == "hero")
    hero_m = label == hero_i
    hero_cover = float((hero_m & (tsharp > 0.5)).sum() / max(1, hero_m.sum()))
    content = _down(((cmask) | (tink > 0.05)).astype(np.float32)) > 0.02
    rows = np.where(content.sum(1) > 2)[0]
    cols = np.where(content.sum(0) > 2)[0]
    # bottom silhouette evenness (collage only, 1x)
    cm1 = _down(cmask.astype(np.float32)) > 0.5
    bc = np.where(cm1.any(0))[0]
    bots = C.H - 1 - np.argmax(cm1[::-1, bc], axis=0)
    span = (bc >= bc.min() + 0.08 * np.ptp(bc)) & (bc <= bc.max() - 0.08 * np.ptp(bc))
    chh = float(np.ptp(np.where(cm1.any(1))[0]))
    base_y = float(np.percentile(bots[span], C.BOTTOM_BASE_PCT))
    bottom_stats = {"baseline_y": round(base_y), "lowest_y": int(bots.max()),
                    "max_protrusion_px": round(float(bots.max() - base_y), 1),
                    "max_protrusion_frac": round(float(bots.max() - base_y) / chh, 4),
                    "spread_p10_p90_px": round(float(np.percentile(bots[span], 90) - np.percentile(bots[span], 10)), 1),
                    "cut": cut_line is not None}
    # tone: collage ink density (dot-cell average) vs title ink
    cell = max(3, int(round(pitch * ss)))
    dens = cv2.blur(ink, (cell, cell))
    tfoot = cv2.dilate((tink > 0.05).astype(np.uint8), np.ones((cell, cell), np.uint8)).astype(bool)
    core = cv2.erode(cmask.astype(np.uint8), np.ones((cell, cell), np.uint8)).astype(bool) & ~tfoot
    lum_final = cv2.blur(P + (1 - A), (int(4 * ss),) * 2)  # over white, ~4 px local mean
    tcore = (tsharp > 0.5) & (tval < 0.5) & cmask  # dark title pieces over the collage
    ccore = core & (walpha < 0.05)
    tone_stats = {"collage_ink_p99": round(float(np.percentile(dens[core], 99)), 3),
                  "collage_ink_mean": round(float(dens[core].mean()), 3),
                  "solid_black_share": round(float((dens[core] > 0.95).mean()), 4),
                  "title_ink_hex": f"#{title_ink:02X}{title_ink:02X}{title_ink:02X}",
                  "title_lum_median": round(float(np.median(lum_final[tcore])), 3) if tcore.any() else None,
                  "collage_lum_mean": round(float(lum_final[ccore].mean()), 3) if ccore.any() else None}
    manifest = {
        "location": location, "slug": slug, "plan": os.path.relpath(plan_path, out),
        "outputs": {"white_bg": f_white.name, "transparent": f_trans.name},  # relative to the manifest
        "canvas": {"w": C.W, "h": C.H, "dpi": C.DPI},
        "elements": {k: {"role": e.role, "photo": e.photo, "label": e.label, "uses": uses.get(k, 0)}
                     for k, e in elements.items()},
        "placements": [{"element": p.element, "role": elements[p.element].role, "cx": round(p.cx, 1),
                        "cy": round(p.cy, 1), "height": p.height, "sx": p.sx, "sy": p.sy, "rot": p.rot,
                        "shear": p.shear, "flip": p.flip, "overlap": overlaps[i],
                        "bottom_trimmed": trimmed.get(i, 0.0),
                        "visible_share": round(vis[i] / tot, 3)} for i, p in enumerate(placements)],
        "placement_count": len(placements),
        "islands": n_islands,
        "role_share": {k: round(v, 3) for k, v in role_share.items()},
        "fit": {k: round(v, 2) for k, v in fit.items()},
        "margins": {"top": int(rows.min()), "bottom": int(C.H - 1 - rows.max()),
                    "left": int(cols.min()), "right": int(C.W - 1 - cols.max())},
        "halftone": {"shape": "circle", "pitch_px": round(pitch, 2), "scale": round(ht_scale, 3),
                     "angle": angle, "tone_range": list(trange)},
        "tone": tone_stats,
        "bottom_edge": bottom_stats,
        "washes": wused,
        "wash_cover": round(wcover, 4),
        "wash_alpha_outside_silhouette": float(walpha[~cmask].max(initial=0)),
        "title": {"font": C.FONT_TITLE.name, "pieces": pieces, "blur_angle": blur_angle,
                  "blur_len": blur_len, "tone": mode, "piece_over_collage": overs, "piece_lum_under": lums,
                  "over_collage": round(over_collage, 3),
                  "lum_under": round(mean_under, 3), "hero_cover": round(hero_cover, 3),
                  "bbox": [round(v) for v in tb1]},
        "caption": {"text": C.CAPTION, "font": C.FONT_CAPTION.name, "size": C.CAPTION_SIZE,
                    "center": [round(ccx), round(ccy)], "angle": round(cang, 1), "anchor": cused,
                    "bbox": [xa, ya, xb, yb]},
        "warnings": warns,
    }
    (out / f"{slug}_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    if debug:
        dbg = out / "debug"
        dbg.mkdir(exist_ok=True)
        draft = cv2.resize(rgb, (C.W, C.H), interpolation=cv2.INTER_AREA)
        Image.fromarray(draft).save(dbg / f"{slug}_draft_color.png")
        Image.fromarray((_down(tone) * 255).astype(np.uint8)).save(dbg / f"{slug}_tone.png")
        Image.fromarray((_down(walpha) * 255).astype(np.uint8)).save(dbg / f"{slug}_wash_alpha.png")
        Image.fromarray((_down(gray) * 255).astype(np.uint8)).save(dbg / f"{slug}_gray.png")
        Image.fromarray((_down(ink) * 255).astype(np.uint8)).save(dbg / f"{slug}_ink.png")
    return manifest
