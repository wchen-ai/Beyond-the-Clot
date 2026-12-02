# Follow-up plan: aneurysm

**Draft for clinician review, not an order.** Simplified demonstration tree. Thresholds, bindings and guideline links are a draft for clinician review, not clinical advice.

- Patient: Gerald M. Whitcombe, Male, age 38.4 (fictitious scenario)
- Study: CT Angiogram Chest, PE Protocol, 2018-04-09T09:00
- Tree: Incidental thoracic aortic finding: demo tree (demo-1.0)
- EHR: 16 of 17 rows are before the CT

## Summary

Aortic root aneurysm (45.8 mm). Relevant history: age 38, systolic BP 165 mmHg, bicuspid aortic valve. Consider echocardiogram, ECG-gated CTA of the thoracic aorta, follow-up aortic imaging in 6 to 12 months, cardiology referral and genetics referral.

## Suggested orders and referrals

### Order transthoracic echocardiogram (order)

- Because: Root or ascending aorta dilated (≥ 40 mm): yes
- Because: Echocardiogram in the last 12 months: not found
- Guideline §6.4.3.1, COR 1, LOE C-LD: "In patients with a dilated thoracic aorta, a TTE is recommended at the time of diagnosis to assess aortic valve anatomy, aortic valve function, and thoracic aortic diameters."

### Order ECG-gated CT angiography of the thoracic aorta (order)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Aortic CTA or MRA in the last 12 months: not found
- Guideline §3.1, COR 1, LOE C-EO: "In patients with known or suspected aortic disease, when performing CT or MR imaging, it is recommended that the root and ascending aortic diameters be measured from inner-edge to inner-edge, using an electrocardiographic-synchronized technique."
- Guideline §6.4.3.1, COR 2a, LOE C-LD: "In patients with a dilated thoracic aorta, a CT or MRI at the time of diagnosis is reasonable to assess thoracic aortic anatomy and diameters."
- Note: The index CT pulmonary angiogram is not ECG-gated, so root and ascending diameters need confirmation.

### Order follow-up aortic imaging in 6 to 12 months (order)

- Because: Is the finding new: yes
- Guideline §6.4.3.1, COR 2a, LOE C-LD: "In patients with a dilated thoracic aorta, follow-up imaging (with TTE, CT, or MRI, as appropriate based on individual anatomy) in 6 to 12 months is reasonable to determine the rate of aortic enlargement; if stable, surveillance imaging every 6 to 24 months (depending on aortic diameter) is reasonable."

### Refer to cardiology (aortic clinic) (referral)

- Because: Specialist aortic follow-up needed: yes
- Because: Cardiology visit in the last 12 months: not found
- Guideline §6.4.1.1, COR 1, LOE B-NR: "In patients with TAA and an average systolic BP (SBP) of ≥130 mm Hg or an average diastolic BP (DBP) of ≥80 mm Hg, the use of antihypertensive medications is recommended to reduce risk of cardiovascular events."
- Guideline §6.1.3.1, COR 1, LOE C-LD: "In patients with a BAV and a diameter of the aortic root, ascending aorta, or both of ≥4.0 cm, lifelong surveillance imaging of the aortic root and ascending aorta by TTE, CT, or MRI is recommended at an interval dependent on aortic diameter and rate of growth."

### Refer to medical genetics (referral)

- Because: Root or ascending aneurysm (≥ 45 mm): yes
- Because: Risk factor for heritable aortic disease: yes
- Guideline §6.1.2.1, COR 1, LOE B-NR: "In patients with aortic root/ascending aortic aneurysms or aortic dissection and risk factors for HTAD (Table 8, Figure 17), genetic testing to identify pathogenic/likely pathogenic variants (ie, mutations) is recommended."


## Not suggested

- Order 12-lead ECG: 12-lead ECG in the last 12 months: yes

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
| Bicuspid aortic valve | yes (2015-03-26, ICD10CM/Q23.1) |
| Family history of aortic disease | not found |
| Marfan or Ehlers-Danlos syndrome | not found |
| Aortic aneurysm already diagnosed | not found |
| Echocardiogram in the last 12 months | not found (last 2015-03-26, outside the window) |
| Aortic CTA or MRA in the last 12 months | not found |
| 12-lead ECG in the last 12 months | yes (2018-04-09, CPT4/93000) |
| Cardiology visit in the last 12 months | not found |

## Stage 3: reasoning

| Question | Answer | Conditions |
|---|---|---|
| Root or ascending aorta dilated (≥ 40 mm)? | yes | ANY of: ✓ Aortic root diameter 45.8 mm (needs >= 40); ✗ Ascending aorta diameter 32.4 mm (needs >= 40) |
| Root or ascending aneurysm (≥ 45 mm)? | yes | ANY of: ✓ Aortic root diameter 45.8 mm (needs >= 45); ✗ Ascending aorta diameter 32.4 mm (needs >= 45) |
| Arch or descending aorta dilated (≥ 35 mm)? | no | ANY of: ✗ Aortic arch diameter 29.8 mm (needs >= 35); ✗ Descending aorta diameter 28.5 mm (needs >= 35) |
| Any thoracic aortic dilation? | yes | ANY of: ✓ Root or ascending aorta dilated (≥ 40 mm): yes; ✗ Arch or descending aorta dilated (≥ 35 mm): no |
| Is the finding new? | yes | ALL of: ✓ Any thoracic aortic dilation: yes; ✓ Aortic aneurysm already diagnosed: not found |
| Aneurysm before age 60? | yes | ALL of: ✓ Root or ascending aneurysm (≥ 45 mm): yes; ✓ Age at the CT 38.4 y (needs < 60) |
| Risk factor for heritable aortic disease? | yes | ANY of: ✓ Aneurysm before age 60: yes; ✗ Family history of aortic disease: not found; ✗ Marfan or Ehlers-Danlos syndrome: not found |
| Bicuspid valve with a dilated aorta? | yes | ALL of: ✓ Bicuspid aortic valve: yes; ✓ Root or ascending aorta dilated (≥ 40 mm): yes |
| Blood pressure above target (SBP ≥ 130)? | yes | ALL of: ✓ Any thoracic aortic dilation: yes; ✓ Systolic blood pressure 165 mmHg (needs >= 130) |
| Specialist aortic follow-up needed? | yes | ANY of: ✓ Root or ascending aneurysm (≥ 45 mm): yes; ✓ Risk factor for heritable aortic disease: yes; ✓ Bicuspid valve with a dilated aorta: yes; ✓ Blood pressure above target (SBP ≥ 130): yes |
