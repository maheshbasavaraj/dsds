/*!
 * DSDS Visualizer - window.DSDSViz
 * Plain DOM/SVG, no dependencies, no build step. Works offline.
 *
 *   var inst = window.DSDSViz.create(hostEl);
 *   inst.render(vizSpec);          // draw items, touched indices, pointers for one of 6 structures
 *   inst.play(vizSpec, "B");       // animate spec -> spec.outcomes["B"].after, resolves when done
 *   inst.destroy();                // clear hostEl
 *
 * Viz spec (all fields optional at the UI layer):
 *   { structure, op, n, items[], pointers{}, touched[], cost{label,ops,unit}|string,
 *     code[], buckets?, outcomes: { "A": { after: { items[], pointers{} }, ops, cost } } }
 *
 * play() resolves to
 *   { key, structure, status, changed, items, pointers, cost, ops }
 * where status is
 *   "played"    - an outcome for that key exists and its after state is now on screen
 *                 (changed:false when the outcome leaves items/pointers untouched: the
 *                 touched items pulse and the outcome's cost/ops are still returned)
 *   "pulsed"    - no outcome for that key: touched items pulse, state is unchanged
 *   "cancelled" - render(), play() or destroy() was called before this play finished
 * Calling render(), play() or destroy() while an animation runs resolves the earlier promise
 * with status "cancelled".
 *
 * Pointer conventions: size/top/front/rear/head/tail/root/bucket/capacity. An integer
 * pointer marks that index (out-of-range becomes a "ghost" chip); hashmap "bucket" names
 * the bucket row to highlight and the first touched entry is drawn there; array
 * "capacity" > items.length draws dashed spare slots; missing stack/queue/list pointers
 * get sensible defaults (top, front/rear, head).
 */
