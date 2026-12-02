"""The tree reader: rule semantics on a tiny tree, and the two demo cases on the shipped tree."""
import json
import unittest

from beyond_the_clot import ehr, llm, paths, tree as T
from beyond_the_clot.case import load_case
from beyond_the_clot.plan import build_plan, to_markdown

CT = "2020-06-01T12:00"


def events(*rows):
    out = [{"time": t, "code": c, "description": "", "value": v, "unit": ""} for t, c, v in rows]
    for e in out:
        e["t"] = ehr.parse_time(e["time"])
        try:
            e["number"] = float(e["value"])
        except ValueError:
            e["number"] = None
    return sorted(out, key=lambda e: e["t"])


TINY = {"nodes": [
    {"id": "m", "stage": 1, "label": "Root", "type": "number", "unit": "mm", "source": {"kind": "measurement", "region": "sinus"}},
    {"id": "htn", "stage": 2, "label": "Hypertension", "type": "boolean", "source": {"kind": "ehr", "codes": ["ICD10CM/I1*"]}},
    {"id": "sbp", "stage": 2, "label": "SBP", "type": "number", "source": {"kind": "ehr", "codes": ["loinc/8480-6"], "lookback_days": 30}},
    {"id": "echo", "stage": 2, "label": "Echo", "type": "boolean", "source": {"kind": "ehr", "codes": ["CPT4/93306"], "lookback_days": 365}},
    {"id": "big", "stage": 3, "label": "Dilated?", "type": "question", "rule": {"mode": "all", "conditions": [{"node": "m", "op": ">=", "value": 40}]}},
    {"id": "risk", "stage": 3, "label": "Risk?", "type": "question", "rule": {"mode": "any", "conditions": [{"node": "htn", "op": "yes"}, {"node": "sbp", "op": ">", "value": 140}]}},
    {"id": "tte", "stage": 4, "label": "Order echo", "type": "action", "kind": "order",
     "rule": {"mode": "all", "conditions": [{"node": "big", "op": "yes"}, {"node": "echo", "op": "no"}]}},
    {"id": "empty", "stage": 4, "label": "No rule", "type": "action", "rule": {"mode": "all", "conditions": []}},
]}


def run(mm, ev, overrides=None):
    return T.run(TINY, {"sinus": {"diameter_mm": mm, "class": None}}, ev, CT, overrides)


class Reader(unittest.TestCase):
    def test_tiny_tree_is_valid(self):
        self.assertEqual(T.validate(TINY), [])

    def test_prefix_match_is_case_insensitive(self):
        r = run(45, events(("2019-01-01", "icd10cm/i10", "")))
        self.assertTrue(r["values"]["htn"]["found"])
        self.assertTrue(r["results"]["risk"]["value"])

    def test_rows_at_or_after_the_ct_are_ignored(self):
        r = run(45, events((CT, "ICD10CM/I10", ""), ("2020-06-02", "ICD10CM/I10", "")))
        self.assertFalse(r["values"]["htn"]["found"])

    def test_number_takes_the_latest_value_in_the_window(self):
        r = run(45, events(("2020-05-20", "LOINC/8480-6", "150"), ("2020-05-28", "LOINC/8480-6", "132"), ("2020-01-01", "LOINC/8480-6", "190")))
        self.assertEqual(r["values"]["sbp"]["value"], 132)
        self.assertFalse(r["results"]["risk"]["value"])

    def test_row_outside_the_window_is_reported_but_not_used(self):
        r = run(45, events(("2018-01-01", "CPT4/93306", "")))
        v = r["values"]["echo"]
        self.assertFalse(v["found"])
        self.assertEqual(v["earlier"]["time"], "2018-01-01")
        self.assertTrue(r["results"]["tte"]["value"])        # no echo in the window, so the order is suggested

    def test_recent_echo_turns_the_order_off(self):
        r = run(45, events(("2020-03-01", "CPT4/93306", "")))
        self.assertFalse(r["results"]["tte"]["value"])

    def test_missing_number_never_meets_a_comparison(self):
        r = run(None, [])
        self.assertFalse(r["results"]["big"]["value"])
        self.assertFalse(r["results"]["risk"]["value"])

    def test_rule_without_conditions_is_false(self):
        self.assertFalse(run(60, [])["results"]["empty"]["value"])

    def test_what_if_overrides(self):
        ev = events(("2020-03-01", "CPT4/93306", ""))
        self.assertTrue(run(45, ev, {"echo": False})["results"]["tte"]["value"])
        self.assertFalse(run(45, ev, {"m": 38.0})["results"]["tte"]["value"])
        self.assertTrue(run(45, [], {"sbp": 150})["results"]["risk"]["value"])

    def test_validate_finds_problems(self):
        bad = json.loads(json.dumps(TINY))
        bad["nodes"][4]["rule"]["conditions"] = [{"node": "tte", "op": "yes"}, {"node": "nope", "op": "yes"}, {"node": "m", "op": "~"}]
        text = " | ".join(T.validate(bad))
        for part in ("later stage", "unknown node nope", "unknown operator"):
            self.assertIn(part, text)
        loop = json.loads(json.dumps(TINY))
        loop["nodes"][4]["rule"]["conditions"] = [{"node": "risk", "op": "yes"}]
        loop["nodes"][5]["rule"]["conditions"] = [{"node": "big", "op": "yes"}]
        self.assertTrue(any("cycle" in p for p in T.validate(loop)))


