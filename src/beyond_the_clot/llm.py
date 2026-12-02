"""LLM-based reasoning over the same tree: one model answers the Stage 3 questions and decides the Stage 4 actions.

The model gets the patient's Stage 1 and Stage 2 values and the tree's Stage 3 and Stage 4 nodes (label, criterion,
guideline text). It returns JSON: an answer and a reason for every question, a decision, a priority and a reason for
every action, an impression sentence and a note for the reviewer. It may choose only among the tree's actions.

API keys are read only from the environment (ANTHROPIC_API_KEY, OPENAI_API_KEY) by the provider SDKs; nothing here
reads, prints or writes a key. Requires `pip install 'beyond-the-clot[llm]'`.

docs/assets/engine.js builds the same prompt in the browser for the live demo.
"""
import json
import time

from . import tree as T

MAX_TOKENS = 8000
OP_TEXT = {"yes": "is yes", "no": "is no / not found"}

SYSTEM = """You support a clinical team that follows up incidental thoracic aortic findings seen on chest CT. \
You reason over a small decision tree for one patient. The tree's nodes are given to you. Your output is a draft for \
clinician review: nothing you write is ordered, and a clinician decides every item.

Rules:
- Use only the facts given. A fact marked "not found" means the record does not show it; do not assume it is present.
- Answer every Stage 3 question and decide every Stage 4 action. Choose only among the listed actions.
- Where a node gives a criterion, apply it. If your clinical judgement differs from a criterion, still apply it and \
say so in note_for_reviewer.
- Keep each reason to one or two sentences, specific to this patient.
- Return only the JSON object the schema asks for."""


def schema(tree):
    q_ids = [n["id"] for n in T.nodes_of(tree, 3)] or ["none"]
    a_ids = [n["id"] for n in T.nodes_of(tree, 4)] or ["none"]

    def obj(props):
        return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}

    return obj({
        "questions": {"type": "array", "items": obj({
            "id": {"type": "string", "enum": q_ids},
            "answer": {"type": "string", "enum": ["yes", "no", "uncertain"]},
            "reason": {"type": "string"}})},
        "actions": {"type": "array", "items": obj({
            "id": {"type": "string", "enum": a_ids},
            "decision": {"type": "string", "enum": ["recommend", "not_now"]},
            "priority": {"type": "string", "enum": ["high", "medium", "low"]},
            "reason": {"type": "string"}})},
        "impression": {"type": "string"},
        "note_for_reviewer": {"type": "string"}})


def _value_line(n, v):
    if not v["found"]:
        e = v.get("earlier")
        text = "not found" + (f" (last {e['time'][:10]}, outside the lookback window)" if e else "")
    else:
        text = "yes" if v["value"] is True else T.fmt_number(v["value"]) + (f" {n['unit']}" if n.get("unit") else "")
        e = v.get("evidence")
        if e:
            text += f" ({e['time'][:10]}, {e['code']} {e['description']})"
    return f"- {n['id']} | {n['label']}: {text}" + (" [what-if value]" if v.get("what_if") else "")


def criterion(n):
    rule = n.get("rule") or {}
    conds = rule.get("conditions") or []
    if rule.get("mode") == "manual":
        return "Clinician discretion only; leave unselected (not_now)."

    def describe(c):
        return f"{c['node']} {OP_TEXT.get(c['op']) or c['op'] + ' ' + T.fmt_number(c['value'])}"

    parts = [describe(c) for c in conds]
    if rule.get("any_of"):
        parts.append("ANY of [" + "; ".join(map(describe, rule["any_of"])) + "]")
    if not parts:
        return "No automatic selection criterion."
    return ("ANY of [" if rule.get("mode") == "any" else "ALL of [") + "; ".join(parts) + "]"


