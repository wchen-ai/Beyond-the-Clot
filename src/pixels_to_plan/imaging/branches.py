"""Supra-aortic branch centerlines, branch-territory removal ("clean" aorta), the
perpendicular diameter profile and the inter-branch arch reading.

Functions in this module are copied verbatim from the study pipeline that produced the
published measurements; only the module layout changed.
"""
import numpy as np
import nibabel as nib
from scipy import ndimage
from scipy.interpolate import splprep, splev
from scipy.spatial import cKDTree
from skimage.morphology import skeletonize
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .geometry import (AORTA_LABEL, build_perp_basis, measure_perp_slice,  # noqa: F401
                       measure_all_perpendicular, extract_centerline_v4, segment_regions_v4)


BRANCH_LABELS = {
    54: ("brachiocephalic", "#00E5FF"),
    56: ("left_subclavian", "#FF4081"),
    58: ("left_common_carotid", "#FFD600"),
}


def _largest_component_skeleton(mask, spacing):
    """Skeletonize a binary mask and keep the largest connected component of the skeleton."""
    skel = skeletonize(mask.astype(np.uint8)).astype(np.uint8)
    pts = np.argwhere(skel > 0)
    if len(pts) < 4:
        return None, None
    G = nx.Graph()
    pt_set = set(map(tuple, pts))
    for p in pts:
        G.add_node(tuple(p))
    offsets = [(di, dj, dk)
               for di in (-1, 0, 1) for dj in (-1, 0, 1) for dk in (-1, 0, 1)
               if not (di == 0 and dj == 0 and dk == 0)]
    for p in pts:
        i, j, k = p
        for di, dj, dk in offsets:
            nb = (i + di, j + dj, k + dk)
            if nb in pt_set:
                d = np.sqrt((di * spacing[0]) ** 2 + (dj * spacing[1]) ** 2 + (dk * spacing[2]) ** 2)
                G.add_edge(tuple(p), nb, weight=d)
    if G.number_of_nodes() == 0:
        return None, None
    largest = max(nx.connected_components(G), key=len)
    return G.subgraph(largest).copy(), pts


def extract_branch_centerline(mask, spacing, affine, n_out=120, smooth_factor=4.0):
    """
    Skeletonize a branch-vessel mask -> longest path -> spline-smoothed world points.
    No twist removal — branches are short and topologically simple.
    Returns (cl_world Nx3, n_voxels) or (None, n_voxels) if not enough skeleton.
    """
    n_vox = int(mask.sum())
    if n_vox < 30:
        return None, n_vox

    G_main, _ = _largest_component_skeleton(mask, spacing)
    if G_main is None or G_main.number_of_nodes() < 4:
        return None, n_vox

    start = next(iter(G_main.nodes()))
    lengths1 = nx.single_source_dijkstra_path_length(G_main, start)
    far1 = max(lengths1, key=lengths1.get)
    lengths2 = nx.single_source_dijkstra_path_length(G_main, far1)
    far2 = max(lengths2, key=lengths2.get)
    path = nx.dijkstra_path(G_main, far1, far2)

    cl_voxel = np.array(path, dtype=float)
    cl_world = nib.affines.apply_affine(affine, cl_voxel)

    if len(cl_world) < 4:
        return cl_world, n_vox

    k = 3 if len(cl_world) >= 4 else 2
    try:
        tck, _ = splprep(
            [cl_world[:, 0], cl_world[:, 1], cl_world[:, 2]],
            s=len(cl_world) * smooth_factor, k=k,
        )
        u_fine = np.linspace(0, 1, max(n_out, len(cl_world)))
        cl_smooth = np.array(splev(u_fine, tck)).T
        return cl_smooth, n_vox
    except Exception:
        return cl_world, n_vox


def _polyline_length_mm(cl):
    if cl is None or len(cl) < 2:
        return 0.0
    return float(np.linalg.norm(np.diff(cl, axis=0), axis=1).sum())


