"""Segmentation -> four-region aortic diameters and classes, for one CT.

  step 1  centerline.run_geometry   centerline, supra-aortic branches, clean cross-section profile, arch midpoint
  step 2  sinus.measure_sinus       sinuses of Valsalva: median long axis over a 20 mm window of usable cuts
  step 3  regions.partition         root / ascending / arch / descending along the centerline
  step 4  regions.measure           diameter and class per region, study class
  step 5  regions.label_volume      4-region label map on the CT grid

Writes into <out_dir>:
  measurements.csv            one row per region (the table the knowledge-graph steps read)
  measurement.json            the same plus region boundaries and sinus-window details
  aorta_4regions_seg.nii.gz   uint8 label map: 0 background, 1 root, 2 ascending, 3 arch, 4 descending
  centerline/v6.json, centerline/v6_clean_diameter.json   step-1 intermediates (optional)
"""
import csv
import json
import logging
from pathlib import Path

import nibabel as nib
import numpy as np

from ..case import read_measurements  # noqa: F401  (kept importable from here)
from . import regions as R
from .centerline import run_geometry
from .geometry import AORTA_LABEL
from .sinus import measure_sinus

log = logging.getLogger(__name__)

TOTALSEG_LABELS = {"aorta": 52, "brachiocephalic_trunk": 54, "subclavian_artery_left": 56,
                   "common_carotid_artery_left": 58}
CSV_FIELDS = ["image_id", "region", "region_label", "region_name", "axis", "diameter_mm",
              "dilation_threshold_mm", "aneurysm_threshold_mm", "class", "study_class"]


def _scalar(x):
    if isinstance(x, np.generic):
        return x.item()
    return x


def measure_case(seg_path, out_dir, image_id=None, write_intermediate=True):
    """Run steps 1-5 on one TotalSegmentator `total` multilabel segmentation; return the result dict."""
    seg_path, out_dir = Path(seg_path), Path(out_dir)
    image_id = image_id or seg_path.name.split(".nii")[0]
    out_dir.mkdir(parents=True, exist_ok=True)

    img = nib.load(str(seg_path))
    seg = np.asanyarray(img.dataobj).astype(np.int32)
    if seg.ndim == 4:
        seg = seg[..., 0]
    spacing = np.array(img.header.get_zooms()[:3], float)

    log.info("%s: centerline and branches", image_id)
    v6, clean, pieces = run_geometry(seg, img.affine, spacing, image_id)
    v6, clean = json.loads(json.dumps(v6)), json.loads(json.dumps(clean))   # exactly what is written to disk
    if write_intermediate:
        (out_dir / "centerline").mkdir(exist_ok=True)
        (out_dir / "centerline" / "v6.json").write_text(json.dumps(v6))
        (out_dir / "centerline" / "v6_clean_diameter.json").write_text(json.dumps(clean))

    log.info("%s: sinuses of Valsalva", image_id)
    sinus = measure_sinus(v6, clean, seg == AORTA_LABEL, np.linalg.inv(img.affine))
    if sinus.get("diameter_mm") is None or sinus.get("start_mm_from_tip") is None:
        raise ValueError(f"{image_id}: sinus not measurable ({sinus.get('primary_rule_failure')})")

    log.info("%s: four regions", image_id)
    part = R.partition(v6, clean, float(sinus["start_mm_from_tip"]))
    res = R.measure(part, clean, float(sinus["diameter_mm"]))

    lab = R.label_volume(pieces, img.affine, part)
    out = nib.Nifti1Image(lab, img.affine, header=img.header)
    out.set_data_dtype(np.uint8)
    nib.save(out, str(out_dir / "aorta_4regions_seg.nii.gz"))

    rows = []
    for z in R.REGIONS:
        dil, aneu = R.THRESHOLDS_MM[z]
        rows.append({"image_id": image_id, "region": z, "region_label": R.REGION_LABEL[z],
                     "region_name": R.REGION_NAME[z], "axis": R.AXIS[z], "diameter_mm": res["diameter_mm"][z],
                     "dilation_threshold_mm": dil, "aneurysm_threshold_mm": aneu, "class": res["class"][z],
                     "study_class": res["study_class"]})
    with open(out_dir / "measurements.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)

    keep = ("method", "diameter_mm", "max_long_mm", "n_planes", "start_mm_from_tip", "window_end_mm_from_tip",
            "plateau_mm", "frac_slices_kept", "triage_flag")
    result = {"image_id": image_id, "segmentation": seg_path.name, "segmentation_labels": TOTALSEG_LABELS,
              "regions": rows, "study_class": res["study_class"],
              "partition": {k: _scalar(v) for k, v in part["info"].items()},
              "sinus": {k: _scalar(sinus[k]) for k in keep if k in sinus},
              "region_volume_ml": {z: round(float((lab == R.REGION_LABEL[z]).sum() * np.prod(spacing)) / 1000, 2)
                                   for z in R.REGIONS}}
    (out_dir / "measurement.json").write_text(json.dumps(result, indent=1))
    return result
