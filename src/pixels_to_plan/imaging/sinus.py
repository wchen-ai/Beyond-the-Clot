"""Sinuses of Valsalva (v9 median rule, de-taper fallback).

The step-1 profile cannot be used at the root: the skeleton frays where the aorta opens into
the outflow tract and the mask tapers toward zero, so the sinus is re-measured on fresh
centerline-perpendicular cuts of the mask.

Primary rule (v9)
  1. walk the root 45 mm of the centerline from the root tip; smooth it (5 points) and cut
     the aorta mask perpendicular to it at every point -> long / short axis per cut
  2. a cut is usable when long/short < 1.4142 (= 1/cos 45 deg: not more than 45 deg oblique)
     and short >= 20 mm
  3. START  = first usable cut from the tip
     WINDOW = usable cuts within 20 mm of centerline beyond START
  4. value  = MEDIAN long axis over the window, uncalibrated
  Gate: centerline length >= 150 mm.

Fallback (de-taper) when the primary rule has no usable window: on the step-1 clean profile,
find the first point from the root where the short axis reaches 20 mm and take the max long
axis over the next 8 mm.

Triage features (reported, never used to reject a value): plateau_mm = arc length over which
the window stays within 1 mm of its maximum; frac_slices_kept = usable cuts / cuts in the
20 mm arc; triage_flag = plateau < 4 mm or frac_slices_kept < 0.60.
"""
import numpy as np
from scipy.ndimage import uniform_filter1d, map_coordinates, label

from .geometry import build_perp_basis

RATIO_CAP = 1.4142
SINUS_WIN = 20.0
FLOOR = 20.0
MIN_CL_MM = 150.0
ROOT_MM = 45.0
R, P = 45.0, 0.5            # cut plane half-size and pixel (mm)
PLATEAU_TOL = 1.0
TRIAGE_PLATEAU_MM = 4.0
TRIAGE_FRAC_KEPT = 0.60

DETAPER_FLOOR_MM = 20.0
DETAPER_WIN_MM = 8.0
DETAPER_SEARCH_MM = 25.0
DETAPER_ROOT_TRIM = 10.0
DETAPER_GRID_MM = 0.5


def cut(mask, inv, center, n):
    """center-component perpendicular cut -> long, short, area (mm), or None."""
    n = n / (np.linalg.norm(n) + 1e-12)
    v1, v2 = build_perp_basis(n)
    npx = int(2 * R / P); g = np.linspace(-R, R, npx)
    ii, jj = np.meshgrid(g, g, indexing="ij")
    pts = center[None, None, :] + ii[..., None] * v1[None, None, :] + jj[..., None] * v2[None, None, :]
    vox = (inv[:3, :3] @ pts.reshape(-1, 3).T).T + inv[:3, 3]
    m = map_coordinates(mask, vox.T, order=0, mode="constant", cval=0).reshape(npx, npx)
    if m.sum() < 20:
        return None
    lab, k = label(m); cpix = npx // 2; cc = lab[cpix, cpix]
    if cc == 0:
        yy, xx = np.where(lab > 0)
        if len(yy) == 0:
            return None
        cc = lab[yy[np.argmin((yy - cpix) ** 2 + (xx - cpix) ** 2)],
                 xx[np.argmin((yy - cpix) ** 2 + (xx - cpix) ** 2)]]
    rows, cols = np.where(lab == cc)
    if len(rows) < 5:
        return None
    pts2 = np.column_stack([rows, cols]).astype(float) * P; c = pts2.mean(0)
    _, _, vt = np.linalg.svd(pts2 - c, full_matrices=False)
    pl = (pts2 - c) @ vt[0]; ps = (pts2 - c) @ vt[1]
    return dict(long=pl.max() - pl.min(), short=ps.max() - ps.min(), area=len(rows) * P * P)


def root_points(v6, cd):
    """Centerline points within ROOT_MM of the root tip, ordered from the tip.
    Returns (points, distance-from-tip, centerline indices)."""
    cl = np.asarray(v6["aorta"]["centerline"], float)
    p = cd["profile"]; arc = np.asarray(p["arc_mm"], float)
    rid = np.asarray([np.nan if v is None else v for v in p["region_id"]], float)
    asc = np.where(rid == 0)[0]
    if len(asc) == 0:
        asc = np.arange(len(arc))
    arch = np.where(rid == 1)[0]
    hi = arc[asc].mean() > (arc[arch].mean() if len(arch) else arc.mean())
    tip = asc[np.argmax(arc[asc])] if hi else asc[np.argmin(arc[asc])]
    d = np.abs(arc - arc[tip])
    idx = np.where(d <= ROOT_MM)[0]; idx = idx[np.argsort(d[idx])]
    return cl[idx], d[idx], idx