def stitch_branch_to_aorta(branch_cl, aorta_cl):
    """
    Option A stitch.
    - Identify which branch endpoint is closer to the aorta centerline -> that's "proximal".
    - Reorder the branch so proximal end is first.
    - Find nearest aorta centerline point to the proximal endpoint -> junction.
    - Prepend the junction point to the branch so it geometrically attaches to the aorta.
    Returns dict: stitched_cl (Mx3), junction_idx (into aorta_cl), junction_point (3,),
                  proximal_dist_mm, was_reversed (bool).
    """
    end_a = branch_cl[0]
    end_b = branch_cl[-1]
    da = np.linalg.norm(aorta_cl - end_a, axis=1)
    db = np.linalg.norm(aorta_cl - end_b, axis=1)
    min_a = float(da.min())
    min_b = float(db.min())
    if min_a <= min_b:
        proximal_min_dist = min_a
        junction_idx = int(np.argmin(da))
        ordered = branch_cl
        was_reversed = False
    else:
        proximal_min_dist = min_b
        junction_idx = int(np.argmin(db))
        ordered = branch_cl[::-1]
        was_reversed = True

    junction_point = aorta_cl[junction_idx].copy()
    stitched = np.vstack([junction_point[None, :], ordered])
    return {
        "stitched_cl": stitched,
        "junction_idx": junction_idx,
        "junction_point": junction_point,
        "proximal_min_dist_mm": round(float(proximal_min_dist), 2),
        "was_reversed": was_reversed,
    }


def _avg_diameter_mm(mask, cl_world, spacing):
    voxel_vol = float(spacing[0] * spacing[1] * spacing[2])
    vol_mm3 = float(mask.sum()) * voxel_vol
    L = _polyline_length_mm(cl_world)
    if L < 1.0 or vol_mm3 <= 0:
        return 0.0
    A = vol_mm3 / L
    return 2.0 * np.sqrt(A / np.pi)