def prompt(tree, study, values):
    """-> {"system", "user", "schema"} for one patient. `study` is case.json's study block."""
    L = ["PATIENT", f"Index study: {study.get('description', 'CT')} (not ECG-gated), {study['datetime'].replace('T', ' ')}",
         "", "STAGE 1 · MEASUREMENT (automated, from the CT)"]
    L += [_value_line(n, values[n["id"]]) for n in T.nodes_of(tree, 1)]
    L += ["", "STAGE 2 · EHR RETRIEVAL (from the record before the CT)"]
    L += [_value_line(n, values[n["id"]]) for n in T.nodes_of(tree, 2)]
    L += ["", "STAGE 3 · QUESTIONS TO ANSWER"]
    for n in T.nodes_of(tree, 3):
        L.append(f"- {n['id']} | {n['label']} | criterion: {criterion(n)}" + (f" | note: {n['note']}" if n.get("note") else ""))
    L += ["", "STAGE 4 · ACTIONS TO DECIDE (choose only among these)"]
    for n in T.nodes_of(tree, 4):
        g = "".join(f" | guideline §{x['section']} COR {x['cor']} LOE {x['loe']}: \"{x['text']}\"" for x in n.get("guideline", []))
        L.append(f"- {n['id']} | {n.get('kind', 'action')} | {n['label']} | criterion: {criterion(n)}"
                 + (f" | note: {n['note']}" if n.get("note") else "") + g)
    L += ["", "TASK",
          "1. questions: for every Stage 3 node, give answer (yes, no or uncertain) and reason.",
          "2. actions: for every Stage 4 node, give decision (recommend or not_now), priority (high, medium or low; "
          "use low with not_now) and reason.",
          "3. impression: one or two sentences for the radiology report impression: the finding, the relevant history "
          "and the suggested follow-up.",
          "4. note_for_reviewer: gaps in the record, or points where your judgement differs from a criterion. Use an "
          "empty string if there are none."]
    return {"system": SYSTEM, "user": "\n".join(L), "schema": schema(tree)}


def call_anthropic(model, x):
    import anthropic
    client = anthropic.Anthropic(max_retries=4)
    with client.messages.stream(
        model=model, max_tokens=MAX_TOKENS, system=x["system"],
        messages=[{"role": "user", "content": x["user"]}],
        output_config={"format": {"type": "json_schema", "schema": x["schema"]}},
    ) as stream:
        resp = stream.get_final_message()
    text = next((b.text for b in resp.content if b.type == "text"), "")
    status = {"end_turn": "ok", "refusal": "refusal", "max_tokens": "truncated"}.get(resp.stop_reason, resp.stop_reason)
    return {"status": status, "text": text, "served_model": resp.model,
            "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}


def call_openai(model, x):
    import openai
    client = openai.OpenAI(max_retries=4)
    resp = client.responses.create(
        model=model, instructions=x["system"], input=x["user"], max_output_tokens=MAX_TOKENS,
        text={"format": {"type": "json_schema", "name": "tree_reasoning", "schema": x["schema"], "strict": True}})
    refused = any(getattr(c, "type", "") == "refusal" for o in resp.output if o.type == "message" for c in o.content)
    status = "refusal" if refused else {"completed": "ok", "incomplete": "truncated"}.get(resp.status, resp.status)
    return {"status": status, "text": resp.output_text, "served_model": resp.model,
            "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}


def compare(tree, results, output):
    """Where the model and the tree's rules agree: {node id: {"tree": bool, "llm": str, "agree": bool}}."""
    out = {}
    for q in output.get("questions", []):
        if q["id"] in results:
            t = results[q["id"]]["value"]
            out[q["id"]] = {"tree": t, "llm": q["answer"], "agree": q["answer"] == ("yes" if t else "no")}
    for a in output.get("actions", []):
        if a["id"] in results:
            t = results[a["id"]]["value"]
            out[a["id"]] = {"tree": t, "llm": a["decision"], "agree": (a["decision"] == "recommend") == t}
    return out


def reason(tree, study, values, results, model="claude-opus-5-5"):
    """Ask one model. Provider from the model id: claude-* -> Anthropic, otherwise OpenAI."""
    x = prompt(tree, study, values)
    t0 = time.time()
    rec = {"model": model, "tree_version": tree.get("version"), **(call_anthropic if model.startswith("claude") else call_openai)(model, x)}
    rec["latency_s"] = round(time.time() - t0, 1)
    try:
        rec["output"] = json.loads(rec["text"])
    except json.JSONDecodeError:
        rec["output"] = None
        rec["status"] = "invalid_json" if rec["status"] == "ok" else rec["status"]
    if rec["output"]:
        rec["agreement"] = compare(tree, results, rec["output"])
    rec["prompt"] = {"system": x["system"], "user": x["user"]}
    return rec
