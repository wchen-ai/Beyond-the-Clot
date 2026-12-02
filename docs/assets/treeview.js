/* The tree drawn as four columns of node cards with one line per condition.
 * Used by pipeline.html. It knows nothing about any particular node: it draws whatever tree it is given.
 *
 *   var tv = TreeView(host, { onSelect: function (id) {} });
 *   tv.render(tree);                       // build the cards
 *   tv.update(describe, edgeClass, sel);   // describe(node) -> {cls, val};  edgeClass(edge) -> 'met' | 'unmet' | ''
 *   tv.pulse(id);
 *   TreeView.describe(tree, node, run)     // the default card content for a tree-based run
 */
function TreeView(host, opts) {
  'use strict';
  opts = opts || {};
  var NS = 'http://www.w3.org/2000/svg', tree = null, cards = {}, paths = [], svg = null, selected = null;
  var DEFAULT_STAGES = [{ id: 1, name: 'Measurement', hint: 'Measured on the CT' }, { id: 2, name: 'EHR retrieval', hint: 'Found in the record before the CT' },
    { id: 3, name: 'Reasoning', hint: 'Questions answered from Stage 1 and 2' }, { id: 4, name: 'Action', hint: 'Orders and referrals to suggest' }];
  function esc(s) { return String(s === undefined || s === null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }

  function render(t) {
    tree = t; cards = {}; paths = [];
    host.innerHTML = ''; host.classList.add('tree');
    svg = document.createElementNS(NS, 'svg'); svg.setAttribute('class', 'edges'); host.appendChild(svg);
    var stages = (tree.stages && tree.stages.length === 4) ? tree.stages : DEFAULT_STAGES;
    [1, 2, 3, 4].forEach(function (st, k) {
      var col = document.createElement('div'); col.className = 'col'; col.dataset.stage = st;
      var nodes = P2P.nodesOf(tree, st, st);
      col.innerHTML = '<div class="colhead"><b><small>STAGE ' + st + '</small>' + esc(stages[k].name) + '<em>' + nodes.length + '</em></b><span>' + esc(stages[k].hint) + '</span></div><div class="lane"></div>';
      nodes.forEach(function (n) {
        var el = document.createElement('div'); el.className = 'node s' + st; el.dataset.id = n.id;
        el.innerHTML = '<div class="lab">' + (n.kind ? '<span class="chip ' + esc(n.kind) + '">' + esc(n.kind) + '</span> ' : '') + esc(n.label) + '</div><div class="val"></div>';
        el.addEventListener('click', function (e) { e.stopPropagation(); if (opts.onSelect) opts.onSelect(n.id); });
        col.appendChild(el); cards[n.id] = el;
      });
      host.appendChild(col);
    });
    P2P.edges(tree).forEach(function (e) {
      if (!cards[e.from] || !cards[e.to]) return;
      var p = document.createElementNS(NS, 'path'); svg.appendChild(p); paths.push({ e: e, el: p });
    });
    layout();
  }

  /* one curve per condition; a line that skips a column runs over the lane above that column's cards */
  function layout() {
    if (!tree) return;
    var box = host.getBoundingClientRect(), ids = P2P.byId(tree), cols = {}, order = {};
    host.querySelectorAll('.col').forEach(function (c) { var r = c.getBoundingClientRect(), l = c.querySelector('.lane').getBoundingClientRect(); cols[c.dataset.stage] = { l: r.left - box.left, r: r.right - box.left, lane: l.top - box.top + l.height / 2 }; });
    [1, 2, 3, 4].forEach(function (st) { P2P.nodesOf(tree, st, st).forEach(function (n, i) { order[n.id] = i; }); });
    function rect(id) { var r = cards[id].getBoundingClientRect(); return { l: r.left - box.left, r: r.right - box.left, y: r.top - box.top + r.height / 2, h: r.height }; }
    paths.forEach(function (p) {
      var a = rect(p.e.from), b = rect(p.e.to), sa = ids[p.e.from].stage, sb = ids[p.e.to].stage, d;
      if (sa === sb) {                                    // same stage: loop out on the right-hand side
        var x = a.r, y1 = a.y + Math.min(8, a.h / 4), y2 = b.y - Math.min(8, b.h / 4), out = 16 + Math.min(22, Math.abs(y2 - y1) / 9);
        d = 'M' + x + ',' + y1 + ' C' + (x + out) + ',' + y1 + ' ' + (x + out) + ',' + y2 + ' ' + x + ',' + y2;
      } else if (sb - sa === 1) {
        var g = (b.l - a.r) * 0.55;
        d = 'M' + a.r + ',' + a.y + ' C' + (a.r + g) + ',' + a.y + ' ' + (b.l - g) + ',' + b.y + ' ' + b.l + ',' + b.y;
      } else {                                            // skips one or two columns
        var first = cols[sa + 1], last = cols[sb - 1], ly = first.lane + ((order[p.e.from] % 5) - 2) * 3, xa = first.l - 4, xb = last.r + 4, g2 = (first.l - a.r) * 0.6;
        d = 'M' + a.r + ',' + a.y + ' C' + (a.r + g2) + ',' + a.y + ' ' + (xa - g2) + ',' + ly + ' ' + xa + ',' + ly + ' L' + xb + ',' + ly +
            ' C' + (xb + g2) + ',' + ly + ' ' + (b.l - g2) + ',' + b.y + ' ' + b.l + ',' + b.y;
      }
      p.el.setAttribute('d', d);
    });
  }

  function update(describe, edgeClass, sel) {
    if (!tree) return;
    selected = sel === undefined ? selected : sel;
    tree.nodes.forEach(function (n) {
      var el = cards[n.id]; if (!el) return;
      var d = describe ? describe(n) : { cls: '', val: '' };
      var cls = 'node s' + n.stage + (d.cls ? ' ' + d.cls : '') + (n.id === selected ? ' sel' : '') + (el.classList.contains('pulse') ? ' pulse' : '');
      if (el.className !== cls) el.className = cls;
      var v = el.querySelector('.val'); if (v.innerHTML !== d.val) v.innerHTML = d.val || '';
    });
    paths.forEach(function (p) {
      var c = edgeClass ? edgeClass(p.e) || '' : '';
      if (selected) c += (p.e.from === selected || p.e.to === selected) ? ' hot' : ' dim';
      if (p.el.getAttribute('class') !== c) p.el.setAttribute('class', c);
      if (c.indexOf('hot') >= 0 || c.indexOf('met') === 0) svg.appendChild(p.el);     // draw active lines on top
    });
  }
  function pulse(id) { var el = cards[id]; if (!el) return; el.classList.remove('pulse'); void el.offsetWidth; el.classList.add('pulse'); setTimeout(function () { el.classList.remove('pulse'); }, 750); }

  var ro = window.ResizeObserver ? new ResizeObserver(layout) : null;
  if (ro) ro.observe(host); else window.addEventListener('resize', layout);
  return { render: render, update: update, layout: layout, pulse: pulse, card: function (id) { return cards[id]; } };
}

/* Default card content for a tree-based run: {cls, val} for one node. */
TreeView.describe = function (tree, n, run) {
  'use strict';
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  if (n.stage <= 2) {
    var v = run.values[n.id] || { found: false }, text = P2P.valueText(n, v), extra = '';
    var region = (n.source || {}).region;
    if (v.found && region && P2P.THRESHOLDS_MM[region] && typeof v.value === 'number') {
      var c = P2P.classify(region, v.value); extra = ' <span class="chip ' + (c === 'normal' ? 'yes' : 'warn') + '">' + c + '</span>';
    } else if (v.evidence) extra = ' <span class="ev">' + esc(v.evidence.time.slice(0, 10)) + '</span>';
    else if (!v.found && v.earlier) extra = ' <span class="ev">last ' + esc(v.earlier.time.slice(0, 10)) + ', outside the window</span>';
    return { cls: v.found ? 'on' : 'off', val: '<span>' + esc(text) + '</span>' + extra + (v.what_if ? ' <span class="wi">WHAT-IF</span>' : '') };
  }
  var r = run.results[n.id] || { value: false };
  if (n.kind === 'result') return TreeView.resultCard(r.value);
  if (r.mode === 'manual') return { cls: 'off', val: '<span class="chip no">unselected · clinician discretion</span>' };
  if (n.kind === 'routing') return { cls: r.value ? 'on' : 'off', val: '<span class="chip ' + (r.value ? 'yes' : 'no') + '">' + (r.value ? 'indicated' : 'not indicated') + '</span>' };
  if (n.stage === 3) return { cls: r.value ? 'on' : 'off', val: '<span class="chip ' + (r.value ? 'yes' : 'no') + '">' + (r.value ? 'yes' : 'no') + '</span>' };
  return { cls: r.value ? 'on' : 'off', val: r.value ? '<span class="chip warn">suggested</span>' : '<span class="chip no">not suggested</span>' };
};
TreeView.resultCard = function (selected) {
  return { cls: selected ? 'on outcome' : 'off', val: selected ? '<span class="chip yes">Selected</span>' : '<span class="chip no">Unselected</span>' };
};
/* Lines: met conditions in colour, the rest dashed. */
TreeView.edgeClass = function (run) {
  'use strict';
  return function (e) { var r = run.results[e.to]; if (!r || !r.conditions[e.k]) return ''; return r.conditions[e.k].met ? 'met' : 'unmet'; };
};