def v9_sinus(v6, cd, mask, inv, cap=RATIO_CAP, win_mm=SINUS_WIN):
    """Primary sinus rule. `mask` = boolean aorta mask, `inv` = inverse of its affine."""
    v6len = v6["aorta"].get("length_mm", np.nan)
    if v6len is None or not (v6len == v6len) or v6len < MIN_CL_MM:
        return dict(reliable=False, reason=f"centerline length {v6len} mm < {MIN_CL_MM:.0f} mm")
    pts, dist, cl_idx = root_points(v6, cd)
    if len(pts) < 6:
        return dict(reliable=False, reason="too few root centerline points")
    ps = uniform_filter1d(pts, 5, axis=0, mode="nearest")
    tg = np.gradient(ps, axis=0)
    tg /= (np.linalg.norm(tg, axis=1, keepdims=True) + 1e-9)
    longs = np.full(len(ps), np.nan)
    shorts = np.full(len(ps), np.nan)
    for i in range(len(ps)):
        m = cut(mask, inv, ps[i], tg[i])
        if m:
            longs[i], shorts[i] = m["long"], m["short"]
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = longs / shorts
    ok = (ratio < cap) & (shorts >= FLOOR) & np.isfinite(ratio)
    recut = dict(dist_mm=dist, long_mm=longs, short_mm=shorts, usable=ok)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return dict(reliable=False, reason="no cut under the 45 deg cap with short axis >= 20 mm",
                    recut=recut)
    start = idx[0]
    in_arc = (dist >= dist[start]) & (dist <= dist[start] + win_mm)
    w = np.where(in_arc & (ratio < cap) & (shorts >= FLOOR) & np.isfinite(longs))[0]
    if len(w) == 0:
        return dict(reliable=False, reason="empty sinus window", recut=recut)
    y = longs[w]
    med, mx = float(np.median(y)), float(y.max())
    i_med = int(w[np.argmin(np.abs(y - med))])
    on_plat = w[longs[w] >= mx - PLATEAU_TOL]
    plateau = float(dist[on_plat].max() - dist[on_plat].min()) if len(on_plat) else 0.0
    frac_kept = float(len(w) / in_arc.sum()) if in_arc.sum() else float("nan")
    return dict(
        reliable=True,
        diameter_mm=round(med, 2),
        max_long_mm=round(mx, 2),
        n_planes=int(len(w)),
        start_mm_from_tip=round(float(dist[start]), 2),
        window_end_mm_from_tip=round(float(dist[start]) + win_mm, 2),
        plateau_mm=round(plateau, 1),
        frac_slices_kept=round(frac_kept, 3),
        n_rejected_before_start=int(start),
        triage_flag=bool(plateau < TRIAGE_PLATEAU_MM or (frac_kept == frac_kept and frac_kept < TRIAGE_FRAC_KEPT)),
        plane={"cl_index": int(cl_idx[i_med]), "center": ps[i_med].tolist(), "normal": tg[i_med].tolist(),
               "mm_from_tip": round(float(dist[i_med]), 2)},
        recut=recut,
    )


