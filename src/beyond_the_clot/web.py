"""Write the live demo's data (docs/data/) from the tree and the demo cases.

  data/tree.js            the tree file, as window.P2P_TREE
  data/cases.js           per case: patient label, study, measurements, EHR rows, CT sheet layout   (window.P2P_CASES)
  data/llm_sim.js         saved examples (output/llm_plan.json of each case), for "Simulate API output"
  data/<case>/ct.jpg      36 axial CT slices in one 6 x 6 sheet (needs <case>/ct.nii.gz, which is not in the repo)
  data/<case>/ovl.png     the four-region segmentation on the same sheet, transparent elsewhere
  data/<case>/mesh.js     3D model of the aorta: region surfaces, centerline and one ring per measurement site

The pages load these with <script> tags, so the site also works when opened from disk.
"""
import base64
import json
import logging
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi
from scipy import sparse
from skimage.measure import marching_cubes

from . import ehr, tree as T
from .imaging import regions as R
from .case import read_measurements

log = logging.getLogger(__name__)

# code in the combined label map: key, name, measurement region, colour, surface opacity
PARTS = {1: ("root", "Aortic root", "sinus", "#805AD5", 0.55), 2: ("ascending", "Ascending aorta", "ascending", "#DD6B20", 0.55),
         3: ("arch", "Aortic arch", "arch", "#3182CE", 0.55), 4: ("descending", "Descending aorta", "descending", "#48BB78", 0.55),
         5: ("bct", "Brachiocephalic trunk", None, "#D69E2E", 0.85), 6: ("lcc", "Left common carotid artery", None, "#C53030", 0.85),
         7: ("lsa", "Left subclavian artery", None, "#D53F8C", 0.85)}
TS_BRANCH = {54: 5, 58: 6, 56: 7}                      # TotalSegmentator label -> combined code
RAS_TO_MODEL = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], float)   # (x, y, z) RAS -> (left, superior, anterior)
N_SLICES, GRID, TILE = 36, 6, 384                      # CT sheet: 36 slices, 6 x 6 tiles of 384 px
WINDOW = (120, 700)                                    # CT display window: level, width (HU)
MESH_MM, SIGMA_MM = 1.4, 1.1                           # surface grid and mask smoothing


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ----------------------------------------------------------------------------- CT sheet

def _display(a):
    """RAS-oriented axial slice a[i, j] -> image rows top = anterior, columns left = patient right."""
    return a[::-1, ::-1].T