class DemoCases(unittest.TestCase):
    EXPECTED = {
        "aneurysm": ["S4.order_surveillance", "S4.refer_cardiology", "S4.refer_genetics", "S4.manage_bp",
                     "S4.image_head", "S4.image_neck", "S4.image_abdomen"],
        "normal": [],
    }

    @classmethod
    def setUpClass(cls):
        cls.tree = T.load_tree(paths.TREE)

    def test_shipped_tree(self):
        self.assertEqual(T.validate(self.tree), [])
        self.assertEqual([len(T.nodes_of(self.tree, s)) for s in (1, 2, 3, 4)], [4, 12, 9, 12])
        for n in T.nodes_of(self.tree, 4):
            self.assertIn(n["kind"], ("order", "referral", "review", "routing", "result"))

    def test_normal_path_selects_one_question_and_one_reporting_action(self):
        meta, regions, events = load_case(paths.DEMO / "normal")
        plan = build_plan(self.tree, meta, regions, events)
        self.assertEqual([n["id"] for n in plan["stage_3"] if n["value"]], ["S3.no_abnormality"])
        self.assertEqual([n["id"] for n in plan["stage_4"] if n["value"]], ["S4.no_flag"])
        self.assertEqual(plan["suggested_actions"], [])
        self.assertIn("Result: No flag", to_markdown(plan))
        for node, threshold in [("S1.root", 40), ("S1.ascending", 40), ("S1.arch", 35), ("S1.descending", 35)]:
            for diameter in [None, 0, threshold]:
                with self.subTest(node=node, diameter=diameter):
                    r = T.run(self.tree, regions, events, meta["study"]["datetime"], {node: diameter})
                    self.assertFalse(r["results"]["S3.no_abnormality"]["value"])
                    self.assertFalse(r["results"]["S4.no_flag"]["value"])
                    if diameter != threshold:
                        self.assertIsNone(r["summary"]["study_class"])
                        self.assertIn("incomplete", r["summary"]["sentence"][0])
        risk = T.run(self.tree, regions, events, meta["study"]["datetime"], {"S2.family_history": True})
        self.assertTrue(risk["results"]["S3.no_abnormality"]["value"])
        self.assertFalse(risk["results"]["S4.no_flag"]["value"])

    def test_suggested_actions(self):
        for case, expected in self.EXPECTED.items():
            meta, regions, ev = load_case(paths.DEMO / case)
            plan = build_plan(self.tree, meta, regions, ev)
            self.assertEqual(plan["summary"]["study_class"], case)
            self.assertEqual([a["id"] for a in plan["suggested_actions"]], expected, case)
            self.assertIn("Draft for clinician review", to_markdown(plan))

    def test_saved_llm_outputs_cover_the_current_tree(self):
        for case in self.EXPECTED:
            with self.subTest(case=case):
                case_dir = paths.DEMO / case
                record = json.loads((case_dir / "output" / "llm_plan.json").read_text(encoding="utf-8"))
                self.assertEqual(record["case_id"], case)
                self.assertEqual(record["tree_version"], self.tree["version"])
                output = record["output"]
                for stage, key in [(3, "questions"), (4, "actions")]:
                    self.assertCountEqual([n["id"] for n in T.nodes_of(self.tree, stage)],
                                          [item["id"] for item in output[key]])
                    self.assertTrue(all(item["reason"].strip() for item in output[key]))
                meta, regions, events = load_case(case_dir)
                results = T.run(self.tree, regions, events, meta["study"]["datetime"])["results"]
                agreement = llm.compare(self.tree, results, output)
                self.assertEqual(record["agreement"], agreement)
                if record.get("source") == "simulation":
                    self.assertTrue(all(item["agree"] for item in agreement.values()))

    def test_aneurysm_sentence(self):
        meta, regions, ev = load_case(paths.DEMO / "aneurysm")
        s = build_plan(self.tree, meta, regions, ev)["summary"]["sentence"]
        self.assertEqual(s[0], "Aortic root aneurysm (45.8 mm). Relevant history: age 38, systolic BP 165 mmHg, bicuspid aortic valve on prior echocardiogram, family history of aortic aneurysm.")
        self.assertEqual(s[1], "Repeat aortic imaging in 6 to 12 months. Refer to cardiology and medical genetics. "
                         "Review blood pressure management. Given the family history, discuss imaging of the "
                         "intracranial arteries, cervical arteries and abdominal aorta.")

    def test_echo_for_valve_when_prior_echo_result_is_missing(self):
        meta, regions, ev = load_case(paths.DEMO / "aneurysm")
        ev = [e for e in ev if e["code"] != "ECHO_REPORT/BAV"]
        plan = build_plan(self.tree, meta, regions, ev)
        self.assertIn("S4.order_tte", [a["id"] for a in plan["suggested_actions"]])

    def test_vascular_imaging_requires_specific_documented_family_history(self):
        meta, regions, ev = load_case(paths.DEMO / "aneurysm")
        for e in ev:
            if e["code"] == "FAMILY_HISTORY/AORTIC_ANEURYSM":
                e["code"] = "ICD10CM/Z82.49"
        r = T.run(self.tree, regions, ev, meta["study"]["datetime"])
        self.assertFalse(any(a.startswith("S4.image_") for a in r["summary"]["actions"]))
        self.assertTrue(r["results"]["S4.refer_genetics"]["value"])
        self.assertFalse(r["results"]["S4.order_gated_cta"]["value"])

    def test_isolated_arch_dilation_still_triggers_surveillance(self):
        meta, regions, ev = load_case(paths.DEMO / "normal")
        r = T.run(self.tree, regions, ev, meta["study"]["datetime"], {"S1.arch": 36})
        self.assertTrue(r["results"]["S3.new_finding"]["value"])
        self.assertIn("S4.order_surveillance", r["summary"]["actions"])

    def test_scenarios_are_marked_fictitious(self):
        labels = {"aneurysm": "Patient A", "normal": "Patient B"}
        self.assertEqual({p.parent.name for p in paths.DEMO.glob("*/case.json")}, set(labels))
        for case, label in labels.items():
            meta = json.loads((paths.DEMO / case / "case.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["patient"]["name"], label)
            self.assertTrue(meta["patient"]["fictitious"])


if __name__ == "__main__":
    unittest.main()
