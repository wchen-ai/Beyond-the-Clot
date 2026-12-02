# Pixels to Plan

From a chest CT to a follow-up plan for an incidental thoracic aortic finding, in four stages:

| Stage | What happens | In this repo |
|---|---|---|
| 1. Measurement | The aorta is segmented on the CT and its diameter is measured in four regions: root, ascending, arch, descending. | `src/pixels_to_plan/imaging/` |
| 2. EHR retrieval | The record before the CT is searched for the few facts the finding needs: age, blood pressure, bicuspid valve, prior echo, and so on. | `src/pixels_to_plan/ehr.py`, `tree.py` |
| 3. Reasoning | Questions are answered from Stage 1 and 2: is the aorta dilated, is the finding new, is specialist follow-up needed? | `tree.py` (tree-based), `llm.py` (LLM-based) |
| 4. Action | Orders and referrals are suggested, each with its reason and guideline quote: echocardiogram, ECG-gated CTA, ECG, follow-up imaging, cardiology, genetics. | `plan.py` |

The output is a **draft for clinician review**. Nothing is ordered.

This is the RSNA hackathon version: a small, readable tree (4 + 12 + 11 + 6 nodes) and three scenario cases
(normal, dilation, aneurysm). It is a demonstration, not a clinical product.

## Live demo

**https://wchen-ai.github.io/Pixels-to-Plan/** (the `docs/` folder, served by GitHub Pages)

| Page | What it shows |
|---|---|
| [Chart demo](docs/index.html) | An EHR-style chart. Pick a patient, press **Read CT**: the aorta is segmented, the four diameters appear, the record is checked, and a suggestion pops up that can be sent to the report impression. **Send to report** opens the case report and animates the draft. **Simulate follow-up** plays the aneurysm case from specialist referral through completed follow-up. |
| [Stage 1 to 4](docs/pipeline.html) | The same case as a tree: every node, its value, and the conditions that link the nodes. Click a node for its source, rule and guideline. Change any Stage 1 or 2 value (what-if) and the plan changes at once. Switch between **tree-based** and **LLM-based** reasoning. |
| [Tree editor](docs/editor.html) | Add, change or remove nodes in any stage and edit the conditions between them, or start from an empty tree. The edited tree is saved in the browser and runs in the Stage 1 to 4 page. Export gives the same JSON the Python code reads. |

LLM-based reasoning has two buttons:

- **Simulate API output** shows a recorded model response for the dilation and normal cases (Claude Opus 5.5, `demo/<case>/output/llm_plan.json`).
- **Run with my API key** calls Anthropic or OpenAI straight from your browser. The key stays in the page's memory,
  is sent only to the provider, and is gone when you reload.

The site is static: no server and no build step. To look at it locally, open `docs/index.html` in a browser, or run
`python -m http.server --directory docs` and go to http://localhost:8000.

## Run the code

```bash
pip install -e .                 # measurement and tree-based reasoning
p2p check-tree                   # validate knowledge/tree.json
p2p demo                         # the three demo cases: measure, then plan (about 1.5 min per case)
p2p demo --skip-measure          # reuse the stored measurements: plans only (instant)
```

Each case gets `output/plan.json` and `output/plan.md`. For the aneurysm case the summary reads:

> Aortic root aneurysm (45.8 mm). Relevant history: age 38, systolic BP 165 mmHg, bicuspid aortic valve on prior echocardiogram.
> Consider cardiology referral and genetics referral.

| Case | Measured (root / ascending / arch / descending, mm) | Suggested |
|---|---|---|
| `aneurysm` | 45.8 / 32.4 / 29.8 / 28.5 | cardiology and medical genetics referrals |
| `dilation` | 40.8 / 43.4 / 34.0 / 31.9 | echocardiogram, ECG, follow-up imaging, cardiology |
| `normal` | 23.8 / 22.6 / 19.3 / 16.2 | nothing |

One case, your own tree, or the LLM:

```bash
p2p plan demo/aneurysm                        # tree-based
p2p plan demo/aneurysm --tree my_tree.json    # a tree exported from the editor
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=...                  # or OPENAI_API_KEY; keys are read from the environment only
p2p llm-plan demo/aneurysm                    # LLM-based: writes output/llm_plan.json, compared node by node with the tree
p2p llm-plan demo/aneurysm --model gpt-6.2-sol
```

