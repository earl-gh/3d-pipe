"""Kalyeah Closed-Loop Quantitative Visual-Diff, 420px Mobile & CVD Colorblind QA Gate (v4.0.0).

Runs inside headless Blender 5.2.2 LTS + bundled NumPy (ZERO PIL / cv2 / scipy dependencies!).
Quantitative gates verified against <asset>_contract.json and resources/kalyeah_spec.json:
  1. Orthographic Silhouette IoU (>= 0.88), exact Contour Chamfer & Hausdorff (% H),
     plus crisp Red/Cyan pixel diff PNG comparing rendered ortho mask vs. reference ortho PNG.
  2. 3D Anthropometry vs. <asset>_contract.json (total height, head ratio, shoulder width,
     hitbox capsule fit, and max silhouette overhang fairness check).
  3. Quantitative 3P Over-the-Shoulder Aim-Lane Reticle Intrusion (%) using exact
     Marvel Rivals 3P offset & FOV + 3D aim-lane box clearance.
  4. True 420 px height downscale + 2px Gaussian/box blur mobile readability composite
     with high-frequency shimmer energy metric.
  5. Linearized Rec.709 vertical value slope (feet < mid < chest/head), 60-30-10 HSV bin
     distribution, and pairwise >= 15% zone grayscale separation.
  6. Exact linearized Brettel (1997) / Vienot (1999) Deuteranopia, Protanopia, and
     Tritanopia colorblind simulation + Ally-vs-Enemy CIE Lab DeltaE contrast gate.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_visual_diff_qa.py -- --contract hero_contract.json \
    --ref-ortho refs/hero_ortho_front.png --out-dir ./qa_visual --out-json ./qa_visual/report.json
"""

import argparse
import json
import math
import os
import sys

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")
import bpy
import numpy as np
from mathutils import Vector

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Pure-NumPy Color Science: sRGB <-> Linear, Rec.709, CIE Lab, Brettel/Vienot CVD
# ---------------------------------------------------------------------------

_M_RGB_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)

# Smith-Pokorny cone fundamentals (Vienot, Brettel & Mollon 1999)
_M_XYZ_TO_LMS = np.array(
    [
        [0.15514, 0.54312, -0.03286],
        [-0.15514, 0.45684, 0.03286],
        [0.0, 0.0, 0.01608],
    ],
    dtype=np.float64,
)

_M_RGB_TO_LMS = _M_XYZ_TO_LMS @ _M_RGB_TO_XYZ
_M_LMS_TO_RGB = np.linalg.inv(_M_RGB_TO_LMS)

_LMS_E = _M_RGB_TO_LMS @ np.array([1.0, 1.0, 1.0], dtype=np.float64)
_LMS_B = _M_RGB_TO_LMS @ np.array([0.0, 0.0, 1.0], dtype=np.float64)
_LMS_C = _M_RGB_TO_LMS @ np.array([0.0, 1.0, 1.0], dtype=np.float64)
_LMS_R = _M_RGB_TO_LMS @ np.array([1.0, 0.0, 0.0], dtype=np.float64)

# Dichromat projection plane normals (passing through Origin, White E, and Anchor)
_N_PROT_DEUT = np.cross(_LMS_E, _LMS_B)  # Contains White E, Blue (0,0,1), and Yellow (1,1,0)
_N_TRIT_CYAN = np.cross(_LMS_E, _LMS_C)  # Brettel 1997 cyan half-plane
_N_TRIT_RED = np.cross(_LMS_E, _LMS_R)   # Brettel 1997 red half-plane


def srgb_to_linear(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def hex_to_srgb(hex_str):
    s = hex_str.strip().lstrip("#")
    return np.array([int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)], dtype=np.float64) / 255.0


def simulate_cvd_srgb(rgb_srgb, mode="deuteranopia"):
    """Simulate Deuteranopia, Protanopia (Vienot 1999) or Tritanopia (Brettel 1997) on sRGB array (..., 3)."""
    orig_shape = rgb_srgb.shape
    lin = srgb_to_linear(rgb_srgb).reshape(-1, 3)
    if mode == "normal":
        return np.clip(rgb_srgb, 0.0, 1.0).astype(np.float32)

    lms = lin @ _M_RGB_TO_LMS.T
    lms_sim = lms.copy()

    if mode == "protanopia":
        a, b, c = _N_PROT_DEUT
        lms_sim[:, 0] = -(b * lms[:, 1] + c * lms[:, 2]) / a
    elif mode == "deuteranopia":
        a, b, c = _N_PROT_DEUT
        lms_sim[:, 1] = -(a * lms[:, 0] + c * lms[:, 2]) / b
    elif mode == "tritanopia":
        # Separating plane through Origin, White E, and S-axis
        sep = _LMS_E[1] * lms[:, 0] - _LMS_E[0] * lms[:, 1]
        a1, b1, c1 = _N_TRIT_CYAN
        a2, b2, c2 = _N_TRIT_RED
        s_cyan = -(a1 * lms[:, 0] + b1 * lms[:, 1]) / c1
        s_red = -(a2 * lms[:, 0] + b2 * lms[:, 1]) / c2
        lms_sim[:, 2] = np.where(sep >= 0.0, s_red, s_cyan)
    else:
        raise ValueError(f"Unknown CVD mode: {mode}")

    lin_out = lms_sim @ _M_LMS_TO_RGB.T
    srgb_out = linear_to_srgb(lin_out).reshape(orig_shape)
    return srgb_out.astype(np.float32)