def detaper_sinus(arc_mm, short_mm, long_mm, region_id=None, root_end=None,
                  floor=DETAPER_FLOOR_MM, win=DETAPER_WIN_MM, search=DETAPER_SEARCH_MM,
                  root_trim=DETAPER_ROOT_TRIM, grid=DETAPER_GRID_MM):
    """De-taper one aortic diameter profile. Returns a dict (or None if too short).

    Keys: root_end, old_short_mm, old_long_mm (pre-fix, max in last root_trim mm),
          was_dropped (old_short < floor), ramp_end_mm (s*), recovered,
          detaper_short_mm, detaper_long_mm.
    """
    arc = np.asarray(arc_mm, float); sh = np.asarray(short_mm, float); lo = np.asarray(long_mm, float)
    if arc.size < 10:
        return None

    # --- 1. locate the root tip ---
    if root_end in ("max_arc", "min_arc"):
        root_arc = arc.max() if root_end == "max_arc" else arc.min()
    elif region_id is not None:
        rid = np.asarray(region_id)
        if (rid == 0).any():
            hi = arc[rid == 0].mean() > (arc[rid == 1].mean() if (rid == 1).any() else arc.mean())
        else:
            hi = True
        root_arc = arc.max() if hi else arc.min()
        root_end = "max_arc" if root_arc == arc.max() else "min_arc"
    else:
        raise ValueError("provide region_id (0=asc/1=arch/2=desc) or root_end='max_arc'/'min_arc'")

    s = np.abs(arc - root_arc)
    o = np.argsort(s); s = s[o]; sh = sh[o]; lo = lo[o]

    # --- 2. legacy pre-fix value: max in the last root_trim mm ---
    w0 = s <= root_trim
    old_short = float(np.nanmax(sh[w0])) if w0.any() else np.nan
    old_long = float(np.nanmax(lo[w0])) if w0.any() else np.nan
    dropped = bool(np.isfinite(old_short) and old_short < floor)
    base = dict(root_end=root_end, old_short_mm=round(old_short, 1),
                old_long_mm=round(old_long, 1), was_dropped=dropped)

    # --- 3. de-taper: resample, find ramp end, measure past it ---
    if s.max() < root_trim:
        return {**base, "ramp_end_mm": np.nan, "recovered": False,
                "detaper_short_mm": round(old_short, 1), "detaper_long_mm": round(old_long, 1)}
    g = np.arange(0, min(search + win, s.max()), grid)
    Sh = np.interp(g, s, sh); Lo = np.interp(g, s, lo)
    within = g <= search
    hit = np.where(within & (Sh >= floor))[0]
    if hit.size == 0:                      # root never opens up -> unmeasurable
        return {**base, "ramp_end_mm": np.nan, "recovered": False,
                "detaper_short_mm": round(float(Sh[within].max()), 1),
                "detaper_long_mm": round(float(Lo[within].max()), 1)}
    s_star = float(g[hit[0]])
    wpast = (g >= s_star) & (g <= s_star + win)
    return {**base, "ramp_end_mm": round(s_star, 1), "recovered": True,
            "detaper_short_mm": round(float(Sh[wpast].max()), 1),
            "detaper_long_mm": round(float(Lo[wpast].max()), 1),
            "_mm_from_tip_at_max": float(g[wpast][np.argmax(Lo[wpast])])}


def measure_sinus(v6, cd, mask, inv):
    """Primary rule, else de-taper fallback. Returns a dict with `diameter_mm` (None when
    neither rule can measure the root) and `method` in {"v9_median", "detaper_fallback", None}."""
    v9 = v9_sinus(v6, cd, mask, inv)
    if v9.get("reliable"):
        return {**v9, "method": "v9_median"}
    p = cd.get("profile") or {}
    det = None
    if p.get("arc_mm"):
        det = detaper_sinus(np.array(p["arc_mm"], float), np.array(p["short_clean_mm"], float),
                            np.array(p["long_clean_mm"], float), np.array(p["region_id"], int))
    out = {"method": None, "diameter_mm": None, "primary_rule_failure": v9.get("reason"),
           "recut": v9.get("recut")}
    if det and det.get("recovered"):
        cl = np.asarray(v6["aorta"]["centerline"], float)
        arc = np.asarray(p["arc_mm"], float)
        root_arc = arc.max() if det["root_end"] == "max_arc" else arc.min()
        s = det.pop("_mm_from_tip_at_max")
        i = int(np.argmin(np.abs(np.abs(arc - root_arc) - s)))
        tg = np.gradient(cl, axis=0)
        tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-10)
        out.update(method="detaper_fallback", diameter_mm=det["detaper_long_mm"],
                   start_mm_from_tip=det["ramp_end_mm"],
                   window_end_mm_from_tip=round(det["ramp_end_mm"] + DETAPER_WIN_MM, 2),
                   plane={"cl_index": i, "center": cl[i].tolist(), "normal": tg[i].tolist(),
                          "mm_from_tip": round(s, 2)},
                   detaper=det)
    elif det:
        det.pop("_mm_from_tip_at_max", None)
        out["detaper"] = det
    return out
