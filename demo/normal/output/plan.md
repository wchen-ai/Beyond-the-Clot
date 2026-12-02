# Follow-up plan: normal

**Draft for clinician review, not an order.** Simplified demonstration tree. Thresholds, bindings and guideline links are a draft for clinician review, not clinical advice.

- Patient: Maren Lindqvist, Female, age 32.5 (fictitious scenario)
- Study: CT Angiogram Chest, PE Protocol, 2018-08-20T17:58
- Tree: Incidental thoracic aortic finding: demo tree (demo-1.1)
- EHR: 10 of 11 rows are before the CT

## Summary

No thoracic aortic dilation (aortic root 23.8 mm, ascending aorta 22.6 mm, aortic arch 19.3 mm, descending aorta 16.2 mm). No aortic follow-up suggested.

## Suggested orders and referrals

None.

## Not suggested

- Order transthoracic echocardiogram: Root or ascending aorta dilated (≥ 40 mm): no
- Order ECG-gated CT angiography of the thoracic aorta: Root or ascending aneurysm (≥ 45 mm): no
- Order 12-lead ECG: Any thoracic aortic dilation: no; Hypertension: not found; 12-lead ECG in the last 12 months: yes
- Order follow-up aortic imaging in 6 to 12 months: Is the finding new: no
- Refer to cardiology (aortic clinic): Specialist aortic follow-up needed: no
- Refer to medical genetics: Root or ascending aneurysm (≥ 45 mm): no; Risk factor for heritable aortic disease: no

## Stage 1: measurement

| Node | Value |
|---|---|
| Aortic root diameter | 23.8 mm |
| Ascending aorta diameter | 22.6 mm |
| Aortic arch diameter | 19.3 mm |
| Descending aorta diameter | 16.2 mm |

## Stage 2: EHR retrieval

| Node | Value |
|---|---|
| Age at the CT | 32.5 y |
| Hypertension | not found |
| Systolic blood pressure | 118 mmHg (2018-08-20, LOINC/8480-6) |
| Bicuspid aortic valve | not found |
| Family history of aortic disease | not found |
| Marfan or Ehlers-Danlos syndrome | not found |
| Aortic aneurysm already diagnosed | not found |
| Echocardiogram in the last 12 months | not found |
| Prior echocardiogram documents a bicuspid aortic valve | not found |
| Aortic CTA or MRA in the last 12 months | not found |
| 12-lead ECG in the last 12 months | yes (2018-08-20, CPT4/93000) |
| Cardiology visit in the last 12 months | not found |

## Stage 3: reasoning

| Question | Answer | Conditions |
|---|---|---|
| Root or ascending aorta dilated (≥ 40 mm)? | no | ANY of: ✗ Aortic root diameter 23.8 mm (needs >= 40); ✗ Ascending aorta diameter 22.6 mm (needs >= 40) |
| Root or ascending aneurysm (≥ 45 mm)? | no | ANY of: ✗ Aortic root diameter 23.8 mm (needs >= 45); ✗ Ascending aorta diameter 22.6 mm (needs >= 45) |
| Arch or descending aorta dilated (≥ 35 mm)? | no | ANY of: ✗ Aortic arch diameter 19.3 mm (needs >= 35); ✗ Descending aorta diameter 16.2 mm (needs >= 35) |
| Any thoracic aortic dilation? | no | ANY of: ✗ Root or ascending aorta dilated (≥ 40 mm): no; ✗ Arch or descending aorta dilated (≥ 35 mm): no |
| Is the finding new? | no | ALL of: ✗ Any thoracic aortic dilation: no; ✓ Aortic aneurysm already diagnosed: not found |
| Aneurysm before age 60? | no | ALL of: ✗ Root or ascending aneurysm (≥ 45 mm): no; ✓ Age at the CT 32.5 y (needs < 60) |
| Risk factor for heritable aortic disease? | no | ANY of: ✗ Aneurysm before age 60: no; ✗ Family history of aortic disease: not found; ✗ Marfan or Ehlers-Danlos syndrome: not found |
| Bicuspid valve with a dilated aorta? | no | ALL of: ✗ Bicuspid aortic valve: not found; ✗ Root or ascending aorta dilated (≥ 40 mm): no |
| Blood pressure above target (SBP ≥ 130)? | no | ALL of: ✗ Any thoracic aortic dilation: no; ✗ Systolic blood pressure 118 mmHg (needs >= 130) |
| Specialist aortic follow-up needed? | no | ANY of: ✗ Root or ascending aneurysm (≥ 45 mm): no; ✗ Risk factor for heritable aortic disease: no; ✗ Bicuspid valve with a dilated aorta: no; ✗ Blood pressure above target (SBP ≥ 130): no |
| Use the specialist-referral pathway in this demo? | no | ALL of: ✗ Aneurysm before age 60: no; ✗ Prior echocardiogram documents a bicuspid aortic valve: not found |
