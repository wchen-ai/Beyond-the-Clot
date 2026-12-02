"""The tree reader: load a decision tree (knowledge/tree.json) and reason over it for one patient.

The tree file holds every node and rule; this module holds no clinical content. A tree has four stages:

  1 Measurement    numbers measured on the CT              source: {"kind": "measurement", "region": ...}
  2 EHR retrieval  facts found in the record before the CT source: {"kind": "ehr", "codes": [...], "lookback_days": N|null}
                                                                   {"kind": "demographic", "field": "age"}
  3 Reasoning      questions answered by a rule            rule:   {"mode": "all"|"any", "conditions": [...]}
  4 Action         orders and referrals to suggest         rule:   same

A condition is {"node": <id>, "op": <op>, "value": <number>}. Operators:
  yes   the node is true / found          no   the node is false / not found
  >= > <= < =   compare a number (a missing number never meets a comparison)
The edges of the tree are the conditions: a node depends on every node its rule names.

docs/assets/engine.js is the same reader in JavaScript, for the live demo.
"""
import json
from datetime import timedelta

from . import ehr

OPS = (">=", ">", "<=", "<", "=", "yes", "no")
REGION_NAME = {"sinus": "aortic root", "ascending": "ascending aorta", "arch": "aortic arch",
               "descending": "descending aorta"}
THRESHOLDS_MM = {"sinus": (40, 45), "ascending": (40, 45), "arch": (35, 40), "descending": (35, 40)}


def load_tree(path):
    with open(path, encoding="utf-8") as f:
        tree = json.load(f)
    problems = validate(tree)
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    return tree


def nodes_of(tree, *stages):
    return [n for n in tree["nodes"] if n["stage"] in stages]


def conditions(rule):
    """Required predicates followed by the optional group of alternative predicates."""
    return rule.get("conditions", []) + rule.get("any_of", [])


def validate(tree):
    """Problems that stop a tree from being evaluated (empty list = usable)."""
    out, ids = [], {}
    for n in tree.get("nodes", []):
        if not n.get("id"):
            out.append("a node has no id")
        elif n["id"] in ids:
            out.append(f"duplicate id {n['id']}")
        ids[n.get("id")] = n
        if n.get("stage") not in (1, 2, 3, 4):
            out.append(f"{n.get('id')}: stage must be 1 to 4")
    for n in tree.get("nodes", []):
        rule = n.get("rule") or {}
        if rule.get("mode", "all") not in ("any", "all", "manual"):
            out.append(f"{n['id']}: unknown rule mode")
        for c in conditions(rule):
            ref = ids.get(c.get("node"))
            if ref is None:
                out.append(f"{n['id']}: condition names unknown node {c.get('node')}")
            elif ref["stage"] > n["stage"]:
                out.append(f"{n['id']}: condition names a later stage ({ref['id']})")
            if c.get("op") not in OPS:
                out.append(f"{n['id']}: unknown operator {c.get('op')}")
            elif c["op"] not in ("yes", "no") and not isinstance(c.get("value"), (int, float)):
                out.append(f"{n['id']}: {c['op']} needs a number")
    state = {}

    def visit(i, path):
        if state.get(i) == 2 or i not in ids:
            return
        if state.get(i) == 1:
            out.append("cycle: " + " -> ".join(path + [i]))
            return
        state[i] = 1
        for c in conditions(ids[i].get("rule") or {}):
            visit(c.get("node"), path + [i])
        state[i] = 2

    for i in list(ids):
        visit(i, [])
    return out


# ----------------------------------------------------------------------------- Stage 1 and 2: values

def _match(code, patterns):
    code = code.upper()
    for p in patterns or []:
        p = p.upper()
        if (p.endswith("*") and code.startswith(p[:-1])) or code == p:
            return True
    return False


