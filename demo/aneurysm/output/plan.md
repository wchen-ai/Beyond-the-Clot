# Follow-up plan: aneurysm

**Draft for clinician review, not an order.** Simplified demonstration tree. Thresholds, bindings and guideline links are a draft for clinician review, not clinical advice.

- Patient: Patient A, Male, age 38.4 (fictitious scenario)
- Study: CT Angiogram Chest, PE Protocol, 2018-04-09T09:00
- Tree: Incidental thoracic aortic finding: demo tree (demo-1.3)
- EHR: 18 of 19 rows are before the CT

## Summary

Aortic root aneurysm (45.8 mm). Relevant history: age 38, systolic BP 165 mmHg, bicuspid aortic valve on prior echocardiogram, family history of aortic aneurysm. Repeat aortic imaging in 6 to 12 months. Refer to cardiology and medical genetics. Review blood pressure management. Given the family history, discuss imaging of the intracranial arteries, cervical arteries and abdominal aorta.

## Suggested follow-up

### Order follow-up aortic imaging in 6 to 12 months (order)

- Because: Is the finding new: yes
- Guideline §6.4.3.1, COR 2a, LOE C-LD: "In patients with a dilated thoracic aorta, follow-up imaging (with TTE, CT, or MRI, as appropriate based on individual anatomy) in 6 to 12 months is reasonable to determine the rate of aortic enlargement; if stable, surveillance imaging every 6 to 24 months (depending on aortic diameter) is reasonable."

### Refer to cardiology (aortic clinic) (referral)

- Because: Arrange specialist aortic follow-up: yes
- Because: Cardiology visit in the last 12 months: not found
- Guideline §6.1.3.1, COR 1, LOE C-LD: "In patients with a BAV and a diameter of the aortic root, ascending aorta, or both of ≥4.0 cm, lifelong surveillance imaging of the aortic root and ascending aorta by TTE, CT, or MRI is recommended at an interval dependent on aortic diameter and rate of growth."

### Refer to medical genetics (referral)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Risk factor for heritable aortic disease: yes
- Guideline §6.1.2.1, COR 1, LOE B-NR: "In patients with aortic root/ascending aortic aneurysms or aortic dissection and risk factors for HTAD (Table 8, Figure 17), genetic testing to identify pathogenic/likely pathogenic variants (ie, mutations) is recommended."

### Consider blood pressure management (review)

- Because: Blood pressure above target (SBP ≥ 130): yes
- Guideline §6.4.1.1, COR 1, LOE B-NR: "In patients with TAA and an average systolic BP (SBP) of ≥130 mm Hg or an average diastolic BP (DBP) of ≥80 mm Hg, the use of antihypertensive medications is recommended to reduce risk of cardiovascular events."
- Note: Review repeat or home blood pressures and current treatment with the care team. The demo uses the latest systolic value to prompt review.

### Consider head imaging (intracranial arteries) (review)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Documented family history of aortic aneurysm: yes
- Note: The thoracic aneurysm and documented family history raise concern for aneurysm or dilation elsewhere. The specialist can review the affected vascular beds in the family and decide whether to image the intracranial arteries.

### Consider neck imaging (cervical arteries) (review)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Documented family history of aortic aneurysm: yes
- Note: The thoracic aneurysm and documented family history raise concern for aneurysm or dilation elsewhere. The specialist can review the affected vascular beds in the family and decide whether to image the cervical arteries.

### Consider abdominal imaging (abdominal aorta) (review)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Documented family history of aortic aneurysm: yes
- Note: The thoracic aneurysm and documented family history raise concern for aneurysm or dilation elsewhere. The specialist can review the affected vascular beds in the family and decide whether to image the abdominal aorta.


## Not suggested

- Request echocardiography to assess the aortic valve: Prior echocardiogram documents a bicuspid aortic valve: yes
- Consider ECG-gated thoracic CTA now if the diameter is uncertain: Motion on the non-gated PE study can make the root diameter uncertain. The reviewing clinician can request immediate gated confirmation if the measurement would change management.
- Order 12-lead ECG: 12-lead ECG in the last 12 months: yes