def estimate_branch_proximal_diameter(branch_mask, raw_cl, was_reversed, affine, spacing,
                                      target_mm_in=5.0):
    """
    Equivalent diameter at the proximal (aorta-side) end of the branch, computed from a
    perpendicular cross-section ~target_mm_in mm into the branch.
    Falls back to volume/length avg if perp slice fails.
    Returns (diam_mm, method, debug).
    """
    if raw_cl is None or len(raw_cl) < 5:
        return _avg_diameter_mm(branch_mask, raw_cl, spacing), "avg_volume", {}

    cl = np.asarray(raw_cl, dtype=float)
    if was_reversed:
        cl = cl[::-1]  # so cl[0] = proximal (aorta-side) endpoint

    seg_lens = np.linalg.norm(np.diff(cl, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    target = float(min(target_mm_in, max(cum[-1] * 0.2, 2.0)))
    idx = int(np.searchsorted(cum, target))
    idx = max(idx, 1)
    idx = min(idx, len(cl) - 2)

    p_prev = cl[max(idx - 1, 0)]
    p_next = cl[min(idx + 1, len(cl) - 1)]
    tangent = p_next - p_prev
    tn = np.linalg.norm(tangent)
    if tn < 1e-6:
        return _avg_diameter_mm(branch_mask, raw_cl, spacing), "avg_volume", {}
    tangent /= tn

    inv_aff = np.linalg.inv(affine)
    long_d, short_d, area = measure_perp_slice(
        branch_mask.astype(np.uint8), cl[idx], tangent, inv_aff,
        radius_mm=15, pixel_mm=0.4,
    )
    if area > 1.0 and 1.0 < short_d < 30.0:
        eq_diam = 2.0 * np.sqrt(area / np.pi)
        return float(eq_diam), "perp_eq_area", {
            "long_d_mm": float(round(long_d, 2)),
            "short_d_mm": float(round(short_d, 2)),
            "area_mm2": float(round(area, 2)),
            "measured_at_arc_mm": float(round(cum[idx], 2)),
        }
    return _avg_diameter_mm(branch_mask, raw_cl, spacing), "avg_volume", {}


def divide_aorta_pipe_projection(full_aorta_mask, aorta_cl, branches_out, affine,
                                 diameter_pad_mm=2.0, per_branch_pad=None):
    """
    Pipe-projection partition of the aorta along its centerline.

    For each branch with a junction and a proximal diameter D, claim aortic centerline
    points whose arc-length distance from the junction is <= (D + diameter_pad_mm)/2.
    The pad widens each slab on both sides by diameter_pad_mm/2 — adds robustness for
    minor segmentation/centerline errors at the takeoff. If two slabs overlap, the
    closer junction wins. Aortic voxels inherit the label of their nearest aortic
    centerline point.

    Returns:
      labels (uint8, same shape as full_aorta_mask): 0=bg, 1=aorta, 2=54_terr, 3=56_terr, 4=58_terr
      cl_label (uint8 length n_cl): per centerline-point label
      meta: dict per branch label with diameter/slab info
    """
    label_map = {54: 2, 56: 3, 58: 4}
    n_cl = len(aorta_cl)

    diffs = np.diff(aorta_cl, axis=0)
    seg_lens = np.linalg.norm(diffs, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])

    cl_label = np.ones(n_cl, dtype=np.uint8)  # 1 = aorta

    slabs = []
    pad_used = {}
    for lbl, info in branches_out.items():
        j = info.get("junction_idx")
        d = info.get("proximal_diameter_mm")
        if j is None or d is None or d <= 0:
            continue
        pad = float(per_branch_pad.get(int(lbl), diameter_pad_mm)) if per_branch_pad else float(diameter_pad_mm)
        pad_used[int(lbl)] = pad
        eff_diam = float(d) + pad
        slabs.append((int(j), int(lbl), eff_diam / 2.0))

    for i in range(n_cl):
        best_lbl = None
        best_dist = float("inf")
        for j, lbl, half in slabs:
            arc = abs(cum[i] - cum[j])
            if arc <= half and arc < best_dist:
                best_dist = arc
                best_lbl = lbl
        if best_lbl is not None:
            cl_label[i] = label_map[best_lbl]

    aorta_idx = np.argwhere(full_aorta_mask > 0)
    if len(aorta_idx) == 0:
        return np.zeros(full_aorta_mask.shape, dtype=np.uint8), cl_label, {}

    aorta_world = nib.affines.apply_affine(affine, aorta_idx.astype(float))
    tree = cKDTree(np.asarray(aorta_cl, dtype=float))
    _, nearest = tree.query(aorta_world, k=1)
    voxel_labels = cl_label[nearest]

    labels = np.zeros(full_aorta_mask.shape, dtype=np.uint8)
    labels[aorta_idx[:, 0], aorta_idx[:, 1], aorta_idx[:, 2]] = voxel_labels

    meta = {}
    for j, lbl, half in slabs:
        slab_lo = float(cum[j] - half)
        slab_hi = float(cum[j] + half)
        in_slab = (cum >= slab_lo) & (cum <= slab_hi)
        if in_slab.any():
            idx_lo = int(np.argmax(in_slab))
            idx_hi = int(len(in_slab) - 1 - np.argmax(in_slab[::-1]))
        else:
            idx_lo = idx_hi = j
        n_vox = int((labels == label_map[lbl]).sum())
        meta[lbl] = {
            "junction_arc_mm": round(float(cum[j]), 2),
            "effective_slab_width_mm": round(float(2 * half), 2),
            "diameter_pad_mm": round(float(pad_used.get(lbl, diameter_pad_mm)), 2),
            "slab_arc_range_mm": [round(slab_lo, 2), round(slab_hi, 2)],
            "slab_cl_idx_range": [idx_lo, idx_hi],
            "n_aorta_voxels_in_terr": n_vox,
        }
    return labels, cl_label, meta


def _tangents_finite_diff(cl):
    diffs = np.gradient(cl, axis=0)
    norms = np.linalg.norm(diffs, axis=1, keepdims=True)
    norms[norms < 1e-10] = 1e-10
    return diffs / norms


def measure_clean_aorta_diameter(full_aorta_mask, pieces, aorta_cl, affine, output_path_png=None,
                                 acc_tag=""):
    """
    Run perp-slice measurement on (aorta - branch_territories), with v5 ascending/arch/descending
    regions. Returns (per-cl arrays, region_stats dict).
    """
    aorta_clean = (full_aorta_mask > 0) & ~((pieces == 2) | (pieces == 3) | (pieces == 4))
    aorta_clean = aorta_clean.astype(np.uint8)

    inv_aff = np.linalg.inv(affine)
    cl = np.asarray(aorta_cl, dtype=float)
    tan = _tangents_finite_diff(cl)
    seg_lens = np.linalg.norm(np.diff(cl, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])

    long_full, short_full, area_full = measure_all_perpendicular(
        full_aorta_mask.astype(np.uint8), cl, tan, inv_aff, radius_mm=30, pixel_mm=0.6,
    )
    long_clean, short_clean, area_clean = measure_all_perpendicular(
        aorta_clean, cl, tan, inv_aff, radius_mm=30, pixel_mm=0.6,
    )

    region_ids = segment_regions_v4(cl, affine)
    REGION_NAMES = {0: "ascending", 1: "arch", 2: "descending"}

    def _stats(mask, long_d, short_d, area):
        if not mask.any():
            return None
        return {
            "n_points": int(mask.sum()),
            "max_long_mm": round(float(long_d[mask].max()), 2),
            "max_short_mm": round(float(short_d[mask].max()), 2),
            "min_short_mm": round(float(short_d[mask].min()), 2),
            "mean_long_mm": round(float(long_d[mask].mean()), 2),
            "mean_short_mm": round(float(short_d[mask].mean()), 2),
            "max_area_mm2": round(float(area[mask].max()), 1),
        }

    full_stats, clean_stats = {}, {}
    for rid, rname in REGION_NAMES.items():
        m = region_ids == rid
        full_stats[rname] = _stats(m, long_full, short_full, area_full)
        # for clean, exclude points where clean profile is 0 (slab covered the whole slice)
        m_clean = m & (short_clean > 0.1)
        clean_stats[rname] = _stats(m_clean, long_clean, short_clean, area_clean)
    full_stats["all"] = _stats(np.ones(len(cl), dtype=bool), long_full, short_full, area_full)
    m_all_clean = short_clean > 0.1
    clean_stats["all"] = _stats(m_all_clean, long_clean, short_clean, area_clean)

    if output_path_png is not None:
        fig, ax = plt.subplots(figsize=(12, 5), facecolor="white")
        # color by region
        rcolors = {0: "#FF6B6B", 1: "#FFD93D", 2: "#6BCB77"}
        for rid, rname in REGION_NAMES.items():
            m = region_ids == rid
            if not m.any():
                continue
            ax.plot(cum[m], long_full[m], color=rcolors[rid], linestyle=":", linewidth=1.0, alpha=0.6,
                    label=f"long full {rname}")
            ax.plot(cum[m], short_full[m], color=rcolors[rid], linestyle=":", linewidth=1.0, alpha=0.6)
            ax.plot(cum[m], long_clean[m], color=rcolors[rid], linewidth=1.6,
                    label=f"long clean {rname}")
            ax.plot(cum[m], short_clean[m], color=rcolors[rid], linewidth=1.0,
                    label=f"short clean {rname}")
        ax.set_xlabel("Arc length along aortic centerline (mm)")
        ax.set_ylabel("Diameter (mm)")
        ax.set_title(f"{acc_tag} clean-aorta diameter (slabs subtracted)")
        ax.grid(alpha=0.3)
        ax.legend(loc="best", fontsize=7, ncol=2)
        plt.tight_layout()
        plt.savefig(output_path_png, dpi=110, bbox_inches="tight")
        plt.close(fig)

    profile = {
        "arc_mm": cum,
        "long_full_mm": long_full,
        "long_clean_mm": long_clean,
        "short_full_mm": short_full,
        "short_clean_mm": short_clean,
        "area_full_mm2": area_full,
        "area_clean_mm2": area_clean,
        "region_id": region_ids,
    }
    return profile, full_stats, clean_stats


ARCH_WINDOW_MM = 2.0


ARCH_MIN_DIAM_MM = 5.0


def _eqarea_diam(area_mm2):
    return 2.0 * np.sqrt(np.asarray(area_mm2, float) / np.pi)


def arch_midpoint_measurement(junctions, arc_mm, short_full, long_full, area_full,
                              region_arch_stat,
                              window_mm=ARCH_WINDOW_MM, min_diam_mm=ARCH_MIN_DIAM_MM):
    """Arch diameter at the midpoint BETWEEN two supra-aortic takeoffs, on the FULL aorta.

    The slab removal subtracts each branch territory (54/56/58) padded by (diam+pad)/2;
    in the arch those padded slabs overlap and blanket the inter-branch lumen, so the
    CLEAN profile is ~0 there. The arch is therefore read on the FULL aorta at the
    midpoint between two takeoffs, where the lumen is genuine aorta with the branches
    sitting on either side.

    Pair cascade:
      1. LSA(56) & LCC(58)  -> midpoint(56,58)        method = LSA-LCC
      2. else BCT(54) & LCC(58) -> midpoint(54,58)    method = BCT-LCC
      3. else / degenerate  -> full region-arch stat   method = region_fallback / none

    junctions: {54: arc|None, 56: arc|None, 58: arc|None} junction arc-lengths (mm).
    arc/short/long/area: the FULL-aorta perp-slice profile along the centerline.
    region_arch_stat: regions_full['arch'] dict (or None) for the last-resort fallback.
    Returns a dict; a window short-axis <= min_diam_mm is treated as a hole and drops
    to the region fallback, which is itself rejected (method='none') if also degenerate.
    """
    arc = np.asarray(arc_mm, float)
    short = np.asarray(short_full, float)
    long_ = np.asarray(long_full, float)
    eqa = _eqarea_diam(area_full)

    def ok(j):
        return j is not None and np.isfinite(j)

    j54, j56, j58 = junctions.get(54), junctions.get(56), junctions.get(58)
    pair = method = None
    if ok(j56) and ok(j58):
        pair, method = (j56, j58), "LSA-LCC"
    elif ok(j54) and ok(j58):
        pair, method = (j54, j58), "BCT-LCC"

    out = {"method": None, "midpoint_arc_mm": None, "n_window_pts": 0,
           "short_mm": None, "long_mm": None, "eqarea_mm": None, "flag": None}

    if pair is not None:
        mid = 0.5 * (pair[0] + pair[1])
        sel = np.abs(arc - mid) <= window_mm
        if not sel.any():
            sel = np.zeros(len(arc), bool)
            sel[int(np.argmin(np.abs(arc - mid)))] = True
        s = float(np.median(short[sel]))
        if s > min_diam_mm:
            out.update(method=method, midpoint_arc_mm=round(float(mid), 2),
                       n_window_pts=int(sel.sum()), short_mm=round(s, 2),
                       long_mm=round(float(np.median(long_[sel])), 2),
                       eqarea_mm=round(float(np.median(eqa[sel])), 2))
            return out

    a = region_arch_stat
    fs = a.get("max_short_mm") if a else None
    if fs is not None and fs > min_diam_mm:
        out.update(method="region_fallback",
                   flag=("degenerate_midpoint" if pair is not None else "missing_branch"),
                   short_mm=fs, long_mm=a.get("max_long_mm"),
                   eqarea_mm=round(float(_eqarea_diam(a["max_area_mm2"])), 2) if a.get("max_area_mm2") else None)
    else:
        out.update(method="none",
                   flag=("degenerate_no_region" if pair is not None else "missing_branch_no_region"))
    return out
