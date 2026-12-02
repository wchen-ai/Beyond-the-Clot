/* Beyond the Clot: the tree reader, in the browser.
 *
 * This file is the JavaScript twin of src/beyond_the_clot/tree.py and llm.py. It holds no clinical content:
 * every node and rule comes from the tree (data/tree.js).
 *
 *   P2P.retrieve(tree, cs, overrides)   Stage 1 and 2: the value of every input node for one case
 *   P2P.evaluate(tree, values)          Stage 3 and 4: answer every question, decide every action
 *   P2P.run(tree, cs, overrides)        both, plus the report sentence
 *   P2P.prompt(tree, cs, values)        the LLM prompt for the same tree and case
 *   P2P.callLLM(provider, key, model, prompt)   one call to Anthropic or OpenAI, straight from the browser
 */
(function (root) {
  'use strict';

  var OPS = ['>=', '>', '<=', '<', '=', 'yes', 'no'];
  var REGION_NAME = { sinus: 'aortic root', ascending: 'ascending aorta', arch: 'aortic arch', descending: 'descending aorta' };
  var THRESHOLDS_MM = { sinus: [40, 45], ascending: [40, 45], arch: [35, 40], descending: [35, 40] };
  var DAY = 86400000;

  function nodesOf(tree, a, b) { return (tree.nodes || []).filter(function (n) { return n.stage === a || n.stage === b; }); }
  function byId(tree) { var m = {}; (tree.nodes || []).forEach(function (n) { m[n.id] = n; }); return m; }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }

  /* 'YYYY-MM-DD' or 'YYYY-MM-DDTHH:MM[:SS]' (no time zone) -> milliseconds */
  function parseTime(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(String(s).trim());
    return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0)) : NaN;
  }
  function toNumber(s) {
    if (s === null || s === undefined || String(s).trim() === '') return null;
    var x = Number(s); return isFinite(x) ? x : null;
  }
  function events(cs) {
    var rows = (cs.ehr || []).map(function (e, i) {
      return { time: e.time, code: e.code, description: e.description, value: e.value, unit: e.unit, t: parseTime(e.time), number: toNumber(e.value), i: i };
    });
    rows.sort(function (a, b) { return a.t - b.t || a.i - b.i; });
    return rows;
  }
  function pub(e) { return e ? { time: e.time, code: e.code, description: e.description, value: e.value, unit: e.unit } : null; }
  function demographics(ev, ctTime) {
    var out = { birth_date: null, sex: null, age: null };
    ev.forEach(function (e) {
      var code = e.code.toUpperCase();
      if (code === 'DEMOGRAPHICS/BIRTH_DATE') out.birth_date = e.value || e.time.slice(0, 10);
      else if (code === 'DEMOGRAPHICS/SEX') out.sex = e.value || null;
    });
    if (out.birth_date) out.age = Math.round((parseTime(ctTime) - parseTime(out.birth_date)) / DAY / 365.25 * 10) / 10;
    return out;
  }
  function match(code, patterns) {
    code = String(code).toUpperCase();
    return (patterns || []).some(function (p) {
      p = String(p).toUpperCase();
      return p.charAt(p.length - 1) === '*' ? code.indexOf(p.slice(0, -1)) === 0 : code === p;
    });
  }

  /* ---------- validation ---------- */
  function conditions(rule) {
    return (rule.conditions || []).concat(rule.any_of || []);
  }
  function validate(tree) {
    var out = [], ids = {};
    (tree.nodes || []).forEach(function (n) {
      if (!n.id) out.push('a node has no id');
      else if (ids[n.id]) out.push('duplicate id ' + n.id);
      ids[n.id] = n;
      if ([1, 2, 3, 4].indexOf(n.stage) < 0) out.push(n.id + ': stage must be 1 to 4');
    });
    (tree.nodes || []).forEach(function (n) {
      if (n.rule && ['all', 'any', 'manual'].indexOf(n.rule.mode || 'all') < 0) out.push(n.id + ': unknown rule mode');
      conditions(n.rule || {}).forEach(function (c) {
        var ref = ids[c.node];
        if (!ref) out.push(n.id + ': condition names unknown node ' + c.node);
        else if (ref.stage > n.stage) out.push(n.id + ': condition names a later stage (' + ref.id + ')');
        if (OPS.indexOf(c.op) < 0) out.push(n.id + ': unknown operator ' + c.op);
        else if (c.op !== 'yes' && c.op !== 'no' && typeof c.value !== 'number') out.push(n.id + ': ' + c.op + ' needs a number');
      });
    });
    var state = {};
    function visit(i, path) {
      if (state[i] === 2 || !ids[i]) return;
      if (state[i] === 1) { out.push('cycle: ' + path.concat([i]).join(' -> ')); return; }
      state[i] = 1;
      conditions(ids[i].rule || {}).forEach(function (c) { visit(c.node, path.concat([i])); });
      state[i] = 2;
    }
    Object.keys(ids).forEach(function (i) { visit(i, []); });
    return out;
  }

  /* ---------- Stage 1 and 2: values ---------- */
  function retrieve(tree, cs, overrides) {
    var ctTime = cs.study.datetime, ct = parseTime(ctTime), ev = events(cs), demo = demographics(ev, ctTime), values = {};
    nodesOf(tree, 1, 2).forEach(function (n) {
      var src = n.source || {}, number = n.type === 'number';
      var v = { value: number ? null : false, found: false, evidence: null, earlier: null, what_if: false };
      if (src.kind === 'measurement') {
        var m = (cs.measurements || {})[src.region] || {};
        if (m.diameter_mm !== null && m.diameter_mm !== undefined) { v.value = m.diameter_mm; v.found = true; }
      } else if (src.kind === 'demographic') {
        var x = demo[src.field];
        if (x !== null && x !== undefined) { v.value = x; v.found = true; }
      } else if (src.kind === 'ehr') {
        var rows = ev.filter(function (e) { return e.t < ct && match(e.code, src.codes); });
        if (number) rows = rows.filter(function (e) { return e.number !== null; });
        var lb = src.lookback_days;
        var inside = (lb === null || lb === undefined) ? rows : rows.filter(function (e) { return e.t >= ct - lb * DAY; });
        if (inside.length) { var last = inside[inside.length - 1]; v.value = number ? last.number : true; v.found = true; v.evidence = pub(last); }
        else if (rows.length) v.earlier = pub(rows[rows.length - 1]);
      }
      if (overrides && Object.prototype.hasOwnProperty.call(overrides, n.id)) {
        var o = overrides[n.id], found = o !== null && o !== false && o !== undefined;
        v.value = number ? (found ? o : null) : found; v.found = found; v.what_if = true;
      }
      values[n.id] = v;
    });
    return values;
  }

  /* ---------- Stage 3 and 4: rules ---------- */
  function condition(c, actual, found) {
    if (c.op === 'yes' || c.op === 'no') { var yes = !!found && actual !== false; return c.op === 'yes' ? yes : !yes; }
    if (!found || typeof actual !== 'number') return false;
    var t = c.value;
    return c.op === '>=' ? actual >= t : c.op === '>' ? actual > t : c.op === '<=' ? actual <= t : c.op === '<' ? actual < t : actual === t;
  }
  function evaluate(tree, values) {
    var ids = byId(tree), results = {}, busy = {};
    function solve(i) {
      if (results[i]) return results[i];
      var n = ids[i], rule = n.rule || {}, conds = [];
      busy[i] = true;
      conditions(rule).forEach(function (c) {
        var ref = ids[c.node], actual = null, found = false;
        if (ref && !busy[c.node]) {
          if (ref.stage >= 3) { actual = solve(ref.id).value; found = true; }
          else { var v = values[ref.id] || {}; actual = v.value === undefined ? null : v.value; found = !!v.found; }
        }
        conds.push({ node: c.node, op: c.op, value: c.value === undefined ? null : c.value, actual: actual, met: condition(c, actual, found) });
      });
      delete busy[i];
      var split = (rule.conditions || []).length, mode = rule.mode || 'all';
      var met = conds.slice(0, split).map(function (c) { return c.met; });
      var alternatives = conds.slice(split);
      if (alternatives.length) {
        alternatives.forEach(function (c) { c.alternative = true; });
        met.push(alternatives.some(function (c) { return c.met; }));
      }
      var val = mode !== 'manual' && met.length > 0 && (mode === 'any' ? met.some(Boolean) : met.every(Boolean));
      results[i] = { value: val, mode: mode, conditions: conds };
      return results[i];
    }
    nodesOf(tree, 3, 4).forEach(function (n) { solve(n.id); });
    return results;
  }

  /* ---------- wording ---------- */
  function fmtNumber(x) {
    if (typeof x !== 'number') return String(x);
    if (Number.isInteger(x)) return String(x);
    return x.toFixed(1).replace(/0+$/, '').replace(/\.$/, '');
  }
  function classify(region, mm) { var t = THRESHOLDS_MM[region]; return mm >= t[1] ? 'aneurysm' : mm >= t[0] ? 'dilation' : 'normal'; }
  function conditionText(tree, c) {
    var ref = byId(tree)[c.node], name = (ref ? ref.label : c.node).replace(/\?+$/, ''), actual = c.actual;
    if (c.op === 'yes' || c.op === 'no') {
      if (ref && ref.stage >= 3) return name + ': ' + (actual ? 'yes' : 'no');
      if (actual === null || actual === undefined || actual === false) return name + ': not found';
      return name + (actual === true ? ': yes' : ': found');
    }
    var unit = ref && ref.unit ? ' ' + ref.unit : '';
    var shown = typeof actual === 'number' ? fmtNumber(actual) + unit : 'not found';
    return name + ' ' + shown + ' (needs ' + c.op + ' ' + fmtNumber(c.value) + ')';
  }
  function join(items) { return items.length === 1 ? items[0] : items.slice(0, -1).join(', ') + ' and ' + items[items.length - 1]; }
  function summarize(tree, values, results) {
    var ids = byId(tree), regions = [], abnormal = [];
    nodesOf(tree, 1, 1).forEach(function (n) {
      var region = (n.source || {}).region, v = values[n.id] || {};
      if (THRESHOLDS_MM[region] && v.found) {
        var cls = classify(region, v.value);
        regions.push({ id: n.id, region: region, name: REGION_NAME[region], diameter_mm: v.value, class: cls });
        if (cls !== 'normal') abnormal.push(REGION_NAME[region] + ' ' + cls + ' (' + v.value.toFixed(1) + ' mm)');
      }
    });
    var actions = nodesOf(tree, 4, 4).filter(function (n) { return n.kind !== 'routing' && n.kind !== 'result' && results[n.id].value; }).map(function (n) { return n.id; });
    var support = {}, seen = {};
    function walk(i) {
      if (seen[i] || !results[i]) return;
      seen[i] = true;
      results[i].conditions.forEach(function (c) {
        var ref = ids[c.node];
        if (!c.met || c.op === 'no' || !ref) return;
        if (ref.stage === 2) support[ref.id] = true; else if (ref.stage >= 3) walk(ref.id);
      });
    }
    actions.forEach(walk);
    var history = [];
    nodesOf(tree, 2, 2).forEach(function (n) {
      if (!support[n.id]) return;
      var x = values[n.id].value, shown = (n.unit === 'y' && typeof x === 'number') ? String(Math.trunc(x)) : fmtNumber(x);
      var fact = values[n.id], description = !fact.what_if && fact.evidence && fact.evidence.description;
      var phrase = (n.phrase || n.label.toLowerCase()).replace('{description}', function () { return description || n.label.toLowerCase(); });
      history.push(phrase.replace('{value}', shown));
    });
    var phrases = new Map(), plain, emph;
    actions.forEach(function (id) {
      var node = ids[id], lead = node.report_lead || 'Consider';
      if (!phrases.has(lead)) phrases.set(lead, []);
      phrases.get(lead).push(node.short || node.label);
    });
    var planText = Array.from(phrases, function (group) { return group[0] + ' ' + join(group[1]) + '.'; }).join(' ');
    if (abnormal.length) {
      var f = join(abnormal);
      plain = f.charAt(0).toUpperCase() + f.slice(1) + '.' + (history.length ? ' Relevant history: ' + history.join(', ') + '.' : '');
      emph = planText || 'No new order or referral suggested.';
    } else if (results['S3.no_abnormality'] && !results['S3.no_abnormality'].value) {
      plain = 'Thoracic aortic assessment is incomplete.';
      emph = planText || 'Review the aortic measurements.';
    } else {
      plain = regions.length ? 'No thoracic aortic dilation (' + regions.map(function (r) { return r.name + ' ' + r.diameter_mm.toFixed(1) + ' mm'; }).join(', ') + ').' : 'No aortic measurement available.';
      emph = planText || 'No aortic follow-up suggested.';
    }
    var order = { normal: 0, dilation: 1, aneurysm: 2 }, study = null;
    regions.forEach(function (r) { if (study === null || order[r.class] > order[study]) study = r.class; });
    if (study === 'normal' && results['S3.no_abnormality'] && !results['S3.no_abnormality'].value) study = null;
    return { regions: regions, study_class: study, findings: abnormal, history: history, actions: actions, sentence: [plain, emph] };
  }
  function run(tree, cs, overrides) {
    var values = retrieve(tree, cs, overrides), results = evaluate(tree, values);
    return { values: values, results: results, summary: summarize(tree, values, results) };
  }
  function valueText(n, v) {
    if (!v || !v.found) return 'not found';
    if (v.value === true) return 'yes';
    return fmtNumber(v.value) + (n.unit ? ' ' + n.unit : '');
  }
  /* edges of the tree: one per condition */
  function edges(tree) {
    var out = [];
    (tree.nodes || []).forEach(function (n) { conditions(n.rule || {}).forEach(function (c, k) { out.push({ from: c.node, to: n.id, k: k, op: c.op, value: c.value }); }); });
    return out;
  }

  /* ---------- LLM-based reasoning: the same prompt as src/beyond_the_clot/llm.py ---------- */
  var SYSTEM = 'You support a clinical team that follows up incidental thoracic aortic findings seen on chest CT. ' +
    'You reason over a small decision tree for one patient. The tree\'s nodes are given to you. Your output is a draft for ' +
    'clinician review: nothing you write is ordered, and a clinician decides every item.\n\nRules:\n' +
    '- Use only the facts given. A fact marked "not found" means the record does not show it; do not assume it is present.\n' +
    '- Answer every Stage 3 question and decide every Stage 4 action. Choose only among the listed actions.\n' +
    '- Where a node gives a criterion, apply it. If your clinical judgement differs from a criterion, still apply it and ' +
    'say so in note_for_reviewer.\n' +
    '- Keep each reason to one or two sentences, specific to this patient.\n' +
    '- Return only the JSON object the schema asks for.';
  var OP_TEXT = { yes: 'is yes', no: 'is no / not found' };

  function schema(tree) {
    function idsOf(st) { var a = nodesOf(tree, st, st).map(function (n) { return n.id; }); return a.length ? a : ['none']; }
    function obj(props) { return { type: 'object', properties: props, required: Object.keys(props), additionalProperties: false }; }
    return obj({
      questions: { type: 'array', items: obj({ id: { type: 'string', enum: idsOf(3) }, answer: { type: 'string', enum: ['yes', 'no', 'uncertain'] }, reason: { type: 'string' } }) },
      actions: { type: 'array', items: obj({ id: { type: 'string', enum: idsOf(4) }, decision: { type: 'string', enum: ['recommend', 'not_now'] }, priority: { type: 'string', enum: ['high', 'medium', 'low'] }, reason: { type: 'string' } }) },
      impression: { type: 'string' },
      note_for_reviewer: { type: 'string' }
    });
  }
  function valueLine(n, v) {
    var text, e;
    if (!v.found) { e = v.earlier; text = 'not found' + (e ? ' (last ' + e.time.slice(0, 10) + ', outside the lookback window)' : ''); }
    else {
      text = v.value === true ? 'yes' : fmtNumber(v.value) + (n.unit ? ' ' + n.unit : '');
      e = v.evidence; if (e) text += ' (' + e.time.slice(0, 10) + ', ' + e.code + ' ' + e.description + ')';
    }
    return '- ' + n.id + ' | ' + n.label + ': ' + text + (v.what_if ? ' [what-if value]' : '');
  }
  function criterion(n) {
    var rule = n.rule || {}, conds = rule.conditions || [];
    if (rule.mode === 'manual') return 'Clinician discretion only; leave unselected (not_now).';
    function describe(c) { return c.node + ' ' + (OP_TEXT[c.op] || c.op + ' ' + fmtNumber(c.value)); }
    var parts = conds.map(describe);
    if ((rule.any_of || []).length) parts.push('ANY of [' + rule.any_of.map(describe).join('; ') + ']');
    if (!parts.length) return 'No automatic selection criterion.';
    return (rule.mode === 'any' ? 'ANY of [' : 'ALL of [') + parts.join('; ') + ']';
  }
  function prompt(tree, cs, values) {
    var st = cs.study, L = ['PATIENT', 'Index study: ' + (st.description || 'CT') + ' (not ECG-gated), ' + st.datetime.replace('T', ' '), '', 'STAGE 1 · MEASUREMENT (automated, from the CT)'];
    nodesOf(tree, 1, 1).forEach(function (n) { L.push(valueLine(n, values[n.id])); });
    L.push('', 'STAGE 2 · EHR RETRIEVAL (from the record before the CT)');
    nodesOf(tree, 2, 2).forEach(function (n) { L.push(valueLine(n, values[n.id])); });
    L.push('', 'STAGE 3 · QUESTIONS TO ANSWER');
    nodesOf(tree, 3, 3).forEach(function (n) { L.push('- ' + n.id + ' | ' + n.label + ' | criterion: ' + criterion(n) + (n.note ? ' | note: ' + n.note : '')); });
    L.push('', 'STAGE 4 · ACTIONS TO DECIDE (choose only among these)');
    nodesOf(tree, 4, 4).forEach(function (n) {
      var g = (n.guideline || []).map(function (x) { return ' | guideline §' + x.section + ' COR ' + x.cor + ' LOE ' + x.loe + ': "' + x.text + '"'; }).join('');
      L.push('- ' + n.id + ' | ' + (n.kind || 'action') + ' | ' + n.label + ' | criterion: ' + criterion(n) + (n.note ? ' | note: ' + n.note : '') + g);
    });
    L.push('', 'TASK',
      '1. questions: for every Stage 3 node, give answer (yes, no or uncertain) and reason.',
      '2. actions: for every Stage 4 node, give decision (recommend or not_now), priority (high, medium or low; use low with not_now) and reason.',
      '3. impression: one or two sentences for the radiology report impression: the finding, the relevant history and the suggested follow-up.',
      '4. note_for_reviewer: gaps in the record, or points where your judgement differs from a criterion. Use an empty string if there are none.');
    return { system: SYSTEM, user: L.join('\n'), schema: schema(tree) };
  }
  function compare(tree, results, output) {
    var out = {};
    (output.questions || []).forEach(function (q) { if (results[q.id]) { var t = results[q.id].value; out[q.id] = { tree: t, llm: q.answer, agree: q.answer === (t ? 'yes' : 'no') }; } });
    (output.actions || []).forEach(function (a) { if (results[a.id]) { var t = results[a.id].value; out[a.id] = { tree: t, llm: a.decision, agree: (a.decision === 'recommend') === t }; } });
    return out;
  }

  /* One call from the browser. The key is used for this request only: it is not stored and goes nowhere else. */
  function callLLM(provider, key, model, p) {
    var t0 = Date.now(), req;
    if (provider === 'anthropic') {
      req = fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-api-key': key, 'anthropic-version': '2026-10-21', 'anthropic-dangerous-direct-browser-access': 'true' },
        body: JSON.stringify({ model: model, max_tokens: 8000, system: p.system, messages: [{ role: 'user', content: p.user }], output_config: { format: { type: 'json_schema', schema: p.schema } } })
      }).then(readJson).then(function (r) {
        var text = (r.content || []).filter(function (b) { return b.type === 'text'; }).map(function (b) { return b.text; }).join('');
        var status = { end_turn: 'ok', refusal: 'refusal', max_tokens: 'truncated' }[r.stop_reason] || r.stop_reason;
        return { status: status, text: text, served_model: r.model, input_tokens: (r.usage || {}).input_tokens, output_tokens: (r.usage || {}).output_tokens };
      });
    } else {
      req = fetch('https://api.openai.com/v1/responses', {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'authorization': 'Bearer ' + key },
        body: JSON.stringify({ model: model, instructions: p.system, input: p.user, max_output_tokens: 8000, text: { format: { type: 'json_schema', name: 'tree_reasoning', schema: p.schema, strict: true } } })
      }).then(readJson).then(function (r) {
        var text = '', refused = false;
        (r.output || []).forEach(function (o) { if (o.type === 'message') (o.content || []).forEach(function (c) { if (c.type === 'output_text') text += c.text; if (c.type === 'refusal') refused = true; }); });
        var status = refused ? 'refusal' : ({ completed: 'ok', incomplete: 'truncated' }[r.status] || r.status);
        return { status: status, text: text, served_model: r.model, input_tokens: (r.usage || {}).input_tokens, output_tokens: (r.usage || {}).output_tokens };
      });
    }
    return req.then(function (rec) {
      rec.model = model; rec.latency_s = Math.round((Date.now() - t0) / 100) / 10;
      try { rec.output = JSON.parse(rec.text); } catch (e) { rec.output = null; if (rec.status === 'ok') rec.status = 'invalid_json'; }
      return rec;
    });
  }
  function readJson(resp) {
    return resp.text().then(function (body) {
      var j = null; try { j = JSON.parse(body); } catch (e) { /* not JSON */ }
      if (!resp.ok) { var msg = j && j.error && (j.error.message || j.error.type) || body.slice(0, 300); throw new Error('HTTP ' + resp.status + ': ' + msg); }
      return j;
    });
  }

  function defaultTree() { return clone(root.P2P_TREE); }

  root.P2P = {
    OPS: OPS, REGION_NAME: REGION_NAME, THRESHOLDS_MM: THRESHOLDS_MM,
    conditions: conditions, nodesOf: nodesOf, byId: byId, clone: clone, validate: validate, retrieve: retrieve, evaluate: evaluate, summarize: summarize, run: run,
    conditionText: conditionText, valueText: valueText, fmtNumber: fmtNumber, classify: classify, edges: edges, demographics: function (cs) { return demographics(events(cs), cs.study.datetime); },
    prompt: prompt, schema: schema, criterion: criterion, compare: compare, callLLM: callLLM,
    defaultTree: defaultTree
  };
})(window);