def ct_sheet(case_dir, out_dir):
    """Write ct.jpg and ovl.png; return the sheet layout for cases.js (None if the CT is not there)."""
    from PIL import Image
    ct_path = case_dir / "ct.nii.gz"
    if not ct_path.exists():
        return None
    ct_img = nib.as_closest_canonical(nib.load(str(ct_path)))
    reg_img = nib.as_closest_canonical(nib.load(str(case_dir / "output" / "aorta_4regions_seg.nii.gz")))
    ct, reg = np.asanyarray(ct_img.dataobj), np.asanyarray(reg_img.dataobj).astype(np.uint8)
    dz = float(ct_img.header.get_zooms()[2])
    nz = ct.shape[2]

    z_any = np.where(reg.any(axis=(0, 1)))[0]
    z_low = np.where(np.isin(reg, (1, 2)).any(axis=(0, 1)))[0]          # root and ascending
    lo, hi = max(int(z_low.min() - 15 / dz), 0), min(int(z_any.max() + 8 / dz), nz - 1)
    ks = np.unique(np.round(np.linspace(hi, lo, N_SLICES)).astype(int))[::-1]     # superior -> inferior

    body = ndi.binary_opening(ct[:, :, (lo + hi) // 2] > -400, iterations=3)
    ii, jj = np.where(body)
    side = int(min(max(np.ptp(ii), np.ptp(jj)) * 1.04, min(ct.shape[:2])))
    i0 = int(np.clip((ii.min() + ii.max()) // 2 - side // 2, 0, ct.shape[0] - side))
    j0 = int(np.clip((jj.min() + jj.max()) // 2 - side // 2, 0, ct.shape[1] - side))

    level, width = WINDOW
    pal = np.zeros((5, 4), np.uint8)
    for code in (1, 2, 3, 4):
        pal[code] = list((hex_rgb(PARTS[code][3]) * 255).astype(np.uint8)) + [255]
    sheet = Image.new("L", (GRID * TILE, GRID * TILE))
    over = Image.new("RGBA", (GRID * TILE, GRID * TILE))
    best = {}
    for n, k in enumerate(ks):
        a = _display(ct[i0:i0 + side, j0:j0 + side, k].astype(np.float32))
        g = np.clip((a - (level - width / 2)) / width, 0, 1) * 255
        m = _display(reg[i0:i0 + side, j0:j0 + side, k])
        box = ((n % GRID) * TILE, (n // GRID) * TILE)
        sheet.paste(Image.fromarray(g.astype(np.uint8)).resize((TILE, TILE), Image.LANCZOS), box)
        over.paste(Image.fromarray(pal[m], "RGBA").resize((TILE, TILE), Image.NEAREST), box)
        for code in (1, 2, 3, 4):
            area = int((m == code).sum())
            if area > best.get(code, (0,))[0]:
                rr, cc = np.where(m == code)
                best[code] = (area, n, float(cc.mean() / side), float(rr.mean() / side), float(np.sqrt(area / np.pi) / side))
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet.save(out_dir / "ct.jpg", quality=84, optimize=True)
    over.save(out_dir / "ovl.png", optimize=True)
    key = {PARTS[c][2]: {"slice": b[1], "x": round(b[2], 4), "y": round(b[3], 4), "r": round(b[4], 4)}
           for c, b in best.items()}
    return {"n": len(ks), "grid": GRID, "tile": TILE, "image": [int(nz - k) for k in ks], "key": key,
            "ct": f"data/{case_dir.name}/ct.jpg", "ovl": f"data/{case_dir.name}/ovl.png"}


# ----------------------------------------------------------------------------- 3D model

def _taubin(v, faces, n_iter=10, lam=0.5, mu=-0.53):
    n = len(v)
    i = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
    j = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
    W = sparse.coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr()
    W.data[:] = 1.0
    deg = np.maximum(np.asarray(W.sum(1)).ravel(), 1)[:, None]
    for _ in range(n_iter):
        for f in (lam, mu):
            v = v + f * (W @ v / deg - v)
    return v


def _normals(v, faces):
    fn = np.cross(v[faces[:, 1]] - v[faces[:, 0]], v[faces[:, 2]] - v[faces[:, 0]])
    vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, faces[:, k], fn)
    return vn / np.linalg.norm(vn, axis=1, keepdims=True).clip(1e-12)


def _surface(case_dir):
    """Region and branch surfaces: vertices (RAS mm), faces, label of each face."""
    seg_img = nib.load(str(case_dir / "segmentation.nii.gz"))
    reg_img = nib.load(str(case_dir / "output" / "aorta_4regions_seg.nii.gz"))
    seg = np.asanyarray(seg_img.dataobj)
    lab = np.asanyarray(reg_img.dataobj).astype(np.uint8)
    for ts, code in TS_BRANCH.items():
        lab[(seg == ts) & (lab == 0)] = code
    spacing = np.array(reg_img.header.get_zooms()[:3], float)
    nzv = np.argwhere(lab > 0)
    lo, hi = nzv.min(0), nzv.max(0) + 1
    pad = 8
    sub = np.pad(lab[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]], pad)
    A = reg_img.affine.copy()
    A[:3, 3] = reg_img.affine[:3, :3] @ (lo - pad) + reg_img.affine[:3, 3]

    field = ndi.gaussian_filter((sub > 0).astype(np.float32), sigma=SIGMA_MM / spacing)
    coarse = ndi.zoom(field, spacing / MESH_MM, order=1)
    verts, faces, _, _ = marching_cubes(coarse, 0.5, allow_degenerate=False)
    faces = faces.astype(np.int64)
    verts = verts * (np.array(sub.shape) - 1) / (np.array(coarse.shape) - 1)        # back to voxels of `sub`
    idx = ndi.distance_transform_edt(sub == 0, sampling=spacing, return_distances=False, return_indices=True)
    fill = sub[tuple(idx)]                                    # every voxel -> label of the nearest labelled voxel
    vi = np.clip(np.rint(verts).astype(int), 0, np.array(sub.shape) - 1)
    fl = fill[vi[:, 0], vi[:, 1], vi[:, 2]][faces]
    face_lab = np.where(fl[:, 1] == fl[:, 2], fl[:, 1], fl[:, 0])           # majority of the 3 corners
    world = _taubin(verts @ A[:3, :3].T + A[:3, 3], faces)
    v0, v1, v2 = (world[faces[:, k]] for k in range(3))
    if np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() < 0:               # outward winding
        faces = faces[:, ::-1]
    return world, faces, face_lab


def measurement_sites(case_out, regions):
    """Centerline (RAS mm), region of each point, and where each region's reported diameter was measured."""
    v6 = json.loads((case_out / "centerline" / "v6.json").read_text())
    clean = json.loads((case_out / "centerline" / "v6_clean_diameter.json").read_text())
    sinus = json.loads((case_out / "measurement.json").read_text())["sinus"]
    part = R.partition(v6, clean, float(sinus["start_mm_from_tip"]))
    cl, d, zone, info = part["centerline"], part["d"], part["region_of_point"], part["info"]
    n = len(d)
    prof = clean["profile"]
    arc = R._f(prof["arc_mm"])[:n]
    short, long_ = R._f(prof["short_clean_mm"])[:n], R._f(prof["long_clean_mm"])[:n]

    def argpeak(v, m):
        return int(np.argmax(np.where(m & np.isfinite(v) & (v > 0), v, -np.inf)))

    idx = {"sinus": int(np.argmin(np.abs(d - (sinus["start_mm_from_tip"] + sinus["window_end_mm_from_tip"]) / 2))),
           "ascending": argpeak(short, (d > info["root_end_mm"]) & (d < info["arch_start_mm"])),
           "arch": argpeak(long_, (d >= info["arch_start_mm"]) & (d <= info["arch_end_mm"])),
           "descending": argpeak(short, d > info["arch_end_mm"])}
    mid = clean.get("arch_midpoint") or {}
    if mid.get("long_mm") is not None and mid["long_mm"] >= long_[idx["arch"]]:
        idx["arch"] = int(np.argmin(np.abs(arc - mid["midpoint_arc_mm"])))
    sites = {}
    for z, i in idx.items():
        a, b = max(i - 3, 0), min(i + 3, n - 1)
        t = cl[b] - cl[a]
        sites[z] = {"center": cl[i], "normal": t / np.linalg.norm(t), "diameter_mm": regions[z]["diameter_mm"],
                    "class": regions[z]["class"]}
    return cl, zone, sites


def _orient(V, N, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    return F if np.einsum("ij,ij->", fn, N[F].mean(1)) >= 0 else F[:, ::-1]


def _tube(P, r, k=8):
    P = np.asarray(P, float)
    Tn = np.gradient(P, axis=0)
    Tn /= np.linalg.norm(Tn, axis=1, keepdims=True)
    a = np.array([1.0, 0, 0]) if abs(Tn[0, 0]) < 0.9 else np.array([0, 1.0, 0])
    N = [np.cross(Tn[0], a) / np.linalg.norm(np.cross(Tn[0], a))]
    for t in Tn[1:]:                                             # parallel transport
        v = N[-1] - t * (N[-1] @ t)
        N.append(v / np.linalg.norm(v) if np.linalg.norm(v) > 1e-9 else N[-1])
    N = np.array(N)
    B = np.cross(Tn, N)
    ang = np.linspace(0, 2 * np.pi, k, endpoint=False)
    rad = np.cos(ang)[None, :, None] * N[:, None, :] + np.sin(ang)[None, :, None] * B[:, None, :]
    V, Nn = (P[:, None, :] + r * rad).reshape(-1, 3), rad.reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(P) - 1), np.arange(k), indexing="ij")
    a0, a1 = i * k + j, i * k + (j + 1) % k
    F = np.concatenate([np.stack([a0, a1, a0 + k], -1).reshape(-1, 3), np.stack([a1, a1 + k, a0 + k], -1).reshape(-1, 3)])
    return V, Nn, _orient(V, Nn, F)


def _torus(c, nrm, big, r, ku=72, kv=8):
    e1 = np.cross(nrm, [1.0, 0, 0]) if abs(nrm[0]) < 0.9 else np.cross(nrm, [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(nrm, e1)
    u = np.linspace(0, 2 * np.pi, ku, endpoint=False)
    v = np.linspace(0, 2 * np.pi, kv, endpoint=False)
    e = np.cos(u)[:, None] * e1 + np.sin(u)[:, None] * e2
    Nn = np.cos(v)[None, :, None] * e[:, None, :] + np.sin(v)[None, :, None] * nrm[None, None, :]
    V = (c + big * e[:, None, :] + r * Nn).reshape(-1, 3)
    Nn = Nn.reshape(-1, 3)
    i, j = np.meshgrid(np.arange(ku), np.arange(kv), indexing="ij")
    a0, a1 = i * kv + j, i * kv + (j + 1) % kv
    b0, b1 = ((i + 1) % ku) * kv + j, ((i + 1) % ku) * kv + (j + 1) % kv
    F = np.concatenate([np.stack([a0, b0, a1], -1).reshape(-1, 3), np.stack([a1, b0, b1], -1).reshape(-1, 3)])
    return V, Nn, _orient(V, Nn, F)


def mesh_pack(case_dir, regions):
    """The 3D model as {"meta": ..., "b64": ...}: uint16 positions, int8 normals and uint16 indices per part."""
    world, faces, face_lab = _surface(case_dir)
    normals = _normals(world, faces)
    cl, zone, sites = measurement_sites(case_dir / "output", regions)
    parts = []                                                   # (meta, V, N, F), V in RAS mm
    for code, (key, name, region, col, alpha) in PARTS.items():
        f = faces[face_lab == code]
        if not len(f):
            continue
        used, inv = np.unique(f, return_inverse=True)
        meta = {"name": name, "part": key, "kind": "surface", "color": srgb_to_linear(hex_rgb(col)), "alpha": alpha}
        if region:
            meta.update(mm=regions[region]["diameter_mm"], cls=regions[region]["class"])
        parts.append((meta, world[used], normals[used], inv.reshape(-1, 3)))
    i = 0
    while i < len(zone):                                         # one centerline piece per region run
        j = i
        while j + 1 < len(zone) and zone[j + 1] == zone[i]:
            j += 1
        code = int(zone[i])
        pts = cl[i:min(j + 2, len(zone))]
        if code in PARTS and len(pts) >= 2:
            V, N, F = _tube(pts, 1.0)
            col = srgb_to_linear(hex_rgb(PARTS[code][3]) * 0.65 + 0.35)
            parts.append(({"name": PARTS[code][1] + " centerline", "part": PARTS[code][0], "kind": "centerline",
                           "color": col, "alpha": 1.0}, V, N, F))
        i = j + 1
    for code in (1, 2, 3, 4):
        key, name, region = PARTS[code][:3]
        s = sites[region]
        V, N, F = _torus(s["center"], s["normal"], s["diameter_mm"] / 2, 0.55)
        parts.append(({"name": name + " ring", "part": key, "kind": "ring", "color": np.ones(3), "alpha": 1.0,
                       "mm": s["diameter_mm"], "cls": s["class"], "radius": s["diameter_mm"] / 2000,
                       "center_ras": s["center"]}, V, N, F))

    surf = np.concatenate([p[1] for p in parts if p[0]["kind"] == "surface"])
    centre = (surf.min(0) + surf.max(0)) / 2

    def model(v):
        return (np.asarray(v, float) - centre) @ RAS_TO_MODEL.T / 1000      # metres, centred

    allv = np.concatenate([model(p[1]) for p in parts])
    vmin, scale = allv.min(0), float((allv.max(0) - allv.min(0)).max())
    pos, nor, idx, metas, v0, i0 = [], [], [], [], 0, 0
    for meta, V, N, F in parts:
        if len(V) > 65535:
            raise ValueError(f"{meta['name']}: {len(V)} vertices do not fit 16-bit indices; raise MESH_MM")
        mv = model(V)
        pos.append(np.round((mv - vmin) / scale * 65535).astype("<u2"))
        nor.append(np.round(N @ RAS_TO_MODEL.T * 127).astype("i1"))
        idx.append(F.astype("<u2").ravel())
        m = {k: v for k, v in meta.items() if k != "center_ras"}
        m["color"] = [round(float(x), 4) for x in meta["color"]]
        m["c"] = [round(float(x), 5) for x in (model(meta["center_ras"]) if "center_ras" in meta else mv.mean(0))]
        m["v"], m["i"] = [v0, len(V)], [i0, F.size]
        metas.append(m)
        v0, i0 = v0 + len(V), i0 + F.size
    blobs = [np.concatenate(pos).tobytes(), np.concatenate(nor).tobytes(), np.concatenate(idx).tobytes()]
    offs = np.cumsum([0] + [len(b) for b in blobs])
    size = surf.max(0) - surf.min(0)                              # RAS mm; the surfaces are centred on the origin
    meta = {"min": [float(x) for x in vmin], "scale": scale,
            "size": [round(float(x), 4) for x in np.abs(size @ RAS_TO_MODEL.T) / 1000],
            "pos": [int(offs[0]), len(blobs[0])],
            "nor": [int(offs[1]), len(blobs[1])], "idx": [int(offs[2]), len(blobs[2])], "parts": metas}
    return {"meta": meta, "b64": base64.b64encode(b"".join(blobs)).decode()}, v0, i0 // 3


# ----------------------------------------------------------------------------- site data

def _js(path, name, obj, sub=None):
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    head = f"window.{name} = window.{name} || {{}};\nwindow.{name}[{json.dumps(sub)}] = " if sub else f"window.{name} = "
    path.write_text(head + text + ";\n", encoding="utf-8")


def export(demo_root, tree_path, site_dir, images=True):
    demo_root, site_dir = Path(demo_root), Path(site_dir)
    data = site_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    tree = T.load_tree(tree_path)
    _js(data / "tree.js", "P2P_TREE", tree)

    cases, sims = [], {}
    for d in sorted(p.parent for p in demo_root.glob("*/case.json")):
        meta = json.loads((d / "case.json").read_text(encoding="utf-8"))
        cid = meta.setdefault("case_id", d.name)
        regions, study_class = read_measurements(d / "output" / "measurements.csv")
        events = ehr.load_events(d / "ehr.csv")
        demo = ehr.demographics(events, meta["study"]["datetime"])
        case = {"id": cid, "patient": {**meta.get("patient", {}), "sex": demo["sex"], "age": demo["age"],
                                       "birth_date": demo["birth_date"]},
                "study": meta["study"], "source": meta.get("source", {}), "study_class": study_class,
                "measurements": regions, "ehr": [ehr.public(e) for e in events]}
        layout_file = data / cid / "ct.json"
        if images:
            layout = ct_sheet(d, data / cid)
            if layout:
                layout_file.write_text(json.dumps(layout))
                log.info("%s: CT sheet, %d slices", cid, layout["n"])
            pack, nv, nt = mesh_pack(d, regions)
            _js(data / cid / "mesh.js", "P2P_MESH", pack, sub=cid)
            log.info("%s: 3D model, %d vertices, %d triangles", cid, nv, nt)
        if layout_file.exists():
            case["ct"] = json.loads(layout_file.read_text())
        if (data / cid / "mesh.js").exists():
            case["mesh"] = f"data/{cid}/mesh.js"
        cases.append(case)
        rec = d / "output" / "llm_plan.json"
        if rec.exists():
            r = json.loads(rec.read_text(encoding="utf-8"))
            fields = ("source", "model", "tree_version", "served_model", "status", "latency_s",
                      "input_tokens", "output_tokens", "output")
            sims[cid] = {k: r[k] for k in fields if k in r}
    order = {"aneurysm": 0, "dilation": 1, "normal": 2}
    cases.sort(key=lambda c: order.get(c["study_class"], 9))
    _js(data / "cases.js", "P2P_CASES", {"thresholds_mm": T.THRESHOLDS_MM, "region_names": T.REGION_NAME, "cases": cases})
    _js(data / "llm_sim.js", "P2P_LLM_SIM", {"tree_version": tree["version"], "cases": sims})
    log.info("site data: %d cases, %d saved LLM examples -> %s", len(cases), len(sims), data)
    return cases