def retrieve(tree, measurements, events, ct_time, overrides=None):
    """Value of every Stage 1 and Stage 2 node for one patient.

    measurements  {region: {"diameter_mm": float, "class": str}}   (imaging.measure.read_measurements)
    events        ehr.load_events(...)
    ct_time       the CT time; only events strictly before it are used
    overrides     {node id: number | True | False | None} to try a what-if value
    -> {node id: {"value", "found", "evidence", "earlier", "what_if"}}
    """
    ct = ehr.parse_time(ct_time)
    demo = ehr.demographics(events, ct_time)
    values = {}
    for n in nodes_of(tree, 1, 2):
        src = n.get("source") or {}
        number = n.get("type") == "number"
        v = {"value": None if number else False, "found": False, "evidence": None, "earlier": None, "what_if": False}
        if src.get("kind") == "measurement":
            m = (measurements or {}).get(src.get("region")) or {}
            if m.get("diameter_mm") is not None:
                v.update(value=m["diameter_mm"], found=True)
        elif src.get("kind") == "demographic":
            x = demo.get(src.get("field"))
            if x is not None:
                v.update(value=x, found=True)
        elif src.get("kind") == "ehr":
            rows = [e for e in events if e["t"] < ct and _match(e["code"], src.get("codes"))]
            if number:
                rows = [e for e in rows if e["number"] is not None]
            lb = src.get("lookback_days")
            inside = rows if lb is None else [e for e in rows if e["t"] >= ct - timedelta(days=lb)]
            if inside:
                v.update(value=inside[-1]["number"] if number else True, found=True, evidence=ehr.public(inside[-1]))
            elif rows:
                v["earlier"] = ehr.public(rows[-1])          # a match exists, but before the lookback window
        if overrides and n["id"] in overrides:
            o = overrides[n["id"]]
            found = o is not None and o is not False
            v.update(value=(o if found else None) if number else found, found=found, what_if=True)
        values[n["id"]] = v
    return values


# ----------------------------------------------------------------------------- Stage 3 and 4: rules

def _condition(c, actual, found):
    op = c["op"]
    if op in ("yes", "no"):
        yes = bool(found) and actual is not False
        return yes if op == "yes" else not yes
    if not found or isinstance(actual, bool) or not isinstance(actual, (int, float)):
        return False
    t = c["value"]
    return {">=": actual >= t, ">": actual > t, "<=": actual <= t, "<": actual < t, "=": actual == t}[op]


def evaluate(tree, values):
    """Answer every Stage 3 question and decide every Stage 4 action.
    -> {node id: {"value": bool, "mode": str, "conditions": [{"node", "op", "value", "actual", "met"}]}}"""
    ids = {n["id"]: n for n in tree["nodes"]}
    results, busy = {}, set()

    def solve(i):
        if i in results:
            return results[i]
        n = ids[i]
        rule = n.get("rule") or {}
        conds = []
        busy.add(i)
        for c in conditions(rule):
            ref = ids.get(c.get("node"))
            if ref is None or c["node"] in busy:              # unknown node or cycle: never met
                actual, found = None, False
            elif ref["stage"] >= 3:
                actual = solve(ref["id"])["value"]
                found = True
            else:
                v = values.get(ref["id"]) or {}
                actual, found = v.get("value"), v.get("found", False)
            conds.append({"node": c.get("node"), "op": c["op"], "value": c.get("value"), "actual": actual,
                          "met": _condition(c, actual, found)})
        busy.discard(i)
        split = len(rule.get("conditions", []))
        alternatives = conds[split:]
        met = [c["met"] for c in conds[:split]]
        if alternatives:
            met.append(any(c["met"] for c in alternatives))
            for c in alternatives:
                c["alternative"] = True
        mode = rule.get("mode", "all")
        results[i] = {"value": mode != "manual" and bool(met) and (any(met) if mode == "any" else all(met)), "mode": mode,
                      "conditions": conds}
        return results[i]

    for n in nodes_of(tree, 3, 4):
        solve(n["id"])
    return results


# ----------------------------------------------------------------------------- wording

def fmt_number(x):
    return f"{x:.1f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def classify(region, mm):
    dil, aneu = THRESHOLDS_MM[region]
    return "aneurysm" if mm >= aneu else "dilation" if mm >= dil else "normal"


