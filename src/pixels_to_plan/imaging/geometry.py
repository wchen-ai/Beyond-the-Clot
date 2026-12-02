"""Aortic centerline and perpendicular cross-section geometry.

Functions in this module are copied verbatim from the study pipeline that produced the
published measurements; only the module layout changed. Nothing here reads the CT --
the measurement is computed from the TotalSegmentator mask alone.
"""
import time

import numpy as np
import nibabel as nib
from scipy import ndimage
from scipy.interpolate import splprep, splev
from scipy.spatial import cKDTree
from skimage.morphology import skeletonize
import networkx as nx


AORTA_LABEL = 52


VERT_L1 = 29


VERT_T1 = 41


def build_perp_basis(tangent):
    ref = np.array([1, 0, 0], dtype=float) if abs(tangent[0]) < 0.9 else np.array([0, 1, 0], dtype=float)
    v1 = np.cross(tangent, ref)
    v1 /= np.linalg.norm(v1)
    v2 = np.cross(tangent, v1)
    v2 /= np.linalg.norm(v2)
    return v1, v2


def _raycast_dist(mask, cr, cc, angle, pixel_size, n_pixels):
    dr, dc = np.cos(angle), np.sin(angle)
    end_pos = (cr, cc)
    for step in range(1, 300):
        r = int(round(cr + dr * step))
        c = int(round(cc + dc * step))
        if r < 0 or r >= n_pixels or c < 0 or c >= n_pixels or mask[r, c] == 0:
            break
        end_pos = (r, c)
    end_neg = (cr, cc)
    for step in range(1, 300):
        r = int(round(cr - dr * step))
        c = int(round(cc - dc * step))
        if r < 0 or r >= n_pixels or c < 0 or c >= n_pixels or mask[r, c] == 0:
            break
        end_neg = (r, c)
    return np.sqrt(
        ((end_pos[0] - end_neg[0]) * pixel_size) ** 2 +
        ((end_pos[1] - end_neg[1]) * pixel_size) ** 2
    )


def measure_perp_slice(aorta, center_world, tangent, inv_affine, radius_mm=30, pixel_mm=0.8):
    """
    Measure long/short diameter on perpendicular plane at center_world.
    All geometry is in world space; inv_affine converts world→voxel for sampling.
    """
    v1, v2 = build_perp_basis(tangent)
    n_pixels = int(2 * radius_mm / pixel_mm)
    grid_1d = np.linspace(-radius_mm, radius_mm, n_pixels)
    ii, jj = np.meshgrid(grid_1d, grid_1d, indexing='ij')

    # Build grid in world coordinates
    world_grid = (center_world[np.newaxis, np.newaxis, :] +
                  ii[:, :, np.newaxis] * v1[np.newaxis, np.newaxis, :] +
                  jj[:, :, np.newaxis] * v2[np.newaxis, np.newaxis, :])

    # Convert world → voxel using inverse affine
    flat = world_grid.reshape(-1, 3)
    vox_flat = nib.affines.apply_affine(inv_affine, flat)
    vox_int = np.round(vox_flat).astype(int).reshape(n_pixels, n_pixels, 3)

    shape = np.array(aorta.shape)
    valid = ((vox_int >= 0).all(axis=2) &
             (vox_int[:, :, 0] < shape[0]) &
             (vox_int[:, :, 1] < shape[1]) &
             (vox_int[:, :, 2] < shape[2]))

    aorta_2d = np.zeros((n_pixels, n_pixels), dtype=np.uint8)
    vi = vox_int[valid]
    aorta_2d[valid] = aorta[vi[:, 0], vi[:, 1], vi[:, 2]]

    if aorta_2d.sum() == 0:
        return 0.0, 0.0, 0.0

    area_mm2 = float(aorta_2d.sum()) * pixel_mm * pixel_mm

    dt_2d = ndimage.distance_transform_edt(aorta_2d, sampling=[pixel_mm, pixel_mm])
    cr, cc = np.unravel_index(dt_2d.argmax(), dt_2d.shape)

    best_dist = 0
    best_angle = 0
    for ai in range(36):
        angle = np.pi * ai / 36
        dist = _raycast_dist(aorta_2d, cr, cc, angle, pixel_mm, n_pixels)
        if dist > best_dist:
            best_dist = dist
            best_angle = angle

    long_diam = best_dist
    short_diam = _raycast_dist(aorta_2d, cr, cc, best_angle + np.pi / 2, pixel_mm, n_pixels)

    return long_diam, short_diam, area_mm2


def measure_all_perpendicular(aorta, cl_world, tangents, inv_affine, radius_mm=30, pixel_mm=0.8):
    n = len(cl_world)
    long_diams = np.zeros(n)
    short_diams = np.zeros(n)
    areas = np.zeros(n)

    t0 = time.time()
    for i in range(n):
        ld, sd, area = measure_perp_slice(aorta, cl_world[i], tangents[i], inv_affine,
                                           radius_mm=radius_mm, pixel_mm=pixel_mm)
        long_diams[i] = ld
        short_diams[i] = sd
        areas[i] = area
        if (i + 1) % 100 == 0:
            print(f"      {i+1}/{n} ({time.time()-t0:.1f}s)", flush=True)

    print(f"      {n}/{n} done ({time.time()-t0:.1f}s)", flush=True)
    return long_diams, short_diams, areas