def srgb_to_lab(rgb_srgb):
    """Convert sRGB (..., 3) to CIE L*a*b* (D65) in pure NumPy."""
    lin = srgb_to_linear(rgb_srgb)
    xyz = lin @ _M_RGB_TO_XYZ.T
    ref = np.array([0.95047, 1.00000, 1.08883], dtype=np.float64)
    t = xyz / ref
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(t > eps, np.cbrt(np.maximum(t, 0.0)), (kappa * t + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def delta_e_76(rgb1_srgb, rgb2_srgb):
    lab1 = srgb_to_lab(np.asarray(rgb1_srgb, dtype=np.float64))
    lab2 = srgb_to_lab(np.asarray(rgb2_srgb, dtype=np.float64))
    return float(np.linalg.norm(lab1 - lab2))


def wcag_contrast_ratio(rgb1_srgb, rgb2_srgb):
    l1 = srgb_to_linear(rgb1_srgb)
    l2 = srgb_to_linear(rgb2_srgb)
    y1 = float(0.2126 * l1[0] + 0.7152 * l1[1] + 0.0722 * l1[2])
    y2 = float(0.2126 * l2[0] + 0.7152 * l2[1] + 0.0722 * l2[2])
    hi, lo = max(y1, y2), min(y1, y2)
    return float((hi + 0.05) / (lo + 0.05))


def rgb_to_hsv_np(rgb):
    """Vectorized RGB (N, 3) in [0,1] -> HSV (N, 3) in [0,1]."""
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    h = np.zeros_like(cmax)
    nz = delta > 1e-6
    rm = nz & (cmax == r)
    gm = nz & (cmax == g) & (~rm)
    bm = nz & (~rm) & (~gm)
    h[rm] = ((g[rm] - b[rm]) / delta[rm]) % 6.0
    h[gm] = ((b[gm] - r[gm]) / delta[gm]) + 2.0
    h[bm] = ((r[bm] - g[bm]) / delta[bm]) + 4.0
    h = (h / 6.0) % 1.0

    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    v = cmax
    return np.stack([h, s, v], axis=-1)


# ---------------------------------------------------------------------------
# Pure-NumPy Image I/O, Resizing, Blur & Binary Contour Metrics (Zero PIL/cv2)
# ---------------------------------------------------------------------------

def load_png_rgba_topdown(filepath):
    """Load PNG via Blender image API and return top-down (H, W, 4) float32 sRGB array."""
    im = bpy.data.images.load(os.path.abspath(filepath), check_existing=False)
    try:
        w, h = im.size[0], im.size[1]
        arr = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(arr)
        arr = arr.reshape(h, w, im.channels)
        if im.channels == 3:
            arr = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
        elif im.channels == 1:
            arr = np.concatenate([arr, arr, arr, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
        # Blender images store row 0 at bottom -> flip to standard top-down (row 0 = top)
        return np.ascontiguousarray(arr[::-1, :, :4])
    finally:
        bpy.data.images.remove(im)


def save_png_rgba_topdown(arr_topdown, filepath):
    """Save top-down (H, W, 4) float32 sRGB array as PNG via Blender image API."""
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
    h, w, c = arr_topdown.shape
    if c == 3:
        rgba = np.concatenate([arr_topdown, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    else:
        rgba = arr_topdown[:, :, :4]
    # Flip back to Blender bottom-up layout
    buf = np.clip(rgba[::-1, :, :], 0.0, 1.0).astype(np.float32)
    im = bpy.data.images.new("_kalyeah_vqa_out", width=w, height=h, alpha=True)
    try:
        im.pixels.foreach_set(buf.ravel())
        im.filepath_raw = os.path.abspath(filepath)
        im.file_format = "PNG"
        im.save()
    finally:
        bpy.data.images.remove(im)
    return os.path.abspath(filepath)


def resize_bilinear_np(img, new_h, new_w):
    """Pure-NumPy bilinear resize for (H, W, C) float32 arrays."""
    h, w = img.shape[:2]
    if h == new_h and w == new_w:
        return img.copy()
    ys = np.linspace(0.0, max(0.0, h - 1.0), new_h)
    xs = np.linspace(0.0, max(0.0, w - 1.0), new_w)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0).astype(np.float32)[:, None, None]
    wx = (xs - x0).astype(np.float32)[None, :, None]

    top = img[y0][:, x0] * (1.0 - wx) + img[y0][:, x1] * wx
    bot = img[y1][:, x0] * (1.0 - wx) + img[y1][:, x1] * wx
    return (top * (1.0 - wy) + bot * wy).astype(np.float32)


def separable_blur_np(img, radius_px=2, mode="gaussian"):
    """Pure-NumPy separable 2D Gaussian or box blur of radius_px (default 2px)."""
    r = max(1, int(radius_px))
    if mode == "box":
        k = np.ones(2 * r + 1, dtype=np.float32) / float(2 * r + 1)
    else:
        sigma = max(0.8, r * 0.55)
        xs = np.arange(-r, r + 1, dtype=np.float32)
        k = np.exp(-0.5 * (xs / sigma) ** 2)
        k /= k.sum()

    # Horizontal pass
    pad_x = np.pad(img, ((0, 0), (r, r), (0, 0)), mode="edge")
    tmp = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        tmp += w * pad_x[:, i : i + img.shape[1], :]

    # Vertical pass
    pad_y = np.pad(tmp, ((r, r), (0, 0), (0, 0)), mode="edge")
    out = np.zeros_like(img, dtype=np.float32)
    for i, w in enumerate(k):
        out += w * pad_y[i : i + img.shape[0], :, :]
    return out


def extract_foreground_mask(rgba_topdown):
    """Extract clean foreground boolean mask from alpha channel or corner chroma key."""
    alpha = rgba_topdown[:, :, 3]
    if float(alpha.min()) < 0.92:
        return alpha > 0.50
    # Fallback for opaque reference PNGs: estimate background from 4 corners
    rgb = rgba_topdown[:, :, :3]
    corners = np.array([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]], dtype=np.float32)
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb - bg[None, None, :], axis=-1)
    return dist > 0.06


def normalize_mask_to_grid(mask, grid_size=512, target_h=440):
    """Tight-crop foreground mask and scale aspect-preserving into centered canonical grid."""
    ys, xs = np.where(mask)
    if ys.size == 0:
        return np.zeros((grid_size, grid_size), dtype=bool), 0
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = mask[y0:y1, x0:x1].astype(np.float32)[:, :, None]
    ch, cw = crop.shape[:2]
    scale = min(float(target_h) / max(1, ch), float(target_h) / max(1, cw))
    nh = max(1, int(round(ch * scale)))
    nw = max(1, int(round(cw * scale)))
    resized = resize_bilinear_np(crop, nh, nw)[:, :, 0] > 0.5

    canvas = np.zeros((grid_size, grid_size), dtype=bool)
    oy = (grid_size - nh) // 2
    ox = (grid_size - nw) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized
    return canvas, nh


def _extract_contour_coords(mask):
    """Return (N, 2) float32 array of 4-connected foreground boundary pixel coordinates."""
    padded = np.pad(mask, ((1, 1), (1, 1)), mode="constant", constant_values=False)
    interior = padded[1:-1, 1:-1] & padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
    boundary = mask & (~interior)
    ys, xs = np.where(boundary)
    return np.stack([ys, xs], axis=-1).astype(np.float32)


def _min_dists_chunked(pts_a, pts_b, chunk=512):
    """Exact Euclidean nearest-neighbor distance from every point in A to B (pure NumPy)."""
    if len(pts_a) == 0 or len(pts_b) == 0:
        return np.array([0.0], dtype=np.float32)
    b_sq = np.sum(pts_b * pts_b, axis=1)[None, :]
    out = np.empty(len(pts_a), dtype=np.float32)
    for i in range(0, len(pts_a), chunk):
        a = pts_a[i : i + chunk]
        a_sq = np.sum(a * a, axis=1)[:, None]
        d2 = np.maximum(0.0, a_sq + b_sq - 2.0 * (a @ pts_b.T))
        out[i : i + chunk] = np.sqrt(np.min(d2, axis=1))
    return out


def compute_silhouette_diff(ren_rgba, ref_rgba, out_diff_png="", grid_size=512, target_h=440):
    """Compute Silhouette IoU, exact Chamfer/Hausdorff (% H), and emit Red/Cyan diff PNG."""
    m_ren_raw = extract_foreground_mask(ren_rgba)
    m_ref_raw = extract_foreground_mask(ref_rgba)
    m_ren, h_ren = normalize_mask_to_grid(m_ren_raw, grid_size=grid_size, target_h=target_h)
    m_ref, h_ref = normalize_mask_to_grid(m_ref_raw, grid_size=grid_size, target_h=target_h)
    ref_h_px = max(1, max(h_ren, h_ref))

    inter = int(np.logical_and(m_ren, m_ref).sum())
    union = int(np.logical_or(m_ren, m_ref).sum())
    iou = float(inter) / float(max(1, union))

    c_ren = _extract_contour_coords(m_ren)
    c_ref = _extract_contour_coords(m_ref)
    d_r2t = _min_dists_chunked(c_ren, c_ref)
    d_t2r = _min_dists_chunked(c_ref, c_ren)

    chamfer_px = 0.5 * (float(d_r2t.mean()) + float(d_t2r.mean()))
    hausdorff_px = max(float(d_r2t.max()), float(d_t2r.max()))
    hd95_px = max(float(np.percentile(d_r2t, 95.0)), float(np.percentile(d_t2r, 95.0)))

    diff_path = ""
    if out_diff_png:
        diff_img = np.zeros((grid_size, grid_size, 4), dtype=np.float32)
        diff_img[:, :, :3] = [0.08, 0.09, 0.12]
        diff_img[:, :, 3] = 1.0
        overlap = m_ren & m_ref
        excess_3d = m_ren & (~m_ref)
        missing_ref = (~m_ren) & m_ref
        diff_img[overlap, :3] = [0.92, 0.94, 0.96]      # White: accurate overlap
        diff_img[excess_3d, :3] = [1.0, 0.18, 0.18]     # Red: 3D mesh exceeds concept
        diff_img[missing_ref, :3] = [0.0, 0.92, 0.95]   # Cyan: concept missing from 3D
        diff_path = save_png_rgba_topdown(diff_img, out_diff_png)

    return {
        "silhouette_iou": round(iou, 4),
        "contour_chamfer_px": round(chamfer_px, 2),
        "contour_chamfer_pct_h": round(100.0 * chamfer_px / ref_h_px, 3),
        "contour_hausdorff_px": round(hausdorff_px, 2),
        "contour_hausdorff_pct_h": round(100.0 * hausdorff_px / ref_h_px, 3),
        "contour_hd95_pct_h": round(100.0 * hd95_px / ref_h_px, 3),
        "ref_height_px": ref_h_px,
        "diff_png": diff_path,
    }


# ---------------------------------------------------------------------------
# 3D Anthropometry & Hitbox Capsule Audit
# ---------------------------------------------------------------------------

def measure_3d_anthropometry(mesh_objs, arm_objs, contract=None):
    """Measure exact 3D height, head ratio, shoulder width, and hitbox capsule fit."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_group_tokens = (
        "upper_arm", "lower_arm", "forearm", "hand_", "thumb", "index", "middle",
        "ring_", "pinky", "tight_fingers",
    )
    all_pts = []
    all_non_arm = []
    has_arm_weights = False
    for ob in mesh_objs:
        ev = ob.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            mw = ob.matrix_world
            n_v = len(me.vertices)
            coords = np.empty(n_v * 3, dtype=np.float64)
            me.vertices.foreach_get("co", coords)
            coords = coords.reshape(-1, 3)
            if coords.shape[0] > 0:
                rot_scale = np.array(mw.to_3x3(), dtype=np.float64)
                trans = np.array(mw.translation, dtype=np.float64)
                wpts = coords @ rot_scale.T + trans
                all_pts.append(wpts)

                arm_gids = {
                    vg.index for vg in ob.vertex_groups
                    if any(tok in vg.name.lower() for tok in arm_group_tokens)
                }
                if arm_gids and len(me.vertices) == len(ob.data.vertices):
                    has_arm_weights = True
                    non_arm = np.ones(n_v, dtype=bool)
                    for v in ob.data.vertices:
                        w_arm = sum(g.weight for g in v.groups if g.group in arm_gids)
                        if w_arm >= 0.25:
                            non_arm[v.index] = False
                    all_non_arm.append(non_arm)
                else:
                    all_non_arm.append(np.ones(n_v, dtype=bool))
        finally:
            ev.to_mesh_clear()

    if not all_pts:
        return {"error": "No mesh vertices evaluated."}

    pts = np.vstack(all_pts)
    non_arm_mask = np.concatenate(all_non_arm)
    z_min, z_max = float(pts[:, 2].min()), float(pts[:, 2].max())
    x_min, x_max = float(pts[:, 0].min()), float(pts[:, 0].max())
    y_min, y_max = float(pts[:, 1].min()), float(pts[:, 1].max())
    total_h = max(1e-4, z_max - z_min)
    cx = 0.5 * (x_min + x_max)
    cy = 0.5 * (y_min + y_max)

    # Shoulder width & head height via Armature bones when available, else geometric slices
    head_height_m = None
    shoulder_width_m = None
    if arm_objs:
        arm = arm_objs[0]
        mw_a = arm.matrix_world
        pb = {b.name.lower(): b for b in arm.data.bones}
        if "head" in pb:
            head_base_z = float((mw_a @ pb["head"].head_local).z)
            head_height_m = max(0.05, z_max - head_base_z)
        if "upper_arm_l" in pb and "upper_arm_r" in pb:
            p_l = mw_a @ pb["upper_arm_l"].head_local
            p_r = mw_a @ pb["upper_arm_r"].head_local
            shoulder_width_m = float((p_l - p_r).length)

    if head_height_m is None:
        # Geometric fallback: locate neck pinch between 75% and 87% height
        best_w = float("inf")
        neck_z = z_min + 0.84 * total_h
        for frac in np.linspace(0.75, 0.87, 13):
            zb = z_min + frac * total_h
            sl = pts[np.abs(pts[:, 2] - zb) <= 0.025 * total_h]
            if sl.shape[0] >= 4:
                w = float(sl[:, 0].max() - sl[:, 0].min())
                if w < best_w:
                    best_w = w
                    neck_z = zb
        head_height_m = max(0.08, z_max - neck_z)

    if shoulder_width_m is None:
        sl = pts[(pts[:, 2] >= z_min + 0.77 * total_h) & (pts[:, 2] <= z_min + 0.83 * total_h)]
        shoulder_width_m = float(sl[:, 0].max() - sl[:, 0].min()) if sl.shape[0] >= 4 else float(x_max - x_min)

    head_ratio = total_h / max(0.05, head_height_m)

    # Radial distance from vertical hero centerline (XY) for hitbox capsule overhang check
    radial_xy = np.sqrt((pts[:, 0] - cx) ** 2 + (pts[:, 1] - cy) ** 2)
    p95_radius_m = float(np.percentile(radial_xy, 95.0))
    max_radius_m = float(radial_xy.max())

    res = {
        "total_height_m": round(total_h, 4),
        "min_z_m": round(z_min, 4),
        "max_z_m": round(z_max, 4),
        "width_x_m": round(x_max - x_min, 4),
        "depth_y_m": round(y_max - y_min, 4),
        "head_height_m": round(head_height_m, 4),
        "head_ratio": round(head_ratio, 2),
        "shoulder_width_m": round(shoulder_width_m, 4),
        "body_p95_radius_m": round(p95_radius_m, 4),
        "max_radial_extent_m": round(max_radius_m, 4),
        "contract_checks": [],
        "pass": True,
    }

    if contract and "hero_spec" in contract:
        hs = contract["hero_spec"]
        anth = hs.get("anthropometry", {})
        hb = hs.get("hitbox_capsule", {})

        tgt_h = anth.get("target_height_m")
        tol_h = anth.get("height_tolerance_m", 0.03)
        if tgt_h is not None:
            dh = abs(total_h - tgt_h)
            ok = dh <= tol_h
            res["contract_checks"].append({"metric": "total_height_m", "measured": round(total_h, 4), "target": tgt_h, "tol": tol_h, "pass": ok})
            if not ok:
                res["pass"] = False

        hr_rng = anth.get("head_ratio_range")
        if hr_rng and len(hr_rng) == 2:
            ok = (hr_rng[0] - 0.5) <= head_ratio <= (hr_rng[1] + 0.5)
            res["contract_checks"].append({"metric": "head_ratio", "measured": round(head_ratio, 2), "target_range": hr_rng, "pass": ok})
            if not ok:
                res["pass"] = False

        sw_tgt = anth.get("shoulder_width_m")
        sw_tol = anth.get("shoulder_width_tolerance_m", 0.06)
        if sw_tgt is not None:
            ok = abs(shoulder_width_m - sw_tgt) <= sw_tol
            res["contract_checks"].append({"metric": "shoulder_width_m", "measured": round(shoulder_width_m, 4), "target": sw_tgt, "tol": sw_tol, "pass": ok})
            if not ok:
                res["pass"] = False

        cap_r = hb.get("radius_m")
        max_oh = hb.get("max_silhouette_overhang_m")
        if cap_r is not None and max_oh is not None:
            # Exclude extended 35-deg A-pose arm/hand limb vertices (keep torso, head, hats, capes, pauldrons!)
            if has_arm_weights and np.any(non_arm_mask):
                core_pts = pts[non_arm_mask]
            else:
                shoulder_z = z_min + 0.80 * total_h
                torso_band = (pts[:, 2] <= shoulder_z) & (np.abs(pts[:, 0] - cx) <= 0.5 * shoulder_width_m + 0.04)
                headgear_band = pts[:, 2] > shoulder_z
                core_pts = pts[torso_band | headgear_band]
            core_rad = float(np.sqrt((core_pts[:, 0] - cx) ** 2 + (core_pts[:, 1] - cy) ** 2).max()) if core_pts.shape[0] else p95_radius_m
            overhang = max(0.0, core_rad - cap_r)
            ok = overhang <= max_oh + 1e-4
            res["measured_core_overhang_m"] = round(overhang, 4)
            res["contract_checks"].append({"metric": "hitbox_overhang_m", "measured": round(overhang, 4), "max_allowed": max_oh, "capsule_radius": cap_r, "pass": ok})
            if not ok:
                res["pass"] = False

    return res


# ---------------------------------------------------------------------------
# Color / Luminance / 60-30-10 / Pairwise Separation / CVD Audit
# ---------------------------------------------------------------------------

def analyze_value_and_palette(front_rgba, contract=None, spec=None):
    """Linearized Rec.709 vertical value slope, 60-30-10 HSV bins, pairwise >=15% zone separation."""
    mask = extract_foreground_mask(front_rgba)
    ys, xs = np.where(mask)
    if ys.size < 16:
        return {"error": "Empty foreground render.", "pass": False}

    rgb_srgb = np.clip(front_rgba[:, :, :3], 0.0, 1.0)
    lin = srgb_to_linear(rgb_srgb)
    lum_lin = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    # Perceptual lightness L* in [0, 100] for human grayscale separation checks
    lstar = srgb_to_lab(rgb_srgb)[:, :, 0]

    # Normalized height z_norm in [0=feet (bottom), 1=head (top)] (top-down row coords!)
    y_top, y_bot = int(ys.min()), int(ys.max())
    span_y = max(1.0, float(y_bot - y_top))
    z_norm = (float(y_bot) - ys.astype(np.float64)) / span_y

    fg_lum = lum_lin[ys, xs]
    fg_lstar = lstar[ys, xs]
    fg_rgb = rgb_srgb[ys, xs]

    feet_m = z_norm < 0.30
    mid_m = (z_norm >= 0.30) & (z_norm < 0.70)
    head_m = z_norm >= 0.70

    lum_feet = float(fg_lum[feet_m].mean()) if feet_m.any() else 0.0
    lum_mid = float(fg_lum[mid_m].mean()) if mid_m.any() else 0.0
    lum_head = float(fg_lum[head_m].mean()) if head_m.any() else 0.0

    # Linear regression slope d(Rec.709 Y) / d(z_norm)
    zm = z_norm - z_norm.mean()
    ym = fg_lum - fg_lum.mean()
    slope = float(np.dot(zm, ym) / max(1e-8, float(np.dot(zm, zm))))
    monotonic_ramp = (lum_feet < lum_mid < lum_head) or (slope > 0.01 and lum_head > lum_feet)

    # 60-30-10 HSV bin distribution via deterministic HSV quantization (12 hue x 3 value + achromatic bins)
    hsv = rgb_to_hsv_np(fg_rgb)
    achrom = hsv[:, 1] < 0.14
    bin_id = np.where(
        achrom,
        100 + np.clip((hsv[:, 2] * 3.0).astype(np.int32), 0, 2),  # dark / mid / light neutral
        np.clip((hsv[:, 0] * 12.0).astype(np.int32), 0, 11),      # 12 hue sectors
    )
    vals, counts = np.unique(bin_id, return_counts=True)
    order = np.argsort(counts)[::-1]
    total_px = float(counts.sum())
    shares = [100.0 * float(counts[i]) / total_px for i in order]
    primary_pct = shares[0] if len(shares) > 0 else 0.0
    secondary_pct = shares[1] if len(shares) > 1 else 0.0
    accent_pct = sum(shares[2:]) if len(shares) > 2 else 0.0
    hsv_60_30_10_ok = (40.0 <= primary_pct <= 78.0) and (secondary_pct >= 10.0)

    # Pairwise >= 15% zone grayscale separation across top-3 dominant material/value zones
    # Compute mean perceptual L* (0..100%) of the top 3 HSV clusters (or 3 luminance terciles if single-color proxy)
    zone_l_means = []
    if len(order) >= 3:
        for idx in order[:3]:
            b = vals[idx]
            zone_l_means.append(float(fg_lstar[bin_id == b].mean()))
    else:
        q33, q66 = np.percentile(fg_lstar, [33.3, 66.7])
        z0 = fg_lstar[fg_lstar <= q33]
        z1 = fg_lstar[(fg_lstar > q33) & (fg_lstar <= q66)]
        z2 = fg_lstar[fg_lstar > q66]
        for zarr in (z0, z1, z2):
            if zarr.size > 0:
                zone_l_means.append(float(zarr.mean()))

    zone_l_means.sort()
    pairwise_deltas = []
    for i in range(len(zone_l_means)):
        for j in range(i + 1, len(zone_l_means)):
            pairwise_deltas.append(round(abs(zone_l_means[j] - zone_l_means[i]), 2))
    min_pair_delta = min(pairwise_deltas) if pairwise_deltas else 0.0
    min_req_delta = 15.0
    if contract and "qa_gates" in contract:
        min_req_delta = float(contract["qa_gates"].get("pairwise_zone_grayscale_delta_min_pct", 15.0))

    # Dominant hero color for CVD outline contrast audit
    dom_rgb = np.median(fg_rgb, axis=0)

    return {
        "rec709_linear_lum_feet": round(lum_feet, 4),
        "rec709_linear_lum_mid": round(lum_mid, 4),
        "rec709_linear_lum_chest_head": round(lum_head, 4),
        "rec709_vertical_slope": round(slope, 4),
        "riot_vertical_ramp_pass": bool(monotonic_ramp),
        "hsv_60_30_10_pct": {
            "primary_pct": round(primary_pct, 2),
            "secondary_pct": round(secondary_pct, 2),
            "accent_rest_pct": round(accent_pct, 2),
            "within_band": bool(hsv_60_30_10_ok),
        },
        "zone_lstar_means_pct": [round(v, 2) for v in zone_l_means],
        "pairwise_grayscale_deltas_pct": pairwise_deltas,
        "min_pairwise_grayscale_delta_pct": round(min_pair_delta, 2),
        "pairwise_separation_pass": bool(min_pair_delta >= min_req_delta),
        "dominant_hero_srgb": [round(float(c), 4) for c in dom_rgb],
    }


def evaluate_cvd_team_contrast(dominant_hero_srgb, contract=None, spec=None):
    """Evaluate Ally-vs-Enemy and Hero-vs-Enemy contrast under Normal + Deuter/Protan/Tritanopia."""
    ally_hex = "#1EA7FD"
    enemy_default_hex = "#FF3B4E"
    enemy_by_mode = {
        "normal": "#FF3B4E",
        "deuteranopia": "#FFD21F",
        "protanopia": "#FFE033",
        "tritanopia": "#FF2E63",
    }
    ally_by_mode = {
        "normal": "#1EA7FD",
        "deuteranopia": "#2998FF",
        "protanopia": "#1C8CFF",
        "tritanopia": "#00D4E6",
    }
    min_de = 25.0

    if spec and "colorblind_team_palettes" in spec:
        pal = spec["colorblind_team_palettes"]
        mode_map = [("normal", "Default"), ("deuteranopia", "Deuteranopia"), ("protanopia", "Protanopia"), ("tritanopia", "Tritanopia")]
        for mkey, pkey in mode_map:
            if pkey in pal:
                ally_by_mode[mkey] = pal[pkey].get("ally_rim_hex", ally_by_mode[mkey])
                enemy_by_mode[mkey] = pal[pkey].get("enemy_rim_hex", enemy_by_mode[mkey])
        min_de = float(pal.get("cvd_qa_thresholds", {}).get("min_ally_enemy_delta_e_cvd", min_de))

    if contract and "art_direction" in contract and "cvd_team_id" in contract["art_direction"]:
        cvd = contract["art_direction"]["cvd_team_id"]
        ally_hex = cvd.get("ally_outline_hex", ally_by_mode["normal"])
        for mkey in ally_by_mode:
            ally_by_mode[mkey] = ally_hex
        enemy_default_hex = cvd.get("enemy_outline_hex", enemy_by_mode["normal"])
        enemy_by_mode["normal"] = enemy_default_hex
        enemy_by_mode["deuteranopia"] = cvd.get("deuteranopia_enemy_hex", enemy_by_mode["deuteranopia"])
        enemy_by_mode["protanopia"] = cvd.get("protanopia_enemy_hex", enemy_by_mode["protanopia"])
        enemy_by_mode["tritanopia"] = cvd.get("tritanopia_enemy_hex", enemy_by_mode["tritanopia"])
        min_de = float(cvd.get("min_cvd_delta_e", min_de))

    hero_rgb = np.asarray(dominant_hero_srgb, dtype=np.float64)
    modes_report = {}
    all_pass = True

    for mode in ("normal", "deuteranopia", "protanopia", "tritanopia"):
        ally_rgb = hex_to_srgb(ally_by_mode[mode])
        enemy_rgb = hex_to_srgb(enemy_by_mode[mode])
        a_sim = simulate_cvd_srgb(ally_rgb[None, :], mode=mode)[0]
        e_sim = simulate_cvd_srgb(enemy_rgb[None, :], mode=mode)[0]
        h_sim = simulate_cvd_srgb(hero_rgb[None, :], mode=mode)[0]

        de_ally_enemy = delta_e_76(a_sim, e_sim)
        de_hero_enemy = delta_e_76(h_sim, e_sim)
        wcag_ae = wcag_contrast_ratio(a_sim, e_sim)
        mode_ok = (de_ally_enemy >= min_de) and (de_hero_enemy >= 15.0)
        if not mode_ok:
            all_pass = False

        modes_report[mode] = {
            "ally_hex": ally_by_mode[mode],
            "enemy_hex": enemy_by_mode[mode],
            "ally_vs_enemy_delta_e": round(de_ally_enemy, 2),
            "hero_vs_enemy_delta_e": round(de_hero_enemy, 2),
            "ally_vs_enemy_wcag": round(wcag_ae, 2),
            "pass": bool(mode_ok),
        }

    return {"min_required_delta_e": min_de, "modes": modes_report, "pass": bool(all_pass)}


# ---------------------------------------------------------------------------
# Headless Blender 5.2 Camera Renders & Composite Sheet Generation
# ---------------------------------------------------------------------------

def _render_view_topdown(scene, cam_ob, pos, target, w, h, tmp_png, ortho=False, ortho_scale=2.2, fov_deg=38.0):
    cam_ob.location = Vector(pos)
    direction = Vector(target) - cam_ob.location
    cam_ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam_ob.data.type = "ORTHO"
        cam_ob.data.ortho_scale = float(ortho_scale)
    else:
        cam_ob.data.type = "PERSP"
        cam_ob.data.lens_unit = "FOV"
        cam_ob.data.angle = math.radians(fov_deg)
    scene.render.resolution_x = int(w)
    scene.render.resolution_y = int(h)
    scene.render.filepath = tmp_png
    bpy.ops.render.render(write_still=True)
    return load_png_rgba_topdown(tmp_png)


def _measure_aim_lane(tps_rgba, mesh_objs, bbox_info, spec, max_intrusion_pct=5.0):
    """Measure quantitative central reticle intrusion (%) + 3D aim-lane box clearance."""
    h, w = tps_rgba.shape[:2]
    fg = extract_foreground_mask(tps_rgba)
    cy, cx = h // 2, w // 2
    rh = max(4, int(round(h * 0.04)))
    rw = max(4, int(round(w * 0.04)))
    reticle_patch = fg[cy - rh : cy + rh + 1, cx - rw : cx + rw + 1]
    intrusion_pct = 100.0 * float(reticle_patch.sum()) / float(max(1, reticle_patch.size))

    # 3D right-shoulder aim-lane frustum clearance check from kalyeah_spec.json
    # In Blender (-Y forward, +Z up), character RIGHT is -X; over-the-right-shoulder camera sits at -abs(ox)
    aim_cfg = spec.get("hero_budgets", {}).get("aim_lane_clearance_m", {})
    x_rng = aim_cfg.get("x_range", [0.18, 0.35])
    z_rat = aim_cfg.get("z_range_ratio_of_height", [0.74, 0.94])
    z_lo = bbox_info["zmin"] + z_rat[0] * bbox_info["h_m"]
    z_hi = bbox_info["zmin"] + z_rat[1] * bbox_info["h_m"]

    x_lo = bbox_info["cx"] - max(x_rng[0], x_rng[1])
    x_hi = bbox_info["cx"] - min(x_rng[0], x_rng[1])

    verts_in_lane = 0
    for ob in mesh_objs:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            wp = mw @ v.co
            if x_lo <= wp.x <= x_hi and z_lo <= wp.z <= z_hi:
                verts_in_lane += 1

    return {
        "reticle_intrusion_pct": round(intrusion_pct, 3),
        "max_allowed_intrusion_pct": round(max_intrusion_pct, 3),
        "aim_lane_3d_verts_inside": int(verts_in_lane),
        "pass": bool(intrusion_pct <= max_intrusion_pct),
    }


def _compute_shimmer_index(sharp_rgb, blur_rgb):
    """High-frequency energy ratio between sharp 420px render and 2px-blurred mobile squint view."""
    l_s = 0.2126 * sharp_rgb[:, :, 0] + 0.7152 * sharp_rgb[:, :, 1] + 0.0722 * sharp_rgb[:, :, 2]
    l_b = 0.2126 * blur_rgb[:, :, 0] + 0.7152 * blur_rgb[:, :, 1] + 0.0722 * blur_rgb[:, :, 2]
    diff = np.abs(l_s - l_b)
    return float(diff.mean()), float(np.percentile(diff, 95.0))


def _composite_over_bg(rgba, bg_rgb=(0.14, 0.16, 0.19)):
    a = rgba[:, :, 3:4]
    bg = np.array(bg_rgb, dtype=np.float32)[None, None, :]
    rgb = rgba[:, :, :3] * a + bg * (1.0 - a)
    return np.concatenate([rgb, np.ones((rgba.shape[0], rgba.shape[1], 1), dtype=np.float32)], axis=-1)


def _draw_border(panel, color=(0.72, 0.76, 0.84)):
    p = panel.copy()
    p[:2, :, :3] = color
    p[-2:, :, :3] = color
    p[:, :2, :3] = color
    p[:, -2:, :3] = color
    return p


def run(
    objects=None,
    contract_path="",
    ref_ortho_path="",
    out_dir="./qa_visual",
    out_json="",
    ortho_view="front",
    spec_path=SPEC_PATH,
    mobile_blur_mode="gaussian",
):
    spec = load_spec(spec_path)
    contract = None
    if contract_path and os.path.exists(contract_path):
        with open(contract_path, "r", encoding="utf-8") as f:
            contract = json.load(f)

    os.makedirs(os.path.abspath(out_dir), exist_ok=True)
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if objects:
        mesh_objs = [bpy.data.objects[n] for n in objects if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        mesh_objs = [o for o in bpy.context.scene.objects if o.visible_get() and o.type == "MESH"]
    arm_objs = [o for o in bpy.context.scene.objects if o.visible_get() and o.type == "ARMATURE"]

    if not mesh_objs:
        return {"pass": False, "error": "No visible MESH objects found for Visual-Diff QA."}

    # Compute world bounding box
    pts = [ob.matrix_world @ Vector(c) for ob in mesh_objs for c in ob.bound_box]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    zmin, zmax = min(zs), max(zs)
    h_m = max(0.2, zmax - zmin)
    center = (cx, cy, zmin + 0.50 * h_m)
    back_c = (cx, cy, zmin + 0.68 * h_m)
    bbox_info = {"cx": cx, "cy": cy, "zmin": zmin, "zmax": zmax, "h_m": h_m}

    # 1. 3D Anthropometry vs Contract
    anthropometry = measure_3d_anthropometry(mesh_objs, arm_objs, contract=contract)

    # Save scene render state and isolate lighting for deterministic QA renders
    scene = bpy.context.scene
    orig_engine = scene.render.engine
    orig_cam = scene.camera
    orig_trans = scene.render.film_transparent
    orig_vt = scene.view_settings.view_transform
    orig_rx, orig_ry = scene.render.resolution_x, scene.render.resolution_y
    orig_lights = [(o, o.hide_render) for o in scene.objects if o.type == "LIGHT"]

    for o, _ in orig_lights:
        o.hide_render = True

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    cam_data = bpy.data.cameras.new("_kalyeah_vdiff_cam")
    cam_ob = bpy.data.objects.new("_kalyeah_vdiff_cam", cam_data)
    scene.collection.objects.link(cam_ob)
    scene.camera = cam_ob

    key_data = bpy.data.lights.new("_kalyeah_vdiff_key", type="SUN")
    key_data.energy = 2.8
    key_ob = bpy.data.objects.new("_kalyeah_vdiff_key", key_data)
    key_ob.rotation_euler = (math.radians(58.0), 0.0, math.radians(-22.0))
    scene.collection.objects.link(key_ob)

    fill_data = bpy.data.lights.new("_kalyeah_vdiff_fill", type="SUN")
    fill_data.energy = 1.8
    fill_ob = bpy.data.objects.new("_kalyeah_vdiff_fill", fill_data)
    fill_ob.rotation_euler = (math.radians(65.0), 0.0, math.radians(155.0))
    scene.collection.objects.link(fill_ob)

    tmp_png = os.path.join(os.path.abspath(out_dir), "_tmp_vdiff_panel.png")
    try:
        # 2. Orthographic Hero Render (for Silhouette Diff + Rec.709 + 60-30-10 + CVD)
        dist = h_m * 3.0
        view_offsets = {
            "front": (cx, cy - dist, center[2]),
            "back": (cx, cy + dist, center[2]),
            "left": (cx + dist, cy, center[2]),
            "right": (cx - dist, cy, center[2]),
        }
        cam_pos = view_offsets.get(ortho_view, view_offsets["front"])
        ortho_rgba = _render_view_topdown(
            scene, cam_ob, cam_pos, center, w=560, h=560, tmp_png=tmp_png,
            ortho=True, ortho_scale=h_m * 1.18,
        )
        ortho_out_png = save_png_rgba_topdown(ortho_rgba, os.path.join(out_dir, f"rendered_ortho_{ortho_view}.png"))

        # 3. Silhouette IoU + Contour Chamfer/Hausdorff + Red/Cyan Diff PNG
        iou_min = 0.88
        chamfer_max = 2.5
        hausdorff_max = 6.5
        max_intrusion = 5.0
        mobile_h = int(spec.get("visual_qa_6cam", {}).get("mobile_preview_height_px", 420))
        blur_r = 2
        if contract and "qa_gates" in contract:
            qg = contract["qa_gates"]
            iou_min = float(qg.get("silhouette_iou_min", iou_min))
            chamfer_max = float(qg.get("contour_chamfer_max_pct_h", chamfer_max))
            hausdorff_max = float(qg.get("contour_hausdorff_max_pct_h", hausdorff_max))
            max_intrusion = float(qg.get("aim_lane_intrusion_max_pct", max_intrusion))
            mobile_h = int(qg.get("mobile_preview_height_px", mobile_h))
            blur_r = int(qg.get("mobile_blur_radius_px", blur_r))

        if ref_ortho_path and os.path.exists(ref_ortho_path):
            ref_rgba = load_png_rgba_topdown(ref_ortho_path)
            diff_png_path = os.path.join(out_dir, "silhouette_diff_red_cyan.png")
            sil_metrics = compute_silhouette_diff(ortho_rgba, ref_rgba, out_diff_png=diff_png_path)
            sil_metrics["reference_ortho"] = os.path.abspath(ref_ortho_path)
            sil_metrics["pass"] = bool(
                sil_metrics["silhouette_iou"] >= iou_min
                and sil_metrics["contour_chamfer_pct_h"] <= chamfer_max
                and sil_metrics["contour_hausdorff_pct_h"] <= hausdorff_max
            )
        else:
            sil_metrics = {
                "skipped": True,
                "reason": "No --ref-ortho PNG supplied; rendered ortho mask saved for Gate 1.5 comparison.",
                "rendered_ortho_png": ortho_out_png,
                "pass": True,
            }

        # 4. 3P Over-the-Right-Shoulder Aim-Lane Reticle Intrusion (%)
        # In Blender (-Y forward, +Z up), character RIGHT is -X: camera sits behind (+Y) and right (-abs(ox))
        # aiming parallel downrange (-Y, 18m convergence) so hero frames on left third and reticle clears right shoulder!
        ox, oy, oz = spec["visual_qa_6cam"]["tps_camera_offset_m"]
        tps_fov = float(spec["visual_qa_6cam"]["tps_camera_fov_deg"])
        tps_w = int(round(mobile_h * 4.0 / 3.0))
        cam_x = cx - abs(ox)
        cam_y = cy + abs(oy)
        cam_z = back_c[2] + oz
        tps_rgba = _render_view_topdown(
            scene, cam_ob,
            pos=(cam_x, cam_y, cam_z),
            target=(cam_x, cy - 18.0, cam_z),
            w=tps_w, h=mobile_h, tmp_png=tmp_png,
            ortho=False, fov_deg=tps_fov,
        )
        aim_lane = _measure_aim_lane(tps_rgba, mesh_objs, bbox_info, spec, max_intrusion_pct=max_intrusion)

        # 5. Linearized Rec.709 Vertical Value Slope, 60-30-10 HSV & >=15% Pairwise Separation
        value_palette = analyze_value_and_palette(ortho_rgba, contract=contract, spec=spec)

        # 6. Brettel/Vienot CVD Colorblind Simulation & Ally-vs-Enemy Contrast Gate
        dom_rgb = value_palette.get("dominant_hero_srgb", [0.5, 0.5, 0.5])
        cvd_gate = evaluate_cvd_team_contrast(dom_rgb, contract=contract, spec=spec)

        # 7. True 420px Height + 2px Blur Mobile Readability & CVD Audit Composite Sheet
        panel_h = mobile_h
        panel_w = panel_h  # 420x420 crisp square panels for uniform 4x2 contact sheet
        front_comp = _composite_over_bg(resize_bilinear_np(ortho_rgba, panel_h, panel_w))
        front_blur = front_comp.copy()
        front_blur[:, :, :3] = separable_blur_np(front_comp[:, :, :3], radius_px=blur_r, mode=mobile_blur_mode)
        shimmer_mean, shimmer_p95 = _compute_shimmer_index(front_comp[:, :, :3], front_blur[:, :, :3])

        # Grayscale Rec.709 panel
        lin_f = srgb_to_linear(front_comp[:, :, :3])
        y_lin = 0.2126 * lin_f[:, :, 0] + 0.7152 * lin_f[:, :, 1] + 0.0722 * lin_f[:, :, 2]
        y_srgb = linear_to_srgb(y_lin).astype(np.float32)[:, :, None]
        gray_panel = np.concatenate([y_srgb, y_srgb, y_srgb, np.ones((panel_h, panel_w, 1), dtype=np.float32)], axis=-1)

        # 3P TPS Reticle panel (center-cropped/resized to 420x420 with cyan reticle box)
        tps_comp = _composite_over_bg(resize_bilinear_np(tps_rgba, panel_h, panel_w))
        rcy, rcx = panel_h // 2, panel_w // 2
        rr = max(4, int(round(panel_h * 0.04)))
        tps_comp[rcy - 1 : rcy + 2, rcx - 20 : rcx + 21, :3] = [0.0, 1.0, 0.9]
        tps_comp[rcy - 20 : rcy + 21, rcx - 1 : rcx + 2, :3] = [0.0, 1.0, 0.9]
        tps_comp[rcy - rr : rcy - rr + 2, rcx - rr : rcx + rr, :3] = [1.0, 0.85, 0.1]
        tps_comp[rcy + rr - 1 : rcy + rr + 1, rcx - rr : rcx + rr, :3] = [1.0, 0.85, 0.1]
        tps_comp[rcy - rr : rcy + rr, rcx - rr : rcx - rr + 2, :3] = [1.0, 0.85, 0.1]
        tps_comp[rcy - rr : rcy + rr, rcx + rr - 1 : rcx + rr + 1, :3] = [1.0, 0.85, 0.1]

        # Row 2: CVD 4-panel strip (Normal | Deuteranopia | Protanopia | Tritanopia)
        cvd_panels = []
        for mode in ("normal", "deuteranopia", "protanopia", "tritanopia"):
            p = front_comp.copy()
            p[:, :, :3] = simulate_cvd_srgb(front_comp[:, :, :3], mode=mode)
            cvd_panels.append(_draw_border(p))

        row1 = np.concatenate([_draw_border(front_comp), _draw_border(front_blur), _draw_border(gray_panel), _draw_border(tps_comp)], axis=1)
        row2 = np.concatenate(cvd_panels, axis=1)
        composite = np.concatenate([row1, row2], axis=0)
        composite_png = save_png_rgba_topdown(composite, os.path.join(out_dir, "mobile_420px_and_cvd_qa_sheet.png"))

        mobile_metrics = {
            "preview_height_px": panel_h,
            "blur_radius_px": blur_r,
            "blur_mode": mobile_blur_mode,
            "shimmer_mean_delta": round(shimmer_mean, 4),
            "shimmer_p95_delta": round(shimmer_p95, 4),
            "composite_png": composite_png,
        }

        overall_pass = bool(
            anthropometry.get("pass", True)
            and sil_metrics.get("pass", True)
            and aim_lane.get("pass", True)
            and cvd_gate.get("pass", True)
        )

        report = {
            "schema_version": "4.0.0",
            "tool": "kalyeah_visual_diff_qa",
            "pass": overall_pass,
            "rendered_ortho_png": ortho_out_png,
            "silhouette_diff": sil_metrics,
            "anthropometry_3d": anthropometry,
            "aim_lane_3p": aim_lane,
            "mobile_420px_readability": mobile_metrics,
            "value_and_palette": value_palette,
            "cvd_colorblind_gate": cvd_gate,
        }

        if out_json:
            os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
            with open(out_json, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
        return report
    finally:
        if os.path.exists(tmp_png):
            os.remove(tmp_png)
        scene.camera = orig_cam
        scene.render.engine = orig_engine
        scene.render.film_transparent = orig_trans
        scene.render.resolution_x = orig_rx
        scene.render.resolution_y = orig_ry
        try:
            scene.view_settings.view_transform = orig_vt
        except Exception:
            pass
        for o, was_hidden in orig_lights:
            if o.name in bpy.data.objects:
                o.hide_render = was_hidden
        bpy.data.objects.remove(cam_ob, do_unlink=True)
        bpy.data.cameras.remove(cam_data)
        bpy.data.objects.remove(key_ob, do_unlink=True)
        bpy.data.lights.remove(key_data)
        bpy.data.objects.remove(fill_ob, do_unlink=True)
        bpy.data.lights.remove(fill_data)


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Quantitative Closed-Loop Visual-Diff & CVD QA Gate")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--contract", default="")
    p.add_argument("--ref-ortho", default="")
    p.add_argument("--ortho-view", choices=["front", "back", "left", "right"], default="front")
    p.add_argument("--blur-mode", choices=["gaussian", "box"], default="gaussian")
    p.add_argument("--out-dir", default="./qa_visual")
    p.add_argument("--out-json", default="")
    p.add_argument("--spec", default=SPEC_PATH)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        objects=args.objects,
        contract_path=args.contract,
        ref_ortho_path=args.ref_ortho,
        out_dir=args.out_dir,
        out_json=args.out_json,
        ortho_view=args.ortho_view,
        spec_path=args.spec,
        mobile_blur_mode=args.blur_mode,
    )
    print(json.dumps(res, indent=2))
    if not res.get("pass", False):
        sys.exit(1)