## Specialist routing

Arrange specialist aortic follow-up: yes

## Stage 1: measurement

| Node | Value |
|---|---|
| Aortic root diameter | 45.8 mm |
| Ascending aorta diameter | 32.4 mm |
| Aortic arch diameter | 29.8 mm |
| Descending aorta diameter | 28.5 mm |

## Stage 2: EHR retrieval

| Node | Value |
|---|---|
| Age at the CT | 38.4 y |
| Hypertension | yes (2015-03-12, ICD10CM/I10) |
| Systolic blood pressure | 165 mmHg (2018-04-09, LOINC/8480-6) |
| Bicuspid aortic valve | yes (2015-03-26, ECHO_REPORT/BAV) |
| Documented family history of aortic aneurysm | yes (2017-11-08, FAMILY_HISTORY/AORTIC_ANEURYSM) |
| Marfan or Ehlers-Danlos syndrome | not found |
| Aortic aneurysm already diagnosed | not found |
| Echocardiogram in the last 12 months | not found (last 2015-03-26, outside the window) |
| Prior echocardiogram documents a bicuspid aortic valve | yes (2015-03-26, ECHO_REPORT/BAV) |
| Aortic CTA or MRA in the last 12 months | not found |
| 12-lead ECG in the last 12 months | yes (2018-04-09, CPT4/93000) |
| Cardiology visit in the last 12 months | not found |

## Stage 3: reasoning

| Question | Answer | Conditions |
|---|---|---|
| Root or ascending aorta dilated (≥ 40 mm)? | yes | ANY (either site where indicated): ✓ Aortic root diameter 45.8 mm (needs >= 40); ✗ Ascending aorta diameter 32.4 mm (needs >= 40) |
| Root or ascending aneurysm (≥ 45 mm)? | yes | ANY (either site where indicated): ✓ Aortic root diameter 45.8 mm (needs >= 45); ✗ Ascending aorta diameter 32.4 mm (needs >= 45) |
| Arch or descending aorta dilated (≥ 35 mm)? | no | ANY (either site where indicated): ✗ Aortic arch diameter 29.8 mm (needs >= 35); ✗ Descending aorta diameter 28.5 mm (needs >= 35) |
| Is the finding new? | yes | ALL (either site where indicated): ✓ Aortic aneurysm already diagnosed: not found; ✓ Either site · Root or ascending aorta dilated (≥ 40 mm): yes; ✗ Either site · Arch or descending aorta dilated (≥ 35 mm): no |
| Aneurysm before age 60? | yes | ALL (either site where indicated): ✓ Root or ascending aneurysm (≥ 45 mm): yes; ✓ Age at the CT 38.4 y (needs < 60) |
| Risk factor for heritable aortic disease? | yes | ANY (either site where indicated): ✓ Aneurysm before age 60: yes; ✓ Documented family history of aortic aneurysm: yes; ✗ Marfan or Ehlers-Danlos syndrome: not found |
| Bicuspid valve with a dilated aorta? | yes | ALL (either site where indicated): ✓ Bicuspid aortic valve: yes; ✓ Root or ascending aorta dilated (≥ 40 mm): yes |
| Blood pressure above target (SBP ≥ 130)? | yes | ALL (either site where indicated): ✓ Systolic blood pressure 165 mmHg (needs >= 130); ✓ Either site · Root or ascending aorta dilated (≥ 40 mm): yes; ✗ Either site · Arch or descending aorta dilated (≥ 35 mm): no |
| No abnormality | no | ALL (either site where indicated): ✓ Aortic root diameter 45.8 mm (needs > 0); ✓ Ascending aorta diameter 32.4 mm (needs > 0); ✓ Aortic arch diameter 29.8 mm (needs > 0); ✓ Descending aorta diameter 28.5 mm (needs > 0); ✗ Root or ascending aorta dilated (≥ 40 mm): yes; ✓ Arch or descending aorta dilated (≥ 35 mm): no |