def extract_full_perp_slice(ct_data, aorta, center_world, tangent, inv_affine,
                             radius_mm=35, pixel_mm=0.5):
    v1, v2 = build_perp_basis(tangent)
    n_pixels = int(2 * radius_mm / pixel_mm)
    grid_1d = np.linspace(-radius_mm, radius_mm, n_pixels)
    ii, jj = np.meshgrid(grid_1d, grid_1d, indexing='ij')

    world_grid = (center_world[np.newaxis, np.newaxis, :] +
                  ii[:, :, np.newaxis] * v1[np.newaxis, np.newaxis, :] +
                  jj[:, :, np.newaxis] * v2[np.newaxis, np.newaxis, :])

    flat = world_grid.reshape(-1, 3)
    vox_flat = nib.affines.apply_affine(inv_affine, flat)
    vox_int = np.round(vox_flat).astype(int).reshape(n_pixels, n_pixels, 3)

    shape = np.array(ct_data.shape[:3])
    valid = ((vox_int >= 0).all(axis=2) &
             (vox_int[:, :, 0] < shape[0]) &
             (vox_int[:, :, 1] < shape[1]) &
             (vox_int[:, :, 2] < shape[2]))

    ct_2d = np.zeros((n_pixels, n_pixels), dtype=float)
    aorta_2d = np.zeros((n_pixels, n_pixels), dtype=np.uint8)
    vi = vox_int[valid]
    ct_2d[valid] = ct_data[vi[:, 0], vi[:, 1], vi[:, 2]]
    aorta_2d[valid] = aorta[vi[:, 0], vi[:, 1], vi[:, 2]]

    return ct_2d, aorta_2d, pixel_mm


def _json_safe(obj):
    """Recursively convert numpy types to native Python for JSON serialization."""
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def get_anatomical_axes(affine):
    """
    Return indices into world coordinates for S-I, A-P, L-R axes.
    Uses nib.aff2axcodes to determine which world axis is which.
    Returns: dict with keys 'SI', 'AP', 'LR', values are world-coord axis indices (0,1,2)
             and 'SI_sign', 'AP_sign' (+1 if axis increases toward S/A, -1 if toward I/P)
    """
    codes = nib.aff2axcodes(affine)  # e.g. ('R', 'A', 'S') or ('L', 'P', 'S')
    axes = {}
    for i, code in enumerate(codes):
        if code in ('R', 'L'):
            axes['LR'] = i
            axes['LR_sign'] = 1 if code == 'R' else -1
        elif code in ('A', 'P'):
            axes['AP'] = i
            axes['AP_sign'] = 1 if code == 'A' else -1
        elif code in ('S', 'I'):
            axes['SI'] = i
            axes['SI_sign'] = 1 if code == 'S' else -1
    return axes


def segment_regions_v4(cl_phys, affine):
    """
    Orientation-aware region assignment.
    - Uses S-I axis (from affine) to find arch peak
    - Uses A-P axis to distinguish ascending (anterior) from descending (posterior)
    """
    axes = get_anatomical_axes(affine)
    si_idx = axes['SI']
    si_sign = axes['SI_sign']
    ap_idx = axes['AP']
    ap_sign = axes['AP_sign']

    # S-I values: multiply by sign so higher = more superior
    si_vals = cl_phys[:, si_idx] * si_sign
    n = len(si_vals)

    # Arch = most superior point
    arch_idx = np.argmax(si_vals)

    arch_half = max(int(n * 0.05), 3)
    arch_start = max(0, arch_idx - arch_half)
    arch_end = min(n, arch_idx + arch_half)

    regions = np.full(n, -1, dtype=int)
    regions[arch_start:arch_end] = 1  # arch

    # Use A-P at the endpoints to determine ascending vs descending
    # Ascending aorta is more anterior than descending
    # Compare mean A-P of the two segments
    seg_before = cl_phys[:arch_start]
    seg_after = cl_phys[arch_end:]

    if len(seg_before) > 0 and len(seg_after) > 0:
        ap_before = np.mean(seg_before[:, ap_idx]) * ap_sign  # higher = more anterior
        ap_after = np.mean(seg_after[:, ap_idx]) * ap_sign

        if ap_before >= ap_after:
            # before arch is more anterior → ascending
            regions[:arch_start] = 0   # ascending
            regions[arch_end:] = 2     # descending
        else:
            # after arch is more anterior → ascending
            regions[:arch_start] = 2   # descending
            regions[arch_end:] = 0     # ascending
    elif len(seg_before) > 0:
        regions[:arch_start] = 0
    elif len(seg_after) > 0:
        regions[arch_end:] = 2

    return regions