def condition_text(tree, c):
    """The state a condition found, in words ("Hypertension: yes", "Aortic root diameter 45.8 mm (needs >= 40)").
    Whether that state meets the rule is the condition's `met` flag."""
    ids = {n["id"]: n for n in tree["nodes"]}
    ref = ids.get(c["node"])
    name = (ref["label"] if ref else c["node"]).rstrip("?")
    actual = c.get("actual")
    if c["op"] in ("yes", "no"):
        if ref is not None and ref["stage"] >= 3:
            return f"{name}: {'yes' if actual else 'no'}"
        if actual is None or actual is False:
            return f"{name}: not found"
        return f"{name}: yes" if actual is True else f"{name}: found"
    unit = f" {ref['unit']}" if ref and ref.get("unit") else ""
    shown = "not found" if actual is None or isinstance(actual, bool) else fmt_number(actual) + unit
    return f"{name} {shown} (needs {c['op']} {fmt_number(c['value'])})"


def _join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def summarize(tree, values, results):
    """The finding, the history that supports the suggested actions, and the report sentence."""
    ids = {n["id"]: n for n in tree["nodes"]}
    regions, abnormal = [], []
    for n in nodes_of(tree, 1):
        region = (n.get("source") or {}).get("region")
        v = values.get(n["id"]) or {}
        if region in THRESHOLDS_MM and v.get("found"):
            cls = classify(region, v["value"])
            regions.append({"id": n["id"], "region": region, "name": REGION_NAME[region], "diameter_mm": v["value"],
                            "class": cls})
            if cls != "normal":
                abnormal.append(f"{REGION_NAME[region]} {cls} ({v['value']:.1f} mm)")
    actions = [n["id"] for n in nodes_of(tree, 4) if n.get("kind") not in ("routing", "result") and results[n["id"]]["value"]]

    support, seen = set(), set()

    def walk(i):                       # Stage 2 facts on a met, positive path to a suggested action
        if i in seen or i not in results:
            return
        seen.add(i)
        for c in results[i]["conditions"]:
            ref = ids.get(c["node"])
            if not c["met"] or c["op"] == "no" or ref is None:
                continue
            if ref["stage"] == 2:
                support.add(ref["id"])
            elif ref["stage"] >= 3:
                walk(ref["id"])

    for a in actions:
        walk(a)
    history = []
    for n in nodes_of(tree, 2):
        if n["id"] in support:
            v = values[n["id"]]
            x = v["value"]
            shown = str(int(x)) if n.get("unit") == "y" and isinstance(x, (int, float)) else fmt_number(x)
            description = (v.get("evidence") or {}).get("description") if not v.get("what_if") else None
            phrase = (n.get("phrase") or n["label"].lower()).replace("{description}", description or n["label"].lower())
            history.append(phrase.replace("{value}", shown))

    phrases = {}
    for a in actions:
        node = ids[a]
        phrases.setdefault(node.get("report_lead", "Consider"), []).append(node.get("short") or node["label"])
    plan_text = " ".join(f"{lead} {_join(items)}." for lead, items in phrases.items())

    if abnormal:
        found = _join(abnormal)
        plain = found[0].upper() + found[1:] + "." + (f" Relevant history: {', '.join(history)}." if history else "")
        emph = plan_text or "No new order or referral suggested."
    elif "S3.no_abnormality" in results and not results["S3.no_abnormality"]["value"]:
        plain = "Thoracic aortic assessment is incomplete."
        emph = plan_text or "Review the aortic measurements."
    else:
        plain = ("No thoracic aortic dilation (" + ", ".join(f"{r['name']} {r['diameter_mm']:.1f} mm" for r in regions)
                 + ")." if regions else "No aortic measurement available.")
        emph = plan_text or "No aortic follow-up suggested."
    order = {"normal": 0, "dilation": 1, "aneurysm": 2}
    study = max((r["class"] for r in regions), key=order.get, default=None)
    if study == "normal" and "S3.no_abnormality" in results and not results["S3.no_abnormality"]["value"]:
        study = None
    return {"regions": regions, "study_class": study, "findings": abnormal, "history": history, "actions": actions,
            "sentence": [plain, emph]}


def run(tree, measurements, events, ct_time, overrides=None):
    """Stage 1 -> 4 for one patient: values, answers, suggested actions and the report sentence."""
    values = retrieve(tree, measurements, events, ct_time, overrides)
    results = evaluate(tree, values)
    return {"values": values, "results": results, "summary": summarize(tree, values, results)}
