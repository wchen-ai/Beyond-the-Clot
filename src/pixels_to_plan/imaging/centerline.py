"""Centerline step (v6): aortic geometry from a TotalSegmentator mask.

centerline (aorta, label 52) -> supra-aortic branch centerlines (54 / 56 / 58) stitched to
the aorta -> pipe-projection partition that removes the branch territories -> perpendicular
long/short-axis profile on the full and on the "clean" aorta -> arch reading at the midpoint
between two branch take-offs.

This is the study's per-case geometry step with logging, the preview NIfTI and the PNG
renders removed. The numbers it produces are unchanged.
"""
import numpy as np

from .geometry import AORTA_LABEL, extract_centerline_v4, _json_safe
from .branches import (BRANCH_LABELS, extract_branch_centerline, _polyline_length_mm,
                       stitch_branch_to_aorta, estimate_branch_proximal_diameter,
                       divide_aorta_pipe_projection, measure_clean_aorta_diameter,
                       arch_midpoint_measurement)

DIAMETER_PAD_MM = 2.0      # branch territory = junction +/- (proximal diameter + pad) / 2
MIN_AORTA_VOXELS = 1000
MIN_BRANCH_VOXELS = 30


def run_geometry(seg, affine, spacing, case_id="case"):
    """Geometry for one case.

    seg: integer label volume (TotalSegmentator `total`, multilabel), affine: its 4x4 affine,
    spacing: voxel size (mm). Returns (v6, clean, pieces):
      v6     - centerline, branch and partition metadata (JSON-safe dict)
      clean  - per-centerline-point diameter profile + region stats + arch midpoint (JSON-safe)
      pieces - uint8 volume, 1 = aorta, 2/3/4 = brachiocephalic / L subclavian / L carotid territory
    """
    labels_present = sorted(int(x) for x in np.unique(seg) if x != 0)
    aorta = (seg == AORTA_LABEL).astype(np.uint8)
    if aorta.sum() < MIN_AORTA_VOXELS:
        raise RuntimeError(f"Aorta too small: {int(aorta.sum())} voxels")
    aorta_cl, _, _, _, n_twist_removed = extract_centerline_v4(aorta, spacing, affine)
    aorta_len_mm = _polyline_length_mm(aorta_cl)

    branches_out = {}
    for lbl, (name, _color) in BRANCH_LABELS.items():
        mask = (seg == lbl)
        n_vox = int(mask.sum())
        if n_vox < MIN_BRANCH_VOXELS:
            branches_out[lbl] = {
                "name": name, "n_voxels": n_vox, "status": "absent",
                "stitched_cl": None, "raw_cl": None,
                "junction_idx": None, "junction_point": None,
                "length_mm": 0.0,
            }
            continue
        cl, _n_vox_after = extract_branch_centerline(mask, spacing, affine)
        if cl is None or len(cl) < 4:
            branches_out[lbl] = {
                "name": name, "n_voxels": n_vox, "status": "skeleton_too_small",
                "stitched_cl": None, "raw_cl": None,
                "junction_idx": None, "junction_point": None,
                "length_mm": 0.0,
            }
            continue
        stitched = stitch_branch_to_aorta(cl, aorta_cl)
        diam_mm, diam_method, diam_debug = estimate_branch_proximal_diameter(
            mask, cl, stitched["was_reversed"], affine, spacing,
        )
        branches_out[lbl] = {
            "name": name,
            "n_voxels": n_vox,
            "status": "ok",
            "stitched_cl": stitched["stitched_cl"],
            "raw_cl": cl,
            "junction_idx": stitched["junction_idx"],
            "junction_point": stitched["junction_point"],
            "proximal_min_dist_mm": stitched["proximal_min_dist_mm"],
            "was_reversed": stitched["was_reversed"],
            "length_mm": round(_polyline_length_mm(stitched["stitched_cl"]), 1),
            "proximal_diameter_mm": round(float(diam_mm), 2),
            "proximal_diameter_method": diam_method,
            "proximal_diameter_debug": diam_debug,
        }

    full_aorta = (seg == AORTA_LABEL).astype(np.uint8)
    pieces, _cl_pieces_label, partition_meta = divide_aorta_pipe_projection(
        full_aorta, aorta_cl, branches_out, affine,
        diameter_pad_mm=DIAMETER_PAD_MM, per_branch_pad=None,
    )

    profile, full_region_stats, clean_region_stats = measure_clean_aorta_diameter(
        full_aorta, pieces, aorta_cl, affine, output_path_png=None, acc_tag=case_id,
    )
    arch_junctions = {lbl: partition_meta.get(lbl, {}).get("junction_arc_mm")
                      for lbl in (54, 56, 58)}
    arch_mid = arch_midpoint_measurement(
        arch_junctions, profile["arc_mm"], profile["short_full_mm"],
        profile["long_full_mm"], profile["area_full_mm2"],
        (full_region_stats or {}).get("arch"),
    )

    clean = _json_safe({
        "case_id": case_id,
        "diameter_pad_mm": DIAMETER_PAD_MM,
        "per_branch_pad": None,
        "regions_full": full_region_stats,
        "regions_clean": clean_region_stats,
        "arch_midpoint": arch_mid,
        "profile": profile,
    })
    v6 = _json_safe({
        "case_id": case_id,
        "spacing": np.asarray(spacing, float).tolist(),
        "labels_present": labels_present,
        "aorta": {
            "label": AORTA_LABEL,
            "centerline": aorta_cl,
            "length_mm": round(aorta_len_mm, 1),
            "n_twist_removed": int(n_twist_removed),
        },
        "branches": {str(k): v for k, v in branches_out.items()},
        "partition": {
            "label_map": {"aorta": 1, "54": 2, "56": 3, "58": 4},
            "branches": {str(k): v for k, v in partition_meta.items()},
        },
    })
    return v6, clean, pieces
