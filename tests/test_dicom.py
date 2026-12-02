"""DICOM -> NIfTI on a synthetic CT series (no patient data). Skipped unless pydicom and dicom2nifti are installed."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

import numpy as np

HAVE = all(importlib.util.find_spec(m) for m in ("pydicom", "dicom2nifti"))


@unittest.skipUnless(HAVE, "needs pydicom and dicom2nifti (pip install 'beyond-the-clot[imaging]' pydicom)")
class DicomToNifti(unittest.TestCase):
    def test_round_trip_keeps_hounsfield_units(self):
        import nibabel as nib
        from pydicom.dataset import FileDataset, FileMetaDataset
        from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian, generate_uid

        from beyond_the_clot.imaging.dicom import dicom_to_nifti
        nz, ny, nx = 12, 32, 40
        hu = np.random.default_rng(0).integers(-1000, 1500, size=(nz, ny, nx)).astype(np.int16)
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "series"
            d.mkdir()
            series, study, frame = generate_uid(), generate_uid(), generate_uid()
            for k in range(nz):
                meta = FileMetaDataset()
                meta.MediaStorageSOPClassUID, meta.MediaStorageSOPInstanceUID = CTImageStorage, generate_uid()
                meta.TransferSyntaxUID = ExplicitVRLittleEndian
                ds = FileDataset(str(d / f"{k:03d}.dcm"), {}, file_meta=meta, preamble=b"\0" * 128)
                ds.SOPClassUID, ds.SOPInstanceUID = CTImageStorage, meta.MediaStorageSOPInstanceUID
                ds.Modality, ds.PatientID = "CT", "SYNTHETIC"
                ds.StudyInstanceUID, ds.SeriesInstanceUID, ds.FrameOfReferenceUID = study, series, frame
                ds.SeriesNumber, ds.InstanceNumber, ds.Rows, ds.Columns = 1, k + 1, ny, nx
                ds.PixelSpacing, ds.SliceThickness = [0.8, 0.7], 1.25
                ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
                ds.ImagePositionPatient = [-20.0, -15.0, -100.0 + 1.25 * k]
                ds.SamplesPerPixel, ds.PhotometricInterpretation = 1, "MONOCHROME2"
                ds.BitsAllocated, ds.BitsStored, ds.HighBit, ds.PixelRepresentation = 16, 16, 15, 0
                ds.RescaleIntercept, ds.RescaleSlope = -1024, 1
                ds.ImageType = ["ORIGINAL", "PRIMARY", "AXIAL"]
                ds.PixelData = (hu[k] + 1024).astype(np.uint16).tobytes()
                ds.save_as(d / f"{k:03d}.dcm", enforce_file_format=True)
            img = nib.load(str(dicom_to_nifti(d, Path(tmp) / "ct.nii.gz")))
            a = np.asanyarray(img.dataobj).astype(np.int32)
            self.assertEqual(tuple(round(float(z), 3) for z in img.header.get_zooms()), (0.7, 0.8, 1.25))
            ref = np.transpose(hu, (2, 1, 0)).astype(np.int32)[:, ::-1, :]     # LPS rows -> RAS: y flips
            self.assertTrue(np.array_equal(a, ref))


if __name__ == "__main__":
    unittest.main()
