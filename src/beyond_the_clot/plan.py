"""One case folder -> the plan (plan.json) and a readable report (plan.md).

The case folder is described in case.py.
"""
import json
from pathlib import Path

from . import ehr, tree as T
from .case import load_case


def build_plan(tree, meta, regions, events, overrides=None):
    ct_time = meta["study"]["datetime"]
    r = T.run(tree, regions, events, ct_time, overrides)
    values, results, summary = r["values"], r["results"], r["summary"]
    ids = {n["id"]: n for n in tree["nodes"]}

    def inputs(stage):
        return [{"id": n["id"], "label": n["label"], "unit": n.get("unit"), **values[n["id"]]}
                for n in T.nodes_of(tree, stage)]

    def decided(stage):
        out = []
        for n in T.nodes_of(tree, stage):
            res = results[n["id"]]
            item = {"id": n["id"], "label": n["label"], "value": res["value"], "mode": res["mode"],
                    "conditions": [{**c, "text": ("Either site · " if c.get("alternative") else "") + T.condition_text(tree, c)} for c in res["conditions"]]}
            if stage == 4:
                has_site = any(c.get("alternative") and c["met"] for c in item["conditions"])
                item.update(kind=n.get("kind"), guideline=n.get("guideline", []), note=n.get("note"),
                            because=[c["text"] for c in item["conditions"] if c["met"]],
                            missing=[c["text"] for c in item["conditions"] if not c["met"] and not (has_site and c.get("alternative"))])
            out.append(item)
        return out

    demo = ehr.demographics(events, ct_time)
    return {"case_id": meta["case_id"], "patient": {**meta.get("patient", {}), "sex": demo["sex"], "age": demo["age"]},
            "study": meta["study"], "tree": {"name": tree["name"], "version": tree["version"]},
            "ehr_rows": len(events), "ehr_rows_before_ct": sum(e["t"] < ehr.parse_time(ct_time) for e in events),
            "stage_1": inputs(1), "stage_2": inputs(2), "stage_3": decided(3), "stage_4": decided(4),
            "summary": summary,
            "suggested_actions": [{"id": a, "label": ids[a]["label"], "kind": ids[a].get("kind")}
                                  for a in summary["actions"]],
            "disclaimer": tree.get("disclaimer", "Draft for clinician review.")}


def _value(x):
    if not x["found"]:
        e = x.get("earlier")
        return "not found" + (f" (last {e['time'][:10]}, outside the window)" if e else "")
    v = "yes" if x["value"] is True else T.fmt_number(x["value"]) + (f" {x['unit']}" if x.get("unit") else "")
    e = x.get("evidence")
    return v + (f" ({e['time'][:10]}, {e['code']})" if e else "") + (" [what-if]" if x.get("what_if") else "")


def to_markdown(plan):
    p = plan
    who = p["patient"]
    L = [f"# Follow-up plan: {p['case_id']}", "",
         f"**Draft for clinician review, not an order.** {p['disclaimer']}", "",
         f"- Patient: {who.get('name', 'not named')}, {who.get('sex') or 'sex not recorded'}, age {who.get('age')}"
         + (" (fictitious scenario)" if who.get("fictitious") else ""),
         f"- Study: {p['study'].get('description', 'CT')}, {p['study']['datetime']}",
         f"- Tree: {p['tree']['name']} ({p['tree']['version']})",
         f"- EHR: {p['ehr_rows_before_ct']} of {p['ehr_rows']} rows are before the CT", "",
         "## Summary", "", " ".join(p["summary"]["sentence"]), ""]
    for a in p["stage_4"]:
        if a["kind"] == "result" and a["value"]:
            L += [f"**Result: {a['label']}.**", ""]
    L += ["## Suggested follow-up", ""]
    followup = [a for a in p["stage_4"] if a["kind"] not in ("routing", "result")]
    fired = [a for a in followup if a["value"]]
    if not fired:
        L.append("None.")
    for a in fired:
        L.append(f"### {a['label']} ({a['kind']})")
        L.append("")
        L += [f"- Because: {b}" for b in a["because"]]
        for g in a["guideline"]:
            L.append(f"- Guideline §{g['section']}, COR {g['cor']}, LOE {g['loe']}: \"{g['text']}\"")
        if a.get("note"):
            L.append(f"- Note: {a['note']}")
        L.append("")
    L += ["", "## Not suggested", ""]
    rest = [a for a in followup if not a["value"]]
    for a in rest:
        reason = a["note"] if a["mode"] == "manual" else "; ".join(a["missing"])
        L.append(f"- {a['label']}: {reason or 'no rule'}")
    if not rest:
        L.append("None.")
    for a in p["stage_4"]:
        if a["kind"] == "routing":
            L += ["", "## Specialist routing", "", f"{a['label']}: {'yes' if a['value'] else 'no'}"]
    L += ["", "## Stage 1: measurement", "", "| Node | Value |", "|---|---|"]
    L += [f"| {x['label']} | {_value(x)} |" for x in p["stage_1"]]
    L += ["", "## Stage 2: EHR retrieval", "", "| Node | Value |", "|---|---|"]
    L += [f"| {x['label']} | {_value(x)} |" for x in p["stage_2"]]
    L += ["", "## Stage 3: reasoning", "", "| Question | Answer | Conditions |", "|---|---|---|"]
    for q in p["stage_3"]:
        conds = "; ".join(("✓ " if c["met"] else "✗ ") + c["text"] for c in q["conditions"])
        L.append(f"| {q['label']} | {'yes' if q['value'] else 'no'} | {q['mode'].upper()} (either site where indicated): {conds} |")
    return "\n".join(L) + "\n"


def plan_case(case_dir, tree, overrides=None):
    case_dir = Path(case_dir)
    meta, regions, events = load_case(case_dir)
    plan = build_plan(tree, meta, regions, events, overrides)
    out = case_dir / "output"
    out.mkdir(exist_ok=True)
    (out / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "plan.md").write_text(to_markdown(plan), encoding="utf-8")
    return plan
