# Data and sources

## The demo cases are scenarios

Patient A (`demo/aneurysm`) and Patient B (`demo/normal`) each pair one de-identified INSPECT scan with a fictional chart.
For each scan, the browser shows 36 downsampled axial slices (384 × 384 pixels), a segmentation overlay,
a 3D aortic model and diameter measurements. All names, medical record numbers, encounter dates and EHR histories
were created for the demonstration. [Stanford AIMI INSPECT dataset](https://aimi.stanford.edu/datasets/inspect-Multimodal-Dataset-for-Pulmonary-Embolism-Diagnosis-and-Prognosis)

| Part | Real or invented | Source |
|---|---|---|
| CT, segmentation, measurements | Real | A public, de-identified CT pulmonary angiogram from INSPECT |
| Patient name, sex, date of birth, record number, location | **Invented** | Written for the demo |
| EHR rows (`ehr.csv`) and all dates | **Invented** | Written for the demo, so that each case exercises the tree |

No row of `ehr.csv` describes a real person. The names do not belong to the people who were scanned.

| Case | INSPECT image | Measured class | The story the record tells |
|---|---|---|---|
| `aneurysm` | PE452a659 | root aneurysm, 45.8 mm | 38 years old, hypertension, bicuspid aortic valve on an echo three years ago, documented family history of aortic aneurysm, ECG done the same morning. The plan includes cardiology and genetics referrals, aortic surveillance, blood pressure review and consideration of head, neck and abdominal vascular imaging |
| `normal` | PE45299e1 | normal | 32 years old, no aortic history |

### Files per case

| File | Content |
|---|---|
| `case.json` | The scenario: patient label, CT time, and the INSPECT image the CT comes from |
| `ehr.csv` | The scenario's record. Columns: `time, code, description, value, unit` |
| `segmentation.nii.gz` | TotalSegmentator 2.11.0 output on the INSPECT CT (task `total`, multilabel) |
| `output/measurements.csv` | One row per region: diameter, axis, thresholds, class, study class |
| `output/measurement.json` | The same, with region boundaries and details of the sinus window |
| `output/aorta_4regions_seg.nii.gz` | Label map on the CT grid: 1 root, 2 ascending, 3 arch, 4 descending |
| `output/centerline/` | Centerline, branches and diameter profile |
| `output/plan.json`, `plan.md` | The tree-based plan |
| `output/llm_plan.json` | Each baseline case has a prepared example marked `source: simulation`, with answers and reasons for every Stage 3 and 4 node. Earlier provider responses are kept in each case’s `llm_plan.demo-1.0.archived.json`. |

The CT volumes are not in the repository (`demo/*/ct.nii.gz` is ignored). They are needed only to rebuild the CT
slices of the live demo (`p2p export-web`); get them from INSPECT by image id. `p2p export-web --no-images` rebuilds
everything else without them.

### `ehr.csv`

```
time,code,description,value,unit
1979-11-02,DEMOGRAPHICS/birth_date,Date of birth,1979-11-02,
2015-03-12T10:20,ICD10CM/I10,Essential (primary) hypertension,,
2018-04-09T07:20,LOINC/8480-6,Systolic blood pressure,165,mmHg
```

Times have no time zone. Rows at or after the CT time are ignored by the tree. The descriptions are written in plain
words for the demo; they are not the official descriptors of any code system.

## Sources

| Item | Source | Terms |
|---|---|---|
| CTs behind `segmentation.nii.gz`, `docs/data/*/ct.jpg`, `ovl.png`, `mesh.js` | INSPECT: Huang S-C et al., "INSPECT: A Multimodal Dataset for Patient Outcome Prediction of Pulmonary Embolisms", NeurIPS 2023 Datasets and Benchmarks. Stanford AIMI. | Stanford AIMI dataset terms. The CTs are de-identified. Only derived data is included here: masks, 36 downsampled 8-bit slices per case, and surface meshes. |
| Segmentation model | TotalSegmentator 2.11.0: Wasserthal J et al., Radiology: Artificial Intelligence 2023;5(5):e230024 | Apache-2.0 |
| Guideline quotes in `knowledge/tree.json` | Isselbacher EM et al., "2022 ACC/AHA Guideline for the Diagnosis and Management of Aortic Disease", Circulation 2022;146:e334-e482, doi:10.1161/CIR.0000000000001106 | © American Heart Association and American College of Cardiology Foundation. Short quotes with section, class and level of evidence, for attribution. |
| Code systems named in the tree and the scenarios | ICD-10-CM (CDC/NCHS), LOINC (Regenstrief Institute), RxNorm (US National Library of Medicine), CPT (American Medical Association) | Only code identifiers are used. CPT is a registered trademark of the American Medical Association. This material contains content from LOINC (https://loinc.org). |
| The tree, the scenarios, the code | This project | MIT |

## What the demo is not

- It is not a study of real patients. The numbers of suggested actions per case are a property of the scenarios.
- It is not validated. The thresholds, code lists and guideline links in the tree are a draft for clinician review.
- The live demo's chart page imitates the layout of an electronic health record for illustration. It is not a real
  EHR and is not affiliated with any hospital or EHR vendor.
