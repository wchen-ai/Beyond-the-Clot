"""Four aortic regions along the centerline, their diameters and classes.

Distances d are mm along the centerline from the root (valve) end.

  1 root (sinuses of Valsalva)  d <= end of the 20 mm sinus window (the short stub below the window
                                start, at the valve end of the mask, is also root)
  3 arch                        proximal cutoff of the first supra-aortic branch origin (brachiocephalic)
                                to the distal cutoff of the last (left subclavian), from the branch slabs
                                of the centerline step (partition.branches[*].slab_arc_range_mm)
  2 ascending                   between root and arch
  4 descending                  after the arch to the distal end

Diameters on the clean cross-section profile (perpendicular cuts that do not pass through a branch
ostium):
  root        median long-axis diameter over the sinus window (sinus.py)
  ascending   max short-axis diameter over the ascending region
  arch        max long-axis diameter over the arch region, including the cut midway between the left
              common carotid and left subclavian origins
  descending  max short-axis diameter over the descending region

Thresholds (dilation / aneurysm, mm): root 40/45, ascending 40/45, arch 35/40, descending 35/40.
The study class is the most severe region class, assigned only when all four regions are measured.
"""
import numpy as np
from scipy.spatial import cKDTree

REGIONS = ("sinus", "ascending", "arch", "descending")
REGION_LABEL = {"sinus": 1, "ascending": 2, "arch": 3, "descending": 4}
REGION_NAME = {"sinus": "Sinuses of Valsalva", "ascending": "Ascending aorta", "arch": "Aortic arch",
               "descending": "Descending thoracic aorta"}
AXIS = {"sinus": "long", "ascending": "short", "arch": "long", "descending": "short"}
THRESHOLDS_MM = {"sinus": (40, 45), "ascending": (40, 45), "arch": (35, 40), "descending": (35, 40)}
SINUS_WINDOW_MM = 20.0
RANK = {"normal": 0, "dilation": 1, "aneurysm": 2}


def _f(x):
    return np.asarray([np.nan if v is None else v for v in x], float)


def partition(v6, clean, sinus_start_mm):
    """Centerline, distance from the root end and region boundaries for one study.

    v6, clean: the two dicts of centerline.run_geometry; sinus_start_mm: start of the sinus window
    (mm from the root end, sinus.measure_sinus). Raises ValueError when the boundaries are out of order.
    """
    cl = np.asarray(v6["aorta"]["centerline"], float)
    prof = clean["profile"]
    arc, rid = _f(prof["arc_mm"]), _f(prof["region_id"])
    n = min(len(cl), len(arc), len(rid))
    cl, arc, rid = cl[:n], arc[:n], rid[:n]
    asc_i, arch_i = np.where(rid == 0)[0], np.where(rid == 1)[0]
    hi = arc[asc_i].mean() > (arc[arch_i].mean() if len(arch_i) else arc.mean())
    tip = arc[asc_i].max() if hi else arc[asc_i].min()        # root (valve) end
    d = np.abs(arc - tip)
    root_end = sinus_start_mm + SINUS_WINDOW_MM
    slabs = (v6.get("partition") or {}).get("branches") or {}
    branches = v6.get("branches") or {}
    names = {k: branches.get(k, {}).get("name", str(k)) for k in slabs}
    if slabs:
        ends = [sorted(np.abs(np.asarray(b["slab_arc_range_mm"], float) - tip)) for b in slabs.values()]
        a0, a1, source = min(e[0] for e in ends), max(e[1] for e in ends), "branches"
    else:
        a0, a1, source = float(d[arch_i].min()), float(d[arch_i].max()), "centerline_region_fallback"
    if not root_end < a0 < a1:
        raise ValueError(f"root end {root_end:.1f} mm / arch {a0:.1f}-{a1:.1f} mm out of order")
    junction = {names[k]: round(abs(float(b["junction_arc_mm"]) - tip), 1) for k, b in slabs.items()}
    info = {"n_branches": len(slabs),
            "branch_status_ok": int(all(branches.get(k, {}).get("status") == "ok" for k in slabs)) if slabs else 0,
            "arch_source": source, "sinus_window_start_mm": round(float(sinus_start_mm), 1),
            "root_end_mm": round(float(root_end), 1), "arch_start_mm": round(float(a0), 1),
            "arch_end_mm": round(float(a1), 1), "centerline_length_mm": round(float(d.max()), 1),
            "junction_brachiocephalic_mm": junction.get("brachiocephalic"),
            "junction_left_common_carotid_mm": junction.get("left_common_carotid"),
            "junction_left_subclavian_mm": junction.get("left_subclavian")}
    region_of_point = np.where(d <= root_end, 1, np.where(d < a0, 2, np.where(d <= a1, 3, 4))).astype(np.uint8)
    return {"centerline": cl, "d": d, "info": info, "region_of_point": region_of_point}


def classify(value_mm, region):
    if value_mm is None or not np.isfinite(value_mm):
        return None
    dilation, aneurysm = THRESHOLDS_MM[region]
    return "aneurysm" if value_mm >= aneurysm else "dilation" if value_mm >= dilation else "normal"


def measure(part, clean, sinus_mm):
    """Diameter (mm) and class per region, and the study class."""
    d, i = part["d"], part["info"]
    prof = clean["profile"]
    n = len(d)
    short, long_ = _f(prof["short_clean_mm"])[:n], _f(prof["long_clean_mm"])[:n]

    def peak(v, m):
        w = v[m]
        w = w[np.isfinite(w) & (w > 0)]
        return float(w.max()) if len(w) else np.nan

    ascending = peak(short, (d > i["root_end_mm"]) & (d < i["arch_start_mm"]))
    arch = peak(long_, (d >= i["arch_start_mm"]) & (d <= i["arch_end_mm"]))
    mid = (clean.get("arch_midpoint") or {}).get("long_mm")
    if mid is not None:
        arch = np.nanmax([arch, float(mid)])
    descending = peak(short, d > i["arch_end_mm"])
    mm = {"sinus": sinus_mm, "ascending": ascending, "arch": arch, "descending": descending}
    mm = {k: (round(float(v), 2) if v is not None and np.isfinite(v) else None) for k, v in mm.items()}
    classes = {z: classify(mm[z], z) for z in REGIONS}
    done = [c for c in classes.values() if c]
    study = max(done, key=RANK.get) if len(done) == 4 else None
    return {"diameter_mm": mm, "class": classes, "study_class": study}


def label_volume(pieces, affine, part):
    """4-region label map on the segmentation grid: every aorta voxel (all centerline-step pieces, including
    the branch-origin wall) takes the region of its nearest centerline point. 0 = background."""
    out = np.zeros(pieces.shape, np.uint8)
    idx = np.argwhere(pieces > 0)
    world = (affine @ np.c_[idx, np.ones(len(idx))].T)[:3].T
    _, nearest = cKDTree(part["centerline"]).query(world, k=1)
    out[idx[:, 0], idx[:, 1], idx[:, 2]] = part["region_of_point"][nearest]
    return out
