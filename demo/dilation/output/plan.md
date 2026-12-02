# Follow-up plan: dilation

**Draft for clinician review, not an order.** Simplified demonstration tree. Thresholds, bindings and guideline links are a draft for clinician review, not clinical advice.

- Patient: Daniel R. Okafor, Male, age 46.4 (fictitious scenario)
- Study: CT Angiogram Chest, PE Protocol, 2018-06-14T16:37
- Tree: Incidental thoracic aortic finding: demo tree (demo-1.1)
- EHR: 12 of 13 rows are before the CT

## Summary

Aortic root dilation (40.8 mm) and ascending aorta dilation (43.4 mm). Relevant history: hypertension, systolic BP 155 mmHg. Consider echocardiogram, 12-lead ECG, follow-up aortic imaging in 6 to 12 months and cardiology referral.

## Suggested orders and referrals

### Order transthoracic echocardiogram (order)

- Because: Root or ascending aorta dilated (≥ 40 mm): yes
- Because: Echocardiogram in the last 12 months: not found
- Because: Use the specialist-referral pathway in this demo: no
- Guideline §6.4.3.1, COR 1, LOE C-LD: "In patients with a dilated thoracic aorta, a TTE is recommended at the time of diagnosis to assess aortic valve anatomy, aortic valve function, and thoracic aortic diameters."

### Order 12-lead ECG (order)

- Because: Any thoracic aortic dilation: yes
- Because: Hypertension: yes
- Because: 12-lead ECG in the last 12 months: not found
- Note: Baseline cardiac evaluation in a hypertensive patient. Local practice; the aortic guideline has no ECG recommendation.

### Order follow-up aortic imaging in 6 to 12 months (order)

- Because: Is the finding new: yes
- Because: Use the specialist-referral pathway in this demo: no
- Guideline §6.4.3.1, COR 2a, LOE C-LD: "In patients with a dilated thoracic aorta, follow-up imaging (with TTE, CT, or MRI, as appropriate based on individual anatomy) in 6 to 12 months is reasonable to determine the rate of aortic enlargement; if stable, surveillance imaging every 6 to 24 months (depending on aortic diameter) is reasonable."

### Refer to cardiology (aortic clinic) (referral)

- Because: Specialist aortic follow-up needed: yes
- Because: Cardiology visit in the last 12 months: not found
- Guideline §6.4.1.1, COR 1, LOE B-NR: "In patients with TAA and an average systolic BP (SBP) of ≥130 mm Hg or an average diastolic BP (DBP) of ≥80 mm Hg, the use of antihypertensive medications is recommended to reduce risk of cardiovascular events."
- Guideline §6.1.3.1, COR 1, LOE C-LD: "In patients with a BAV and a diameter of the aortic root, ascending aorta, or both of ≥4.0 cm, lifelong surveillance imaging of the aortic root and ascending aorta by TTE, CT, or MRI is recommended at an interval dependent on aortic diameter and rate of growth."


## Not suggested

- Order ECG-gated CT angiography of the thoracic aorta: Root or ascending aneurysm (≥ 45 mm): no
- Refer to medical genetics: Root or ascending aneurysm (≥ 45 mm): no; Risk factor for heritable aortic disease: no

## Stage 1: measurement

| Node | Value |
|---|---|
| Aortic root diameter | 40.8 mm |
| Ascending aorta diameter | 43.4 mm |
| Aortic arch diameter | 34 mm |
| Descending aorta diameter | 31.9 mm |

## Stage 2: EHR retrieval

| Node | Value |
|---|---|
| Age at the CT | 46.4 y |
| Hypertension | yes (2016-09-02, ICD10CM/I10) |
| Systolic blood pressure | 155 mmHg (2018-06-14, LOINC/8480-6) |
| Bicuspid aortic valve | not found |
| Family history of aortic disease | not found |
| Marfan or Ehlers-Danlos syndrome | not found |
| Aortic aneurysm already diagnosed | not found |
| Echocardiogram in the last 12 months | not found |
| Prior echocardiogram documents a bicuspid aortic valve | not found |
| Aortic CTA or MRA in the last 12 months | not found |
| 12-lead ECG in the last 12 months | not found |
| Cardiology visit in the last 12 months | not found |

## Stage 3: reasoning

| Question | Answer | Conditions |
|---|---|---|
| Root or ascending aorta dilated (≥ 40 mm)? | yes | ANY of: ✓ Aortic root diameter 40.8 mm (needs >= 40); ✓ Ascending aorta diameter 43.4 mm (needs >= 40) |
| Root or ascending aneurysm (≥ 45 mm)? | no | ANY of: ✗ Aortic root diameter 40.8 mm (needs >= 45); ✗ Ascending aorta diameter 43.4 mm (needs >= 45) |
| Arch or descending aorta dilated (≥ 35 mm)? | no | ANY of: ✗ Aortic arch diameter 34 mm (needs >= 35); ✗ Descending aorta diameter 31.9 mm (needs >= 35) |
| Any thoracic aortic dilation? | yes | ANY of: ✓ Root or ascending aorta dilated (≥ 40 mm): yes; ✗ Arch or descending aorta dilated (≥ 35 mm): no |
| Is the finding new? | yes | ALL of: ✓ Any thoracic aortic dilation: yes; ✓ Aortic aneurysm already diagnosed: not found |
| Aneurysm before age 60? | no | ALL of: ✗ Root or ascending aneurysm (≥ 45 mm): no; ✓ Age at the CT 46.4 y (needs < 60) |
| Risk factor for heritable aortic disease? | no | ANY of: ✗ Aneurysm before age 60: no; ✗ Family history of aortic disease: not found; ✗ Marfan or Ehlers-Danlos syndrome: not found |
| Bicuspid valve with a dilated aorta? | no | ALL of: ✗ Bicuspid aortic valve: not found; ✓ Root or ascending aorta dilated (≥ 40 mm): yes |
| Blood pressure above target (SBP ≥ 130)? | yes | ALL of: ✓ Any thoracic aortic dilation: yes; ✓ Systolic blood pressure 155 mmHg (needs >= 130) |
| Specialist aortic follow-up needed? | yes | ANY of: ✗ Root or ascending aneurysm (≥ 45 mm): no; ✗ Risk factor for heritable aortic disease: no; ✗ Bicuspid valve with a dilated aorta: no; ✓ Blood pressure above target (SBP ≥ 130): yes |
| Use the specialist-referral pathway in this demo? | no | ALL of: ✗ Aneurysm before age 60: no; ✗ Prior echocardiogram documents a bicuspid aortic valve: not found |