def remove_centerline_twists(cl_world, affine):
    """
    Remove sharp reversals in the centerline, especially at the aortic bulb.

    Strategy:
    1. Find the arch (most superior point along S-I)
    2. For ascending segment: enforce monotonically increasing S-I toward arch
    3. For descending segment: enforce monotonically decreasing S-I from arch
    Points that violate monotonicity are removed, then the centerline is re-interpolated.
    """
    axes = get_anatomical_axes(affine)
    si_idx = axes['SI']
    si_sign = axes['SI_sign']
    ap_idx = axes['AP']
    ap_sign = axes['AP_sign']

    si_vals = cl_world[:, si_idx] * si_sign
    n = len(si_vals)
    arch_idx = np.argmax(si_vals)

    # Determine which side of arch is ascending (more anterior)
    seg_before = cl_world[:arch_idx]
    seg_after = cl_world[arch_idx + 1:]

    if len(seg_before) > 0 and len(seg_after) > 0:
        ap_before = np.mean(seg_before[:, ap_idx]) * ap_sign
        ap_after = np.mean(seg_after[:, ap_idx]) * ap_sign
        ascending_is_before = ap_before >= ap_after
    else:
        ascending_is_before = True

    keep = np.ones(n, dtype=bool)

    if ascending_is_before:
        asc_indices = list(range(0, arch_idx))
        desc_indices = list(range(arch_idx + 1, n))
    else:
        desc_indices = list(range(0, arch_idx))
        asc_indices = list(range(arch_idx + 1, n))

    # Ascending: should monotonically increase in SI toward arch
    # Walk backward from arch
    if len(asc_indices) > 0:
        if ascending_is_before:
            # indices go 0..arch_idx-1, SI should increase toward arch
            best_si = si_vals[arch_idx]
            for i in reversed(asc_indices):
                if si_vals[i] > best_si:
                    keep[i] = False  # reversal — this point goes higher than what comes after
                else:
                    best_si = si_vals[i]
        else:
            # indices go arch_idx+1..n-1, SI should decrease from arch
            best_si = si_vals[arch_idx]
            for i in asc_indices:
                if si_vals[i] > best_si:
                    keep[i] = False
                else:
                    best_si = si_vals[i]

    # Descending: should monotonically decrease in SI from arch
    if len(desc_indices) > 0:
        if not ascending_is_before:
            # desc is before arch, indices 0..arch_idx-1, SI should increase toward arch
            best_si = si_vals[arch_idx]
            for i in reversed(desc_indices):
                if si_vals[i] > best_si:
                    keep[i] = False
                else:
                    best_si = si_vals[i]
        else:
            # desc is after arch, indices arch_idx+1..n-1, SI should decrease
            best_si = si_vals[arch_idx]
            for i in desc_indices:
                if si_vals[i] > best_si:
                    keep[i] = False
                else:
                    best_si = si_vals[i]

    n_removed = n - keep.sum()
    cl_clean = cl_world[keep]

    return cl_clean, n_removed


def extract_centerline_v4(aorta, spacing, affine):
    """
    Skeletonize → graph → longest path → twist removal → spline smooth.
    """
    skel = skeletonize(aorta.astype(np.uint8)).astype(np.uint8)
    skel_pts = np.argwhere(skel > 0)

    if len(skel_pts) < 10:
        raise ValueError(f"Too few skeleton points ({len(skel_pts)})")

    G = nx.Graph()
    pt_set = set(map(tuple, skel_pts))
    for pt in skel_pts:
        G.add_node(tuple(pt))

    offsets = [(di, dj, dk)
               for di in [-1, 0, 1] for dj in [-1, 0, 1] for dk in [-1, 0, 1]
               if not (di == 0 and dj == 0 and dk == 0)]

    for pt in skel_pts:
        i, j, k = pt
        for di, dj, dk in offsets:
            nb = (i + di, j + dj, k + dk)
            if nb in pt_set:
                dist = np.sqrt((di * spacing[0])**2 + (dj * spacing[1])**2 + (dk * spacing[2])**2)
                G.add_edge(tuple(pt), nb, weight=dist)

    largest_cc = max(nx.connected_components(G), key=len)
    G_main = G.subgraph(largest_cc).copy()

    start = next(iter(G_main.nodes()))
    lengths = nx.single_source_dijkstra_path_length(G_main, start)
    far1 = max(lengths, key=lengths.get)
    lengths2 = nx.single_source_dijkstra_path_length(G_main, far1)
    far2 = max(lengths2, key=lengths2.get)
    path_nodes = nx.dijkstra_path(G_main, far1, far2)

    cl_voxel = np.array(path_nodes, dtype=float)
    cl_world = nib.affines.apply_affine(affine, cl_voxel)

    # Fix 2: Remove twists
    cl_clean, n_removed = remove_centerline_twists(cl_world, affine)

    if len(cl_clean) < 10:
        # Fallback: use original if too many points removed
        cl_clean = cl_world
        n_removed = 0

    # Spline smooth
    n_pts = len(cl_clean)
    n_out = max(n_pts, 300)
    tck, u = splprep(
        [cl_clean[:, 0], cl_clean[:, 1], cl_clean[:, 2]],
        s=n_pts * 8.0, k=3,
    )
    u_fine = np.linspace(0, 1, n_out)
    cl_smooth = np.array(splev(u_fine, tck)).T

    return cl_smooth, tck, u_fine, cl_voxel, n_removed
