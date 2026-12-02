"""CT NIfTI -> TotalSegmentator segmentation.

Exactly as run for the study: TotalSegmentator 2.11.0, task `total` (default), one multilabel NIfTI per CT
(--ml), no fine-tuning and no post-processing. A GPU is recommended (less than 4 GB of memory per job).
Labels used downstream: 52 aorta, 54 brachiocephalic trunk, 56 left subclavian artery, 58 left common
carotid artery.
"""
import logging
import os
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def totalsegmentator(ct_path, out_path, device="gpu:0", executable=None):
    """Run TotalSegmentator on one CT; returns the output path. `executable` defaults to $TS_BIN or the
    TotalSegmentator found on PATH (it can live in its own environment)."""
    exe = executable or os.environ.get("TS_BIN") or shutil.which("TotalSegmentator")
    if not exe:
        raise FileNotFoundError("TotalSegmentator not found: pip install TotalSegmentator==2.11.0, or set TS_BIN")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "-i", str(ct_path), "-o", str(out_path), "--ml", "--device", device]
    log.info("%s", " ".join(cmd))
    subprocess.run(cmd, check=True)
    return out_path