From a CT of your own (a GPU is recommended for the segmentation):

```bash
pip install -e ".[imaging]"
p2p dicom2nifti <dicom_series_dir> case/ct.nii.gz      # skip if you already have NIfTI
p2p segment case/ct.nii.gz case/segmentation.nii.gz    # TotalSegmentator 2.11.0, task total
p2p measure case/segmentation.nii.gz case/output       # four diameters and their classes
# add case/case.json (the CT time) and case/ehr.csv, then:
p2p plan case
```

Rebuild the live demo's data after changing the tree or a case:

```bash
pip install -e ".[web]"
p2p export-web                   # writes docs/data/: tree, cases, CT slices, 3D models, recorded LLM outputs
```

Tests: `python -m pytest` (or `python -m unittest discover tests`).

## The tree is data, the reader is code

`knowledge/tree.json` holds every node and every rule. The code that reads it has no clinical content:
`src/pixels_to_plan/tree.py` in Python and `docs/assets/engine.js` in the browser are the same reader, and they are
checked against each other. To change what the pipeline does, edit the tree.

```json
{ "id": "S2.prior_tte", "stage": 2, "label": "Echocardiogram in the last 12 months", "type": "boolean",
  "source": { "kind": "ehr", "codes": ["CPT4/93306", "CPT4/93307", "CPT4/93308"], "lookback_days": 365 } }

{ "id": "S4.order_tte", "stage": 4, "label": "Order transthoracic echocardiogram", "type": "action", "kind": "order",
  "rule": { "mode": "all", "conditions": [ { "node": "S3.root_asc_dilated", "op": "yes" },
                                           { "node": "S2.prior_tte", "op": "no" },
                                           { "node": "S3.specialist_handoff", "op": "no" } ] },
  "guideline": [ { "section": "6.4.3.1", "cor": "1", "loe": "C-LD", "text": "In patients with a dilated thoracic aorta, a TTE is recommended ..." } ] }
```

- A Stage 1 node is a measured region. A Stage 2 node is a list of codes and a lookback window, or the age.
- A Stage 3 or 4 node has a rule: `all` or `any` of its conditions. A condition names an earlier node and an
  operator: `yes`, `no`, `>=`, `>`, `<=`, `<`, `=`. Each condition is one line in the picture.
- Only the record **before** the CT is used. `no` means "not found in the record".
- A Stage 4 node is an order or a referral. Looking up a prior study is a Stage 2 node, not an action.

`PIPELINE.md` describes each stage in detail, and `DATA.md` the demo cases and sources.

## Repository layout

```
knowledge/tree.json        the tree: nodes, rules, guideline quotes
src/pixels_to_plan/
  imaging/                 Stage 1: DICOM to NIfTI, TotalSegmentator, centerline, four-region diameters
  ehr.py, case.py          the EHR export and the case folder
  tree.py                  the tree reader: retrieve (Stage 2), evaluate (Stage 3 and 4), summarize
  plan.py                  plan.json and plan.md
  llm.py                   LLM-based reasoning over the same tree (Anthropic or OpenAI), compared with the tree
  web.py                   exports the live demo's data
  cli.py                   the p2p command
demo/<case>/               case.json, ehr.csv, segmentation.nii.gz, output/
docs/                      the live demo (static site): index.html, pipeline.html, editor.html, assets/, data/
tests/
```

## Data

The demo uses three de-identified CT pulmonary angiograms from Stanford AIMI's INSPECT dataset. For each scan,
the viewer shows 36 downsampled axial slices, an aortic segmentation overlay, a 3D model and diameter measurements.
We created the names, dates, medical record numbers and EHR histories for the three fictional scenarios. [Data details](DATA.md)

## Limits

- The CTs are not ECG-gated, so root and ascending diameters are approximate. The tree asks for a gated study when
  it matters.
- The tree is a simplified draft: its thresholds, code lists and guideline links have not been clinically validated.
- Guideline text is quoted from the 2022 ACC/AHA Guideline for the Diagnosis and Management of Aortic Disease
  (Isselbacher EM et al., Circulation 2022;146:e334-e482).
- Not a medical device. Not for clinical use.

## License

MIT for the code and the tree (see `LICENSE`). Third-party data and text keep their own terms (see `DATA.md`).
