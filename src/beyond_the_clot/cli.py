"""Command line: p2p <command> (or python -m beyond_the_clot <command>).

  dicom2nifti   DICOM series folder -> CT NIfTI
  segment       CT NIfTI -> TotalSegmentator multilabel segmentation
  measure       segmentation -> measurements.csv, measurement.json, aorta_4regions_seg.nii.gz
  plan          one case folder -> output/plan.json, plan.md (tree-based reasoning)
  llm-plan      one case folder -> output/llm_plan.json (LLM-based reasoning; keys from the environment)
  demo          measure + plan for every case in demo/
  check-tree    validate a tree file and print its nodes
  export-web    write the live demo's data (docs/data/) from the tree and the demo cases
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from . import paths


def _case_dirs(root):
    return sorted(p.parent for p in Path(root).glob("*/case.json"))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="p2p", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("dicom2nifti", help="DICOM series -> CT NIfTI")
    s.add_argument("dicom_dir", type=Path)
    s.add_argument("out", type=Path)

    s = sub.add_parser("segment", help="CT -> TotalSegmentator segmentation")
    s.add_argument("ct", type=Path)
    s.add_argument("out", type=Path)
    s.add_argument("--device", default="gpu:0")

    s = sub.add_parser("measure", help="segmentation -> four-region diameters")
    s.add_argument("seg", type=Path)
    s.add_argument("out_dir", type=Path)
    s.add_argument("--image-id")

    for name, text in (("plan", "one case folder -> plan"), ("llm-plan", "one case folder -> LLM reasoning")):
        s = sub.add_parser(name, help=text)
        s.add_argument("case_dir", type=Path)
        s.add_argument("--tree", type=Path, default=paths.TREE)
        if name == "llm-plan":
            s.add_argument("--model", default="claude-opus-5-5")

    s = sub.add_parser("demo", help="measure + plan for the demo cases")
    s.add_argument("--root", type=Path, default=paths.DEMO)
    s.add_argument("--tree", type=Path, default=paths.TREE)
    s.add_argument("--skip-measure", action="store_true", help="reuse output/measurements.csv")

    s = sub.add_parser("check-tree", help="validate a tree file")
    s.add_argument("tree", type=Path, nargs="?", default=paths.TREE)

    s = sub.add_parser("export-web", help="tree + demo cases -> docs/data for the live demo")
    s.add_argument("--root", type=Path, default=paths.DEMO)
    s.add_argument("--tree", type=Path, default=paths.TREE)
    s.add_argument("--site", type=Path, default=paths.SITE)
    s.add_argument("--no-images", action="store_true", help="keep the existing CT slices and 3D models")

    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose or a.cmd in ("demo", "measure", "export-web") else logging.WARNING,
                        format="%(message)s")

    if a.cmd == "dicom2nifti":
        from .imaging.dicom import dicom_to_nifti
        dicom_to_nifti(a.dicom_dir, a.out)
    elif a.cmd == "segment":
        from .imaging.segment import totalsegmentator
        totalsegmentator(a.ct, a.out, a.device)
    elif a.cmd == "measure":
        from .imaging.measure import measure_case
        r = measure_case(a.seg, a.out_dir, a.image_id)
        print(json.dumps({x["region"]: [x["diameter_mm"], x["class"]] for x in r["regions"]}), r["study_class"])
    elif a.cmd == "plan":
        from .plan import plan_case
        from .tree import load_tree
        p = plan_case(a.case_dir, load_tree(a.tree))
        print(f"{p['case_id']}: {p['summary']['study_class']}; " + " ".join(p["summary"]["sentence"]))
    elif a.cmd == "llm-plan":
        from . import llm, tree as T
        from .case import load_case
        tree = T.load_tree(a.tree)
        meta, regions, events = load_case(a.case_dir)
        r = T.run(tree, regions, events, meta["study"]["datetime"])
        rec = {"case_id": meta["case_id"], **llm.reason(tree, meta["study"], r["values"], r["results"], a.model)}
        out = Path(a.case_dir) / "output" / "llm_plan.json"
        out.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        agree = rec.get("agreement") or {}
        print(f"{meta['case_id']} {a.model}: {rec['status']}, agrees with the tree on "
              f"{sum(x['agree'] for x in agree.values())}/{len(agree)} nodes -> {out}")
    elif a.cmd == "demo":
        from .plan import plan_case
        from .tree import load_tree
        tree = load_tree(a.tree)
        dirs = _case_dirs(a.root)
        if not dirs:
            sys.exit(f"no case folders (with case.json) under {a.root}")
        for d in dirs:
            if not a.skip_measure or not (d / "output" / "measurements.csv").exists():
                from .imaging.measure import measure_case     # needs numpy, scipy, scikit-image, nibabel
                measure_case(d / "segmentation.nii.gz", d / "output", d.name)
            p = plan_case(d, tree)
            selected = [n["label"] for n in p["stage_4"] if n["kind"] == "result" and n["value"]]
            followup = [a["id"] for a in p["suggested_actions"]]
            details = selected + [f"{len(followup)} follow-up actions" + (": " + ", ".join(followup) if followup else "")]
            print(f"{d.name}: {p['summary']['study_class']}; " + "; ".join(details))
    elif a.cmd == "check-tree":
        from .tree import nodes_of, validate
        tree = json.loads(a.tree.read_text(encoding="utf-8"))
        problems = validate(tree)
        for st in (1, 2, 3, 4):
            print(f"Stage {st}: {len(nodes_of(tree, st))} nodes")
        print("\n".join(problems) if problems else "tree is valid")
        sys.exit(1 if problems else 0)
    elif a.cmd == "export-web":
        from .web import export
        export(a.root, a.tree, a.site, images=not a.no_images)


if __name__ == "__main__":
    main()