(function (global) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var STRUCTURES = ['array', 'linked_list', 'stack', 'queue', 'hashmap', 'heap'];
  var LABELS = {
    array: 'ARRAY',
    linked_list: 'LINKED LIST',
    stack: 'STACK',
    queue: 'QUEUE',
    hashmap: 'HASH MAP',
    heap: 'HEAP'
  };
  var DEFAULT_BUCKETS = 5;

  // Animation timings in ms at speed 1 (scaled by options.speed).
  var T = { beat: 340, grow: 560, leave: 420, settle: 380, morph: 560, pointers: 380, pulse: 950 };

  var uid = 0;

  // ------------------------------------------------------------------ tiny helpers

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (var k in attrs) {
        if (Object.prototype.hasOwnProperty.call(attrs, k) && attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      }
    }
    return node;
  }

  function svgText(tag, attrs, text) {
    var node = svgEl(tag, attrs);
    node.textContent = text;
    return node;
  }

  function isObj(v) {
    return !!v && typeof v === 'object' && !Array.isArray(v);
  }

  function toInt(value) {
    if (typeof value === 'number' && isFinite(value)) return Math.trunc(value);
    if (typeof value === 'string' && /^-?\d+$/.test(value.trim())) return parseInt(value.trim(), 10);
    return null;
  }

  function range(a, b) {
    var out = [];
    for (var i = a; i < b; i++) out.push(i);
    return out;
  }

  function has(arr, value) {
    return !!arr && arr.indexOf(value) !== -1;
  }

  function displayValue(value) {
    return value === '' || value === null || value === undefined ? '\u00b7' : String(value);
  }

  function cleanItems(raw) {
    if (!Array.isArray(raw)) return [];
    return raw.map(function (v) {
      if (v === null || v === undefined) return '';
      if (typeof v === 'object') {
        if (v.label !== undefined) return String(v.label);
        try { return JSON.stringify(v); } catch (e) { return ''; }
      }
      return String(v);
    });
  }

  function clampTouched(raw, len) {
    if (!Array.isArray(raw)) return [];
    var out = [];
    raw.forEach(function (v) {
      var i = toInt(v);
      if (i !== null && i >= 0 && i < len && out.indexOf(i) === -1) out.push(i);
    });
    out.sort(function (a, b) { return a - b; });
    return out;
  }

  function normalizeStructure(s) {
    var v = String(s === undefined || s === null ? 'array' : s).trim().toLowerCase().replace(/[\s-]+/g, '_');
    if (v === 'linkedlist' || v === 'nodes' || v === 'chain') v = 'linked_list';
    if (v === 'hash' || v === 'map' || v === 'hash_map' || v === 'dictionary' || v === 'dict' || v === 'hash_table') v = 'hashmap';
    if (v === 'priority_queue' || v === 'binary_heap' || v === 'tree' || v === 'minheap' || v === 'maxheap') v = 'heap';
    if (v === 'arraylist' || v === 'arrays' || v === 'list_array') v = 'array';
    return STRUCTURES.indexOf(v) === -1 ? 'array' : v;
  }

  function normalizeCost(raw) {
    if (!raw) return { label: '', ops: null, unit: '' };
    if (typeof raw === 'string') return { label: raw, ops: null, unit: '' };
    if (isObj(raw)) {
      return {
        label: raw.label !== undefined && raw.label !== null ? String(raw.label) : '',
        ops: raw.ops !== undefined && raw.ops !== null && raw.ops !== '' && isFinite(Number(raw.ops)) ? Number(raw.ops) : null,
        unit: raw.unit ? String(raw.unit) : ''
      };
    }
    return { label: '', ops: null, unit: '' };
  }

  function plural(unit, n) {
    if (Number(n) === 1 && /s$/.test(unit)) return unit.slice(0, -1);
    return unit;
  }

  function costText(cost) {
    if (!cost) return '';
    var parts = [];
    if (cost.label) parts.push(cost.label);
    if (cost.ops !== null && cost.ops !== undefined) parts.push(cost.ops + (cost.unit ? ' ' + plural(cost.unit, cost.ops) : ' ops'));
    return parts.join(' \u00b7 ');
  }

  function outcomeNote(outcome, unit) {
    if (!isObj(outcome)) return '';
    var label = '';
    if (typeof outcome.cost === 'string') label = outcome.cost;
    else if (isObj(outcome.cost) && outcome.cost.label) label = String(outcome.cost.label);
    var parts = [];
    if (label) parts.push(label);
    if (outcome.ops !== undefined && outcome.ops !== null && outcome.ops !== '') {
      parts.push(outcome.ops + (unit ? ' ' + plural(unit, outcome.ops) : ' ops'));
    }
    return parts.join(' \u00b7 ');
  }

  function prefersReducedMotion() {
    try {
      return !!(global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (e) {
      return false;
    }
  }

  // Deterministic string hash used to place hash-map entries into buckets.
  function bucketOf(value, nb) {
    var s = String(value === null || value === undefined ? '' : value);
    var h = 0;
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    var n = toInt(nb);
    if (n === null || n < 1) n = DEFAULT_BUCKETS;
    return h % n;
  }

  // ------------------------------------------------------------------ spec + state

  function makeState(base, patch) {
    var s = {
      structure: base.structure,
      op: base.op || '',
      n: base.n,
      items: base.items || [],
      pointers: base.pointers || {},
      touched: base.touched || [],
      cost: base.cost || { label: '', ops: null, unit: '' },
      code: base.code || [],
      outcomes: base.outcomes || {},
      buckets: base.buckets || DEFAULT_BUCKETS,
      capacity: base.capacity || 0,
      flags: { entering: [], leaving: [], changed: [] },
      pointerChanged: {}
    };
    if (patch) {
      for (var k in patch) {
        if (Object.prototype.hasOwnProperty.call(patch, k)) s[k] = patch[k];
      }
    }
    s.touched = clampTouched(s.touched, s.items.length);
    return s;
  }

  function normalizeSpec(raw) {
    var spec = isObj(raw) ? raw : {};
    var items = cleanItems(spec.items);
    var n = toInt(spec.n);
    var buckets = toInt(spec.buckets);
    var structure = normalizeStructure(spec.structure);
    var pointers = isObj(spec.pointers) ? spec.pointers : {};
    var outcomes = isObj(spec.outcomes) ? spec.outcomes : {};
    var op = '';
    if (spec.op !== undefined && spec.op !== null && String(spec.op) !== '') op = String(spec.op);
    else if (spec.operation !== undefined && spec.operation !== null) op = String(spec.operation);
    // The table size is rarely spelled out in a payload; keep every bucket index the
    // spec or any outcome points at inside the rendered table.
    if (buckets === null && structure === 'hashmap') {
      var highest = -1;
      [pointers].concat(Object.keys(outcomes).map(function (k) {
        var o = outcomes[k];
        return o && isObj(o.after) && isObj(o.after.pointers) ? o.after.pointers : {};
      })).forEach(function (p) {
        var b = toInt(p.bucket);
        if (b !== null && b > highest) highest = b;
      });
      if (highest >= DEFAULT_BUCKETS && highest < 16) buckets = highest + 1;
    }
    // Array payloads may carry a capacity pointer (allocated slots > size): draw the
    // spare slots so size vs capacity is visible.
    var capacity = 0;
    if (structure === 'array') {
      var capRaw = toInt(pointers.capacity);
      if (capRaw !== null && capRaw > 0) capacity = Math.min(capRaw, 64);
    }
    return makeState({
      structure: structure,
      op: op,
      n: n !== null ? n : items.length,
      items: items,
      pointers: pointers,
      touched: Array.isArray(spec.touched) ? spec.touched : [],
      cost: normalizeCost(spec.cost),
      code: Array.isArray(spec.code) ? spec.code : [],
      outcomes: outcomes,
      buckets: buckets !== null && buckets >= 1 && buckets <= 16 ? buckets : DEFAULT_BUCKETS,
      capacity: capacity
    });
  }

  function lookupOutcome(outcomes, key) {
    if (!isObj(outcomes) || !key) return null;
    if (Object.prototype.hasOwnProperty.call(outcomes, key)) {
      return isObj(outcomes[key]) ? outcomes[key] : null;
    }
    var up = key.toUpperCase();
    var keys = Object.keys(outcomes);
    for (var i = 0; i < keys.length; i++) {
      if (keys[i].toUpperCase() === up) return isObj(outcomes[keys[i]]) ? outcomes[keys[i]] : null;
    }
    return null;
  }

  function diffPointerKeys(a, b) {
    var changed = [];
    var seen = {};
    [a || {}, b || {}].forEach(function (obj) {
      Object.keys(obj).forEach(function (name) {
        if (seen[name]) return;
        seen[name] = true;
        var left = a && Object.prototype.hasOwnProperty.call(a, name) ? a[name] : undefined;
        var right = b && Object.prototype.hasOwnProperty.call(b, name) ? b[name] : undefined;
        if (String(left) !== String(right)) changed.push(name);
      });
    });
    return changed;
  }

  // ------------------------------------------------------------------ pointers

  function makePointer(name, value, items, structure, buckets) {
    var idx = toInt(value);
    if (name === 'size' && idx !== null) {
      return { name: name, raw: value, index: null, kind: 'stat', text: 'size ' + idx };
    }
    if (structure === 'hashmap' && name === 'bucket') {
      if (idx !== null) {
        return { name: name, raw: value, index: idx, kind: 'bucket', text: 'bucket ' + idx };
      }
      if (typeof value === 'string' && value !== '') {
        var b = bucketOf(value, buckets);
        return { name: name, raw: value, index: b, kind: 'bucket', text: 'bucket ' + b };
      }
      if (value === null || value === undefined) {
        return { name: name, raw: value, index: null, kind: 'ghost', text: 'bucket null' };
      }
    }
    if (structure === 'array' && name === 'capacity' && idx !== null) {
      // capacity is drawn as spare dashed slots, so the chip is a plain stat
      return { name: name, raw: value, index: null, kind: 'stat', text: 'capacity ' + idx };
    }
    if (idx !== null) {
      if (idx >= 0 && idx < items.length) {
        return { name: name, raw: value, index: idx, kind: 'index', text: name + ' ' + idx };
      }
      return { name: name, raw: value, index: idx, kind: 'ghost', text: name + ' ' + idx };
    }
    if (typeof value === 'string') {
      var pos = items.indexOf(value);
      if (pos !== -1 && name !== 'size') {
        return { name: name, raw: value, index: pos, kind: 'index', text: name + ' ' + pos };
      }
      return { name: name, raw: value, index: null, kind: 'text', text: name + ' ' + value };
    }
    if (value === null || value === undefined) {
      return { name: name, raw: value, index: null, kind: 'ghost', text: name + ' null' };
    }
    return { name: name, raw: value, index: null, kind: 'text', text: name + ' ' + String(value) };
  }

  // Spec pointers first; then implicit hints so a stack/queue/list still reads correctly
  // when the spec leaves them out. `size` is always shown.
  function collectPointers(state) {
    var items = state.items;
    var structure = state.structure;
    var raw = state.pointers || {};
    var out = [];
    var seen = {};
    Object.keys(raw).forEach(function (name) {
      out.push(makePointer(name, raw[name], items, structure, state.buckets));
      seen[name] = true;
    });
    function implicit(name, value) {
      if (seen[name]) return;
      seen[name] = true;
      out.push(makePointer(name, value, items, structure, state.buckets));
    }
    if (structure === 'stack') implicit('top', items.length ? items.length - 1 : -1);
    if (structure === 'queue' && items.length) {
      implicit('front', 0);
      implicit('rear', items.length - 1);
    }
    if (structure === 'linked_list' && items.length) implicit('head', 0);
    implicit('size', items.length);
    return out;
  }

  function ptrChip(p, extraClass, moved) {
    var chip = el('span', 'dsds-viz__ptr' + (extraClass ? ' ' + extraClass : '') + (moved ? ' is-moved' : ''), p.text);
    chip.setAttribute('data-viz-pointer', p.name);
    chip.setAttribute('data-pointer-value', p.raw === null || p.raw === undefined ? '' : String(p.raw));
    return chip;
  }

  function itemClass(state, i) {
    var f = state.flags || {};
    var cls = '';
    if (has(state.touched, i)) cls += ' is-touched';
    if (has(f.changed, i)) cls += ' is-changed';
    if (has(f.entering, i)) cls += ' is-entering';
    if (has(f.leaving, i)) cls += ' is-leaving';
    return cls;
  }

  // ------------------------------------------------------------------ renderers

  function buildHead(state) {
    var head = el('div', 'dsds-viz__head');
    head.appendChild(el('span', 'dsds-viz__tag', LABELS[state.structure] || state.structure));
    if (state.op) head.appendChild(el('span', 'dsds-viz__op', state.op));
    head.appendChild(el('span', 'dsds-viz__spacer'));
    head.appendChild(el('span', 'dsds-viz__n', 'n = ' + state.n));
    var ct = costText(state.cost);
    if (ct) head.appendChild(el('span', 'dsds-viz__cost', ct));
    return head;
  }

  function buildFoot(ptrs, status, pointerChanged) {
    var foot = el('div', 'dsds-viz__foot');
    var st = el('span', 'dsds-viz__status', status || '');
    st.setAttribute('role', 'status');
    foot.appendChild(st);
    (ptrs || []).forEach(function (p) {
      if (p.kind === 'stat' || p.kind === 'text') {
        foot.appendChild(ptrChip(p, 'dsds-viz__ptr--stat', !!(pointerChanged && pointerChanged[p.name])));
      }
    });
    return foot;
  }

  function buildCells(state, ctx) {
    var row = el('div', 'dsds-viz__cells');
    var cap = state.structure === 'array' ? toInt(state.capacity) : null;
    var spare = cap !== null && cap > state.items.length ? Math.min(cap - state.items.length, 48) : 0;
    if (!state.items.length) {
      if (!spare) {
        row.appendChild(el('div', 'dsds-viz__blank', state.structure === 'queue' ? '(empty queue)' : '(empty array)'));
        return row;
      }
    }
    state.items.forEach(function (value, i) {
      var slot = el('div', 'dsds-viz__slot');
      (ctx.byIndex[i] || []).forEach(function (p) {
        slot.appendChild(ptrChip(p, 'dsds-viz__ptr--down', !!ctx.pointerChanged[p.name]));
      });
      slot.appendChild(el('span', 'dsds-viz__idx', String(i)));
      var cell = el('div', 'dsds-viz__cell' + itemClass(state, i), displayValue(value));
      cell.setAttribute('data-viz-item', '');
      cell.setAttribute('data-index', String(i));
      cell.setAttribute('data-value', value);
      cell.setAttribute('data-touched', has(state.touched, i) ? 'true' : 'false');
      if (value.length > 5) cell.setAttribute('title', value);
      slot.appendChild(cell);
      row.appendChild(slot);
    });
    // spare capacity slots: dashed, empty, still index-labelled
    for (var g = 0; g < spare; g++) {
      var idx = state.items.length + g;
      var gslot = el('div', 'dsds-viz__slot dsds-viz__slot--cap');
      gslot.appendChild(el('span', 'dsds-viz__idx', String(idx)));
      var gcell = el('div', 'dsds-viz__cell dsds-viz__cell--cap', '');
      gcell.setAttribute('data-viz-slot', 'empty');
      gcell.setAttribute('data-index', String(idx));
      gcell.setAttribute('title', 'free slot');
      gslot.appendChild(gcell);
      row.appendChild(gslot);
    }
    return row;
  }

  function stageArray(state, ctx) {
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--array');
    stage.setAttribute('aria-label', 'Array with ' + state.items.length + ' slots');
    stage.appendChild(buildCells(state, ctx));
    return stage;
  }

  function stageQueue(state, ctx) {
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--queue');
    stage.setAttribute('aria-label', 'Queue with ' + state.items.length + ' items');
    stage.appendChild(buildCells(state, ctx));
    stage.appendChild(el('div', 'dsds-viz__queue-line'));
    return stage;
  }

  function stageStack(state, ctx) {
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--stack');
    stage.setAttribute('aria-label', 'Stack with ' + state.items.length + ' items, top at index ' + (state.items.length - 1));
    var stack = el('div', 'dsds-viz__stack');
    var tray = el('div', 'dsds-viz__stack-traybox');
    if (!state.items.length) tray.appendChild(el('div', 'dsds-viz__blank', '(empty stack)'));
    // Rows stay in item order (index 0..n-1) so DOM order == spec.items order; CSS flips
    // the column so the highest index (the top) is drawn first.
    var rows = el('div', 'dsds-viz__stack-rows');
    for (var i = 0; i < state.items.length; i++) {
      var value = state.items[i];
      var row = el('div', 'dsds-viz__stack-row');
      row.setAttribute('data-stack-index', String(i));
      row.appendChild(el('span', 'dsds-viz__stack-pos', '#' + i));
      var cell = el('div', 'dsds-viz__cell' + itemClass(state, i), displayValue(value));
      cell.setAttribute('data-viz-item', '');
      cell.setAttribute('data-index', String(i));
      cell.setAttribute('data-value', value);
      cell.setAttribute('data-touched', has(state.touched, i) ? 'true' : 'false');
      cell.setAttribute('title', value);
      row.appendChild(cell);
      var pslot = el('div', 'dsds-viz__stack-ptrs');
      (ctx.byIndex[i] || []).forEach(function (p) {
        pslot.appendChild(ptrChip(p, 'dsds-viz__ptr--side', !!ctx.pointerChanged[p.name]));
      });
      row.appendChild(pslot);
      rows.appendChild(row);
    }
    tray.appendChild(rows);
    tray.appendChild(el('div', 'dsds-viz__stack-base'));
    stack.appendChild(tray);
    stage.appendChild(stack);
    return stage;
  }

  function svgPointerChip(svg, p, cx, baseY, moved) {
    var h = 18;
    var w = Math.max(34, p.text.length * 8 + 12);
    var x = cx - w / 2;
    var y = baseY - h;
    var g = svgEl('g', {
      'class': 'dsds-viz__svgptr' + (moved ? ' is-moved' : ''),
      'data-viz-pointer': p.name,
      'data-pointer-value': p.raw === null || p.raw === undefined ? '' : String(p.raw)
    });
    g.appendChild(svgEl('rect', { x: x, y: y, width: w, height: h, rx: 4, 'class': 'dsds-viz__svgptr-box' }));
    g.appendChild(svgText('text', { x: cx, y: y + 12.5, 'text-anchor': 'middle', 'class': 'dsds-viz__svgptr-text' }, p.text));
    g.appendChild(svgEl('path', {
      d: 'M' + (cx - 5) + ' ' + (y + h) + ' L' + (cx + 5) + ' ' + (y + h) + ' L' + cx + ' ' + (y + h + 6) + ' Z',
      'class': 'dsds-viz__svgptr-tri'
    }));
    svg.appendChild(g);
  }

  function stageLinkedList(state, ctx) {
    var items = state.items;
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--linked');
    stage.setAttribute('aria-label', 'Linked list: ' + (items.length ? items.map(displayValue).join(' then ') : 'empty'));
    var nodeW = 64, nodeH = 40, gap = 42, padX = 14, topY = 62;
    var H = topY + nodeH + 30;
    var W = Math.max(padX * 2 + items.length * (nodeW + gap), 240);
    var svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, 'class': 'dsds-viz__svg', 'aria-hidden': 'true', focusable: 'false' });
    svg.style.maxWidth = W + 'px';
    var markerId = 'dsds-arrow-' + (++uid);
    var defs = svgEl('defs');
    var marker = svgEl('marker', { id: markerId, viewBox: '0 0 10 10', refX: 8, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto-start-reverse' });
    marker.appendChild(svgEl('path', { d: 'M0 0 L10 5 L0 10 z', 'class': 'dsds-viz__arrowhead' }));
    defs.appendChild(marker);
    svg.appendChild(defs);
    if (!items.length) {
      svg.appendChild(svgText('text', { x: W / 2, y: H / 2 + 4, 'text-anchor': 'middle', 'class': 'dsds-viz__blank-text' }, '(empty list)  head = null'));
    }
    items.forEach(function (value, i) {
      var x = padX + i * (nodeW + gap);
      var midY = topY + nodeH / 2;
      if (i < items.length - 1) {
        svg.appendChild(svgEl('line', {
          x1: x + nodeW, y1: midY, x2: x + nodeW + gap - 4, y2: midY,
          'class': 'dsds-viz__link', 'marker-end': 'url(#' + markerId + ')'
        }));
      } else {
        svg.appendChild(svgEl('line', { x1: x + nodeW, y1: midY, x2: x + nodeW + gap - 14, y2: midY, 'class': 'dsds-viz__link' }));
        svg.appendChild(svgText('text', { x: x + nodeW + gap / 2 + 2, y: midY + 5, 'text-anchor': 'middle', 'class': 'dsds-viz__null' }, '\u2205'));
      }
      var g = svgEl('g', {
        'class': 'dsds-viz__node' + itemClass(state, i),
        'data-viz-item': '',
        'data-index': i,
        'data-value': value,
        'data-touched': has(state.touched, i) ? 'true' : 'false'
      });
      g.appendChild(svgEl('rect', { x: x, y: topY, width: nodeW, height: nodeH, rx: 6, 'class': 'dsds-viz__node-box' }));
      g.appendChild(svgText('text', { x: x + (nodeW - 18) / 2, y: topY + nodeH / 2 + 4, 'text-anchor': 'middle', 'class': 'dsds-viz__node-text' }, displayValue(value)));
      g.appendChild(svgEl('line', { x1: x + nodeW - 18, y1: topY + 3, x2: x + nodeW - 18, y2: topY + nodeH - 3, 'class': 'dsds-viz__node-sep' }));
      g.appendChild(svgEl('circle', { cx: x + nodeW - 9, cy: topY + nodeH / 2, r: 3.2, 'class': 'dsds-viz__node-dot' }));
      g.appendChild(svgText('text', { x: x + nodeW / 2, y: topY + nodeH + 15, 'text-anchor': 'middle', 'class': 'dsds-viz__idx--svg' }, String(i)));
      svg.appendChild(g);
      (ctx.byIndex[i] || []).forEach(function (p, k) {
        svgPointerChip(svg, p, x + nodeW / 2, topY - 8 - k * 24, !!ctx.pointerChanged[p.name]);
      });
    });
    stage.appendChild(svg);
    return stage;
  }

  function stageHashmap(state, ctx) {
    var nb = state.buckets;
    var items = state.items;
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--hashmap');
    stage.setAttribute('aria-label', 'Hash map with ' + items.length + ' entries in ' + nb + ' buckets');
    var chains = [];
    for (var b = 0; b < nb; b++) chains.push([]);
    var bucketPtr = null;
    ctx.ptrs.forEach(function (p) { if (p.kind === 'bucket') bucketPtr = p; });
    // Payloads rarely spell out which bucket each entry lives in. Hash the entries
    // ourselves, but when the payload names a bucket (pointers.bucket) put the first
    // touched entry there so the probe that is described is the probe being drawn.
    var named = bucketPtr && bucketPtr.index !== null && bucketPtr.index >= 0 && bucketPtr.index < nb ? bucketPtr.index : -1;
    var namedUsed = false;
    items.forEach(function (value, i) {
      var target = bucketOf(value, nb);
      if (named >= 0 && !namedUsed && has(state.touched, i)) { target = named; namedUsed = true; }
      chains[target].push({ value: value, index: i });
    });
    var table = el('div', 'dsds-viz__buckets');
    for (b = 0; b < nb; b++) {
      var row = el('div', 'dsds-viz__bucket');
      row.setAttribute('data-viz-bucket', String(b));
      var touchedHere = chains[b].some(function (entry) { return has(state.touched, entry.index); });
      if (touchedHere) row.className += ' has-touched';
      if (bucketPtr && bucketPtr.index === b) {
        row.className += ' is-pointed' + (ctx.pointerChanged.bucket ? ' is-moved' : '');
        row.appendChild(ptrChip(bucketPtr, 'dsds-viz__ptr--bucket', !!ctx.pointerChanged.bucket));
      }
      row.appendChild(el('span', 'dsds-viz__bucket-idx', String(b)));
      var chain = el('div', 'dsds-viz__bucket-chain');
      if (!chains[b].length) {
        chain.appendChild(el('span', 'dsds-viz__bucket-empty', '\u2205'));
      } else {
        chains[b].forEach(function (entry, k) {
          if (k) chain.appendChild(el('span', 'dsds-viz__chain-arrow', '\u2192'));
          var chip = el('span', 'dsds-viz__entry' + itemClass(state, entry.index), displayValue(entry.value));
          chip.setAttribute('data-viz-item', '');
          chip.setAttribute('data-index', String(entry.index));
          chip.setAttribute('data-value', entry.value);
          chip.setAttribute('data-bucket', String(b));
          chip.setAttribute('data-touched', has(state.touched, entry.index) ? 'true' : 'false');
          chain.appendChild(chip);
        });
      }
      row.appendChild(chain);
      table.appendChild(row);
    }
    stage.appendChild(table);
    stage.appendChild(el('div', 'dsds-viz__hash-note', 'bucket = hash(key) mod ' + nb));
    return stage;
  }

  function stageHeap(state, ctx) {
    var items = state.items;
    var n = items.length;
    var stage = el('div', 'dsds-viz__stage dsds-viz__stage--heap');
    stage.setAttribute('aria-label', 'Heap with ' + n + ' nodes');
    if (!n) {
      stage.appendChild(el('div', 'dsds-viz__blank', '(empty heap)'));
      return stage;
    }
    var depth = Math.floor(Math.log(n) / Math.LN2 + 1e-9);
    var levels = depth + 1;
    var slotW = 62, nodeW = 50, nodeH = 32, topPad = 46, levelH = 64;
    var slots = Math.pow(2, depth);
    var innerW = Math.max(slots * slotW, 236);
    var W = innerW + 28;
    var H = topPad + (levels - 1) * levelH + nodeH + 30;
    var svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, 'class': 'dsds-viz__svg', 'aria-hidden': 'true', focusable: 'false' });
    svg.style.maxWidth = W + 'px';
    function levelOf(i) { return Math.floor(Math.log(i + 1) / Math.LN2 + 1e-9); }
    function cx(i) {
      var lv = levelOf(i);
      var pos = i - (Math.pow(2, lv) - 1);
      var span = innerW / Math.pow(2, lv);
      return 14 + span * (pos + 0.5);
    }
    function topOf(i) { return topPad + levelOf(i) * levelH; }
    var i;
    for (i = 1; i < n; i++) {
      var parent = (i - 1) >> 1;
      svg.appendChild(svgEl('line', {
        x1: cx(parent), y1: topOf(parent) + nodeH, x2: cx(i), y2: topOf(i) - 2,
        'class': 'dsds-viz__link'
      }));
    }
    for (i = 0; i < n; i++) {
      var y = topOf(i);
      var g = svgEl('g', {
        'class': 'dsds-viz__heap-node' + itemClass(state, i),
        'data-viz-item': '',
        'data-index': i,
        'data-value': items[i],
        'data-touched': has(state.touched, i) ? 'true' : 'false'
      });
      g.appendChild(svgEl('rect', { x: cx(i) - nodeW / 2, y: y, width: nodeW, height: nodeH, rx: 7, 'class': 'dsds-viz__heap-box' }));
      g.appendChild(svgText('text', { x: cx(i), y: y + nodeH / 2 + 3.5, 'text-anchor': 'middle', 'class': 'dsds-viz__heap-text' }, displayValue(items[i])));
      svg.appendChild(g);
    }
    for (i = 0; i < n; i++) {
      // pointer chips go on top of every node, so draw them after all nodes
      (ctx.byIndex[i] || []).forEach(function (p, k) {
        svgPointerChip(svg, p, cx(i), topOf(i) - 4 - k * 24, !!ctx.pointerChanged[p.name]);
      });
    }
    stage.appendChild(svg);
    // heap == array: small mirror strip with index labels, keeps the array view visible
    var mirror = el('div', 'dsds-viz__mirror');
    mirror.setAttribute('aria-hidden', 'true');
    items.forEach(function (value, idx) {
      var m = el('div', 'dsds-viz__mirror-cell' + (has(state.touched, idx) ? ' is-touched' : ''));
      m.appendChild(el('span', 'dsds-viz__mirror-idx', String(idx)));
      m.appendChild(el('span', 'dsds-viz__mirror-val', displayValue(value)));
      mirror.appendChild(m);
    });
    stage.appendChild(mirror);
    return stage;
  }

  function buildStage(state, ctx) {
    var stage;
    switch (state.structure) {
      case 'linked_list': stage = stageLinkedList(state, ctx); break;
      case 'stack': stage = stageStack(state, ctx); break;
      case 'queue': stage = stageQueue(state, ctx); break;
      case 'hashmap': stage = stageHashmap(state, ctx); break;
      case 'heap': stage = stageHeap(state, ctx); break;
      default: stage = stageArray(state, ctx);
    }
    stage.setAttribute('role', 'group');
    var ghosts = ctx.ptrs.filter(function (p) { return p.kind === 'ghost'; });
    if (ghosts.length) {
      var row = el('div', 'dsds-viz__ghosts');
      ghosts.forEach(function (p) {
        row.appendChild(ptrChip(p, 'dsds-viz__ptr--ghost', !!ctx.pointerChanged[p.name]));
      });
      stage.insertBefore(row, stage.firstChild);
    }
    return stage;
  }

  // ------------------------------------------------------------------ play planning

  function planPlay(s0, outcome, key) {
    var label = key || '';
    var unit = s0.cost.unit || '';
    var prefix = label ? label + ' \u2192 ' : '';
    var note = outcomeNote(outcome, unit);
    var noteText = note ? ' \u00b7 ' + note : '';
    if (!isObj(outcome)) {
      return {
        mode: 'pulse', missing: true, key: label, phases: [], initial: s0, finalState: s0,
        initialStatus: 'no outcome for ' + (label || 'this option') + ' \u2014 pulsing the touched part',
        finalStatus: 'no outcome for ' + (label || 'this option') + ' \u2014 showing the current state'
      };
    }
    var after = isObj(outcome.after) ? outcome.after : {};
    var items1 = Array.isArray(after.items) ? cleanItems(after.items) : s0.items.slice();
    var pointers1 = isObj(after.pointers) ? after.pointers : s0.pointers;
    var s1 = makeState(s0, { items: items1, pointers: pointers1, flags: { entering: [], leaving: [], changed: [] }, pointerChanged: {} });
    var phases = [];
    var len0 = s0.items.length;
    var len1 = items1.length;
    var i;
    if (len1 > len0) {
      var k = len1 - len0;
      var m = 0;
      while (m < len0 && s0.items[m] === items1[m]) m++;
      var entering = range(m, m + k);
      var shifted = [];
      for (i = 0; i < len1; i++) {
        if (entering.indexOf(i) === -1 && (i >= len0 || s0.items[i] !== items1[i])) shifted.push(i);
      }
      phases.push({
        name: 'grow', ms: T.grow,
        state: makeState(s1, { pointers: s0.pointers, flags: { entering: entering, changed: shifted }, pointerChanged: {} }),
        status: prefix + 'adding ' + k + (k === 1 ? ' slot' : ' slots') + noteText
      });
    } else if (len1 < len0) {
      var k2 = len0 - len1;
      var m2 = 0;
      while (m2 < len1 && s0.items[m2] === items1[m2]) m2++;
      var leaving = range(m2, m2 + k2);
      phases.push({
        name: 'leave', ms: T.leave,
        state: makeState(s0, { flags: { leaving: leaving }, pointerChanged: {} }),
        status: prefix + 'removing ' + k2 + (k2 === 1 ? ' slot' : ' slots') + noteText
      });
      var changed2 = [];
      for (i = 0; i < len1; i++) if (s0.items[i] !== items1[i]) changed2.push(i);
      phases.push({
        name: 'settle', ms: T.settle,
        state: makeState(s1, { pointers: s0.pointers, flags: { changed: changed2 }, pointerChanged: {} }),
        status: prefix + (changed2.length ? 'closing the gap' : 'closing the gap') + noteText
      });
    } else {
      var changed3 = [];
      for (i = 0; i < len1; i++) if (s0.items[i] !== items1[i]) changed3.push(i);
      if (changed3.length) {
        phases.push({
          name: 'morph', ms: T.morph,
          state: makeState(s1, { pointers: s0.pointers, flags: { changed: changed3 }, pointerChanged: {} }),
          status: prefix + 'updating ' + changed3.length + (changed3.length === 1 ? ' slot' : ' slots') + noteText
        });
      }
    }
    var changedPtrs = diffPointerKeys(s0.pointers, pointers1);
    if (changedPtrs.length) {
      var pc = {};
      changedPtrs.forEach(function (name) { pc[name] = true; });
      phases.push({
        name: 'pointers', ms: T.pointers,
        state: makeState(s1, { flags: { entering: [], leaving: [], changed: [] }, pointerChanged: pc }),
        status: prefix + 'moving ' + changedPtrs.join(', ') + noteText
      });
    }
    if (!phases.length) {
      // The outcome exists but leaves items and pointers untouched (common for
      // read-only decisions): still a real answer, so flash the touched part, apply
      // the outcome's cost, and resolve as played with changed:false.
      return {
        mode: 'pulse', missing: false, key: label, phases: [], initial: s0, finalState: s1,
        initialStatus: prefix + 'nothing changes' + noteText,
        finalStatus: (label ? label + ' done' : 'done') + ' \u00b7 no change' + noteText
      };
    }
    return {
      mode: 'animate', missing: false, key: label, phases: phases, initial: s0, finalState: s1,
      initialStatus: prefix + 'start' + noteText,
      finalStatus: (label ? label + ' done' : 'done') + noteText
    };
  }

  // ------------------------------------------------------------------ instance

  function Viz(hostEl, options) {
    options = options || {};
    this.host = hostEl;
    this.root = null;
    this._token = 0;
    this._waiters = new Set();
    this._pending = null;
    this._speed = typeof options.speed === 'number' && options.speed >= 0 ? options.speed : 1;
    this._reduced = options.reducedMotion === true || (options.reducedMotion !== false && prefersReducedMotion());
    if (hostEl) hostEl.innerHTML = '';
  }

  Viz.prototype.render = function (spec) {
    this._cancel();
    var state = normalizeSpec(spec);
    this._paint(state, {
      playing: false,
      key: null,
      phase: 'idle',
      status: state.op ? state.op + ' \u00b7 ready' : 'ready'
    });
    return this;
  };

  Viz.prototype.play = function (spec, optionKey) {
    var self = this;
    this._cancel();
    var token = this._token;
    var s0 = normalizeSpec(spec);
    var key = optionKey === null || optionKey === undefined ? '' : String(optionKey);
    var outcome = lookupOutcome(s0.outcomes, key);
    var plan = planPlay(s0, outcome, key);
    this._paint(plan.initial, {
      playing: true,
      pulse: plan.mode === 'pulse',
      key: key,
      phase: plan.mode === 'pulse' ? 'pulse' : 'highlight',
      status: plan.initialStatus
    });
    var promise = new Promise(function (resolve) {
      self._pending = { resolve: resolve, key: key, token: token };
    });
    this._runPlan(plan, token).then(function (res) {
      if (!self._pending || self._pending.token !== token) return;
      var pending = self._pending;
      self._pending = null;
      if (res && res.cancelled) {
        pending.resolve({ key: key, structure: s0.structure, status: 'cancelled' });
        return;
      }
      self._paint(plan.finalState, {
        playing: false,
        done: true,
        key: key,
        phase: 'done',
        status: plan.finalStatus
      });
      pending.resolve({
        key: key,
        structure: s0.structure,
        status: plan.missing ? 'pulsed' : 'played',
        changed: plan.mode === 'animate',
        items: plan.finalState.items.slice(),
        pointers: plan.finalState.pointers,
        cost: outcome && outcome.cost !== undefined ? outcome.cost : null,
        ops: outcome && outcome.ops !== undefined ? outcome.ops : null
      });
    }, function () {
      if (!self._pending || self._pending.token !== token) return;
      var pending = self._pending;
      self._pending = null;
      pending.resolve({ key: key, structure: s0.structure, status: 'cancelled' });
    });
    return promise;
  };

  Viz.prototype.destroy = function () {
    this._cancel();
    if (this.root && this.root.parentNode) this.root.parentNode.removeChild(this.root);
    this.root = null;
    if (this.host) this.host.innerHTML = '';
  };

  Viz.prototype._runPlan = async function (plan, token) {
    var ok;
    if (plan.mode === 'pulse') {
      ok = await this._wait(T.pulse, token);
      return ok ? {} : { cancelled: true };
    }
    ok = await this._wait(T.beat, token);
    if (!ok) return { cancelled: true };
    for (var i = 0; i < plan.phases.length; i++) {
      var ph = plan.phases[i];
      if (token !== this._token) return { cancelled: true };
      this._paint(ph.state, {
        playing: true,
        key: plan.key,
        phase: ph.name,
        status: ph.status,
        pointerChanged: ph.state.pointerChanged
      });
      ok = await this._wait(ph.ms, token);
      if (!ok) return { cancelled: true };
    }
    return {};
  };

  Viz.prototype._wait = function (ms, token) {
    var self = this;
    return new Promise(function (resolve) {
      if (token !== self._token) { resolve(false); return; }
      if (self._reduced || self._speed <= 0 || ms <= 0) { resolve(true); return; }
      var entry = { done: false, resolve: resolve, timer: 0 };
      entry.timer = setTimeout(function () {
        if (entry.done) return;
        entry.done = true;
        self._waiters.delete(entry);
        resolve(token === self._token);
      }, Math.max(1, Math.round(ms * self._speed)));
      self._waiters.add(entry);
    });
  };

  Viz.prototype._cancel = function () {
    this._token++;
    var waiters = Array.from(this._waiters);
    this._waiters.clear();
    waiters.forEach(function (w) {
      if (w.done) return;
      w.done = true;
      clearTimeout(w.timer);
      w.resolve(false);
    });
    if (this._pending) {
      var p = this._pending;
      this._pending = null;
      p.resolve({ key: p.key, status: 'cancelled' });
    }
  };

  Viz.prototype._paint = function (state, opts) {
    if (!this.host) return;
    opts = opts || {};
    if (!this.root || this.root.parentNode !== this.host) {
      this.host.innerHTML = '';
      this.root = el('div', 'dsds-viz');
      this.host.appendChild(this.root);
    }
    var root = this.root;
    var cls = 'dsds-viz dsds-viz--' + state.structure;
    if (opts.playing) cls += ' is-playing';
    if (opts.pulse) cls += ' is-pulsing';
    if (opts.done) cls += ' is-done';
    root.className = cls;
    root.setAttribute('data-viz-root', '');
    root.setAttribute('data-structure', state.structure);
    root.setAttribute('data-op', state.op || '');
    root.setAttribute('data-n', String(state.n));
    root.setAttribute('data-item-count', String(state.items.length));
    root.setAttribute('data-touched', state.touched.join(','));
    root.setAttribute('data-playing', opts.playing ? 'true' : 'false');
    root.setAttribute('data-phase', opts.phase || (opts.done ? 'done' : 'idle'));
    if (opts.key !== null && opts.key !== undefined) root.setAttribute('data-option', String(opts.key));
    else root.removeAttribute('data-option');

    root.innerHTML = '';
    var ptrs = collectPointers(state);
    var ctx = { ptrs: ptrs, byIndex: {}, pointerChanged: opts.pointerChanged || state.pointerChanged || {} };
    ptrs.forEach(function (p) {
      if (p.kind === 'index') {
        (ctx.byIndex[p.index] = ctx.byIndex[p.index] || []).push(p);
      }
    });
    root.appendChild(buildHead(state));
    root.appendChild(buildStage(state, ctx));
    root.appendChild(buildFoot(ptrs, opts.status, ctx.pointerChanged));
  };

  function create(hostEl, options) {
    if (!hostEl || hostEl.nodeType !== 1) {
      throw new TypeError('DSDSViz.create(hostEl) needs a DOM element');
    }
    return new Viz(hostEl, options);
  }

  var DSDSViz = {
    version: '1.0.0',
    structures: STRUCTURES.slice(),
    create: create,
    bucketOf: bucketOf,
    labelFor: function (structure) { return LABELS[normalizeStructure(structure)]; }
  };

  global.DSDSViz = DSDSViz;
  if (typeof module === 'object' && module && module.exports) module.exports = DSDSViz;
})(typeof window !== 'undefined' ? window : globalThis);
