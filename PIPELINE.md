# The pipeline, stage by stage

```
CT (DICOM or NIfTI)
  └─ Stage 1  measurement      imaging/      four diameters and their classes
EHR export (ehr.csv)
  └─ Stage 2  EHR retrieval    tree.retrieve  one value per Stage 2 node, with the row it came from
  └─ Stage 3  reasoning        tree.evaluate  yes or no for every question          (or llm.reason)
  └─ Stage 4  action           tree.evaluate  suggested or not for every action     (or llm.reason)
                               plan.py        plan.json, plan.md, the report sentence
```

Everything clinical is in `knowledge/tree.json`. The stages below describe what the reader does with it.

## Stage 1: measurement

Input: a CT of the chest. Output: `output/measurements.csv`, one row per region.

1. **Segmentation.** TotalSegmentator 2.11.0, task `total`, multilabel output, no fine-tuning and no post-processing
   (`scripts/run_totalsegmentator.sh`, or `p2p segment`). Labels used: 52 aorta, 54 brachiocephalic trunk, 56 left
   subclavian artery, 58 left common carotid artery.
2. **Centerline.** The aorta mask is skeletonized and a smooth centerline is fitted from the root to the distal end.
   The three supra-aortic branches get their own centerlines, and their territories are removed so that
   cross-sections do not cut through a branch origin.
3. **Cross-sections.** The mask is cut perpendicular to the centerline. Each cut gives a long and a short axis.
4. **Four regions** along the centerline: root (sinuses of Valsalva), ascending, arch (from the first to the last
   supra-aortic branch origin), descending.
5. **One diameter per region.**

| Region | Diameter | Dilation from | Aneurysm from |
|---|---|---|---|
| Root (sinuses of Valsalva) | median long axis over a 20 mm window of usable cuts | 40 mm | 45 mm |
| Ascending | largest short axis | 40 mm | 45 mm |
| Arch | largest long axis | 35 mm | 40 mm |
| Descending | largest short axis | 35 mm | 40 mm |

The measurement uses the mask only; it never reads the CT voxels. It takes about 1.5 minutes per case on a CPU.
A CT pulmonary angiogram is not ECG-gated, so root and ascending values are approximate.

In the tree, a Stage 1 node names a region: `"source": {"kind": "measurement", "region": "sinus"}`.

## Stage 2: EHR retrieval

Input: `ehr.csv`, one row per event with the columns `time, code, description, value, unit`. A code is written
`VOCABULARY/code`, for example `ICD10CM/I10` or `LOINC/8480-6`.

A Stage 2 node says which codes to look for and how far back:

```json
{ "id": "S2.sbp", "stage": 2, "label": "Systolic blood pressure", "type": "number", "unit": "mmHg",
  "source": { "kind": "ehr", "codes": ["LOINC/8480-6"], "lookback_days": 30 } }
```

Rules of the reader:

- Only rows **strictly before the CT time** are used. The CT cannot inform its own history.
- Codes match without regard to case. A trailing `*` matches every code with that prefix (`ICD10CM/I71.2*`).
- `lookback_days` limits the window; without it, any time before the CT counts.
- A `boolean` node is *found* when any matching row is in the window. A `number` node takes the latest numeric value
  in the window.
- If nothing is in the window but an older row matches, the node is *not found* and the older row is reported as
  "outside the window".
- `{"kind": "demographic", "field": "age"}` gives the age at the CT from the date of birth.

Every value keeps the row it came from, so the plan can show its evidence.

## Stage 3 and 4: tree-based reasoning

A Stage 3 node is a question and a Stage 4 node is an action. Both have a rule:

```json
"rule": { "mode": "all", "conditions": [ { "node": "S3.root_asc_aneurysm", "op": "yes" },
                                         { "node": "S2.age", "op": "<", "value": 60 } ] }
```

- `all` requires every condition. A separate `any_of` group requires one of its alternatives. `any` requires one condition. A `manual` option remains unselected for clinician review.
- A condition names a node of an earlier stage, or of the same stage, and an operator.
- `yes` is met when the node is found or true. `no` is met when it is not found or false.
- `>=`, `>`, `<=`, `<`, `=` compare a number. A missing number never meets a comparison.
- A rule with no condition is never met.
- The logic is two-valued. "Not found in the record" is treated as no, and the plan says "not found" so that the
  reader can tell it from a documented negative.

`p2p check-tree` rejects unknown node ids, conditions that point at a later stage, unknown operators and cycles.

The report sentence is built from the result: the abnormal regions, the Stage 2 facts that support a suggested action,
and the short names of the suggested actions.

### Design rule for Stage 4

Patient B’s four measured diameters select **No abnormality** in Stage 3. With specialist follow-up inactive, Stage 4 selects **No flag**. The reasoning page shows these two nodes by default and offers the full tree for inspection. The normal result can be sent to the report without creating a follow-up task.

Stage 4 shows surveillance, referrals, specialist routing and management considerations. The routing decision explains who should coordinate care. The report includes the specific referrals and follow-up. The head, neck and abdominal imaging entries are separate specialist-review options for a patient with an aneurysm and documented family history.

## Stage 3 and 4: LLM-based reasoning

`llm.py` gives a model the same inputs and the same tree:

- the Stage 1 and 2 values, with their evidence rows;
- every Stage 3 question and Stage 4 action, with its label, its criterion in words, its note and its guideline quote.

The model must return JSON that matches a schema built from the tree: an answer (`yes`, `no`, `uncertain`) and a reason
for every question; a decision (`recommend`, `not_now`), a priority and a reason for every action; an impression for
the report; and a note for the reviewer. It may only choose among the listed actions.

The output is compared node by node with the tree-based result (`agreement` in `output/llm_plan.json`). Both demo cases include a prepared example marked `source: simulation`. These examples use the original measurements and chart evidence for each case. With edited what-if values, the browser compares the saved example against the recalculated tree. A live API run uses the edited inputs.

API keys are read from the environment (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`). They are never written to a file.
The model id selects the provider: ids that start with `claude` go to Anthropic, the others to OpenAI.

## The live demo

`p2p export-web` writes `docs/data/` from the tree and the demo cases:

| File | Content |
|---|---|
| `tree.js` | the tree |
| `cases.js` | the two cases: patient label, study, measurements, EHR rows |
| `llm_sim.js` | saved case responses for the "Simulate API output" button, with their source and tree version |
| `<case>/ct.jpg`, `ovl.png` | 36 axial slices, 384 px, with the four-region mask as an overlay |
| `<case>/mesh.js` | the 3D surface of the four regions and the branches, the centerline and the measurement rings |

The pages load these as scripts, so the site works from a file, from GitHub Pages or from any static host.
`docs/assets/engine.js` is the tree reader in JavaScript. It gives the same values, results, wording and LLM prompt as
the Python reader. Both read the published decision tree.
