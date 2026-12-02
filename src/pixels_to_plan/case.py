"""A case folder, read without any imaging dependency.

  case.json                 study time (and, for the demo, a fictitious patient label)
  ehr.csv                   the EHR export (see ehr.py)
  output/measurements.csv   one row per aortic region, written by `p2p measure`
"""
import csv
import json
from pathlib import Path

from . import ehr


def read_measurements(path):
    """measurements.csv -> {region: {"diameter_mm": float | None, "class": str | None}}, study_class."""
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    regions = {r["region"]: {"diameter_mm": float(r["diameter_mm"]) if r["diameter_mm"] else None,
                             "class": r["class"] or None} for r in rows}
    return regions, (rows[0]["study_class"] or None) if rows else None


def load_case(case_dir):
    """-> case.json content, measurements by region, EHR events."""
    case_dir = Path(case_dir)
    meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    meta.setdefault("case_id", case_dir.name)
    regions, _ = read_measurements(case_dir / "output" / "measurements.csv")
    return meta, regions, ehr.load_events(case_dir / "ehr.csv")
