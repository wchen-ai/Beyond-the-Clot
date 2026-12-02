# Follow-up plan: normal

**Draft for clinician review, not an order.** Simplified demonstration tree. Thresholds, bindings and guideline links are a draft for clinician review, not clinical advice.

- Patient: Patient B, Female, age 32.5 (fictitious scenario)
- Study: CT Angiogram Chest, PE Protocol, 2018-08-20T17:58
- Tree: Incidental thoracic aortic finding: demo tree (demo-1.3)
- EHR: 10 of 11 rows are before the CT

## Summary

No thoracic aortic dilation (aortic root 23.8 mm, ascending aorta 22.6 mm, aortic arch 19.3 mm, descending aorta 16.2 mm). No aortic follow-up suggested.

**Result: No flag.**

## Suggested follow-up

None.

## Not suggested

- Request echocardiography to assess the aortic valve: Root or ascending aorta dilated (≥ 40 mm): no
- Consider ECG-gated thoracic CTA now if the diameter is uncertain: Motion on the non-gated PE study can make the root diameter uncertain. The reviewing clinician can request immediate gated confirmation if the measurement would change management.
- Order 12-lead ECG: Hypertension: not found; 12-lead ECG in the last 12 months: yes; Either site · Root or ascending aorta dilated (≥ 40 mm): no; Either site · Arch or descending aorta dilated (≥ 35 mm): no
- Order follow-up aortic imaging in 6 to 12 months: Is the finding new: no
- Refer to cardiology (aortic clinic): Arrange specialist aortic follow-up: no
- Refer to medical genetics: Root or ascending aneurysm (≥ 45 mm): no; Risk factor for heritable aortic disease: no
- Consider blood pressure management: Blood pressure above target (SBP ≥ 130): no
- Consider head imaging (intracranial arteries): Root or ascending aneurysm (≥ 45 mm): no; Documented family history of aortic aneurysm: not found
- Consider neck imaging (cervical arteries): Root or ascending aneurysm (≥ 45 mm): no; Documented family history of aortic aneurysm: not found
- Consider abdominal imaging (abdominal aorta): Root or ascending aneurysm (≥ 45 mm): no; Documented family history of aortic aneurysm: not found

## Specialist routing

Arrange specialist aortic follow-up: no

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
| Documented family history of aortic aneurysm | not found |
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
| Root or ascending aorta dilated (≥ 40 mm)? | no | ANY (either site where indicated): ✗ Aortic root diameter 23.8 mm (needs >= 40); ✗ Ascending aorta diameter 22.6 mm (needs >= 40) |
| Root or ascending aneurysm (≥ 45 mm)? | no | ANY (either site where indicated): ✗ Aortic root diameter 23.8 mm (needs >= 45); ✗ Ascending aorta diameter 22.6 mm (needs >= 45) |
| Arch or descending aorta dilated (≥ 35 mm)? | no | ANY (either site where indicated): ✗ Aortic arch diameter 19.3 mm (needs >= 35); ✗ Descending aorta diameter 16.2 mm (needs >= 35) |
| Is the finding new? | no | ALL (either site where indicated): ✓ Aortic aneurysm already diagnosed: not found; ✗ Either site · Root or ascending aorta dilated (≥ 40 mm): no; ✗ Either site · Arch or descending aorta dilated (≥ 35 mm): no |
| Aneurysm before age 60? | no | ALL (either site where indicated): ✗ Root or ascending aneurysm (≥ 45 mm): no; ✓ Age at the CT 32.5 y (needs < 60) |
| Risk factor for heritable aortic disease? | no | ANY (either site where indicated): ✗ Aneurysm before age 60: no; ✗ Documented family history of aortic aneurysm: not found; ✗ Marfan or Ehlers-Danlos syndrome: not found |
| Bicuspid valve with a dilated aorta? | no | ALL (either site where indicated): ✗ Bicuspid aortic valve: not found; ✗ Root or ascending aorta dilated (≥ 40 mm): no |
| Blood pressure above target (SBP ≥ 130)? | no | ALL (either site where indicated): ✗ Systolic blood pressure 118 mmHg (needs >= 130); ✗ Either site · Root or ascending aorta dilated (≥ 40 mm): no; ✗ Either site · Arch or descending aorta dilated (≥ 35 mm): no |
| No abnormality | yes | ALL (either site where indicated): ✓ Aortic root diameter 23.8 mm (needs > 0); ✓ Ascending aorta diameter 22.6 mm (needs > 0); ✓ Aortic arch diameter 19.3 mm (needs > 0); ✓ Descending aorta diameter 16.2 mm (needs > 0); ✓ Root or ascending aorta dilated (≥ 40 mm): no; ✓ Arch or descending aorta dilated (≥ 35 mm): no |
