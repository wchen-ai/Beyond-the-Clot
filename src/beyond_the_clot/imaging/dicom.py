"""DICOM series -> CT NIfTI.

INSPECT releases its CTPAs as NIfTI, so the demo cases start at the NIfTI. For sites that start from DICOM,
this converts one series folder with dicom2nifti (a TotalSegmentator dependency, so it is already present in
the segmentation environment). The output keeps Hounsfield units (rescale slope/intercept applied) and is
reoriented to the NIfTI convention TotalSegmentator expects.
"""
import logging
from pathlib import Path

log = logging.getLogger(__name__)


def dicom_to_nifti(dicom_dir, out_path):
    """Convert the single CT series in `dicom_dir` to `out_path` (.nii.gz). Returns the output path."""
    try:
        import dicom2nifti
        import dicom2nifti.settings as settings
    except ImportError as e:  # pragma: no cover - optional dependency
        raise ImportError("DICOM conversion needs dicom2nifti: pip install 'beyond-the-clot[imaging]'") from e
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    settings.disable_validate_slice_increment()      # tolerate small gaps, as scanners export them
    dicom2nifti.dicom_series_to_nifti(str(dicom_dir), str(out_path), reorient_nifti=True)
    log.info("wrote %s", out_path)
    return out_path
