    (function () {
      'use strict';
      var DEMOS = JSON.parse(document.getElementById('demo-specs').textContent);
      var params = new URLSearchParams(window.location.search);
      var speedParam = params.get('speed');
      var instances = {};
      var grid = document.getElementById('demo-grid');
      var logEl = document.getElementById('demo-log');
      var summaryEl = document.getElementById('demo-summary');

      function log(text) {
        var li = document.createElement('li');
        li.textContent = text;
        logEl.appendChild(li);
      }
      function itemsOf(host) {
        // logical item order (data-index), independent of layout order (buckets, stack tray)
        var nodes = Array.prototype.slice.call(host.querySelectorAll('[data-viz-item]'));
        nodes.sort(function (a, b) {
          return Number(a.getAttribute('data-index')) - Number(b.getAttribute('data-index'));
        });
        return nodes.map(function (node) { return node.getAttribute('data-value'); });
      }
      function options() {
        if (speedParam !== null && speedParam !== '' && !isNaN(Number(speedParam))) return { speed: Number(speedParam) };
        return {};
      }
      function setCardState(card, state, key) {
        card.setAttribute('data-state', state);
        if (key !== undefined && key !== null) card.setAttribute('data-last-key', key);
      }
      function snapshot(demo) {
        var host = demo._host;
        var root = host.querySelector('[data-viz-root]');
        var ptrs = {};
        Array.prototype.forEach.call(host.querySelectorAll('[data-viz-pointer]'), function (node) {
          ptrs[node.getAttribute('data-viz-pointer')] = node.getAttribute('data-pointer-value');
        });
        return {
          structure: root ? root.getAttribute('data-structure') : null,
          key: demo._card.getAttribute('data-last-key') || null,
          state: demo._card.getAttribute('data-state') || null,
          playing: root ? root.getAttribute('data-playing') : null,
          option: root ? root.getAttribute('data-option') : null,
          touched: root ? root.getAttribute('data-touched') : null,
          items: itemsOf(host),
          pointers: ptrs
        };
      }
      function updateSummary() {
        var out = {};
        DEMOS.forEach(function (demo) { out[demo.id] = snapshot(demo); });
        summaryEl.textContent = JSON.stringify(out);
        return out;
      }

      DEMOS.forEach(function (demo) {
        var card = document.createElement('article');
        card.className = 'demo-card';
        card.setAttribute('data-demo', demo.id);
        card.setAttribute('data-state', 'idle');

        var head = document.createElement('div');
        head.className = 'demo-card-head';
        var h2 = document.createElement('h2');
        h2.textContent = demo.title;
        head.appendChild(h2);
        var chip = document.createElement('span');
        chip.className = 'demo-chip';
        chip.textContent = 'start: ' + demo.spec.items.length + ' items';
        head.appendChild(chip);
        card.appendChild(head);

        var note = document.createElement('p');
        note.className = 'demo-note';
        note.textContent = demo.note;
        card.appendChild(note);

        var host = document.createElement('div');
        host.className = 'demo-host';
        host.id = 'viz-' + demo.id;
        host.setAttribute('data-demo-host', demo.id);
        card.appendChild(host);

        var bar = document.createElement('div');
        bar.className = 'demo-buttons';
        var keys = Object.keys(demo.spec.outcomes || {});
        keys.forEach(function (key) {
          var btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'demo-btn demo-btn--play';
          btn.setAttribute('data-play', key);
          btn.setAttribute('data-demo-key', demo.id);
          btn.textContent = '▶ Play ' + key;
          btn.addEventListener('click', function () { playOne(demo, key); });
          bar.appendChild(btn);
        });
        var pulse = document.createElement('button');
        pulse.type = 'button';
        pulse.className = 'demo-btn';
        pulse.setAttribute('data-pulse', 'C');
        pulse.textContent = 'Pulse C (no outcome)';
        pulse.addEventListener('click', function () { playOne(demo, 'C'); });
        bar.appendChild(pulse);

        var reset = document.createElement('button');
        reset.type = 'button';
        reset.className = 'demo-btn';
        reset.textContent = '⟲ Reset';
        reset.addEventListener('click', function () {
          instances[demo.id].render(demo.spec);
          setCardState(card, 'idle', '');
          updateSummary();
        });
        bar.appendChild(reset);
        card.appendChild(bar);
        grid.appendChild(card);

        demo._card = card;
        demo._host = host;
        var inst = window.DSDSViz.create(host, options());
        inst.render(demo.spec);
        instances[demo.id] = inst;
      });

      function playOne(demo, key) {
        var card = demo._card;
        var host = demo._host;
        setCardState(card, 'playing', key);
        var started = instances[demo.id].play(demo.spec, key);
        return Promise.resolve(started).then(function (res) {
          var status = res && res.status ? res.status : 'done';
          setCardState(card, status, key);
          host.setAttribute('data-last-status', status);
          var cost = res && res.cost ? (typeof res.cost === 'string' ? res.cost : (res.cost.label || '')) : '';
          log(demo.title + ' · option ' + key + ' → ' + status + ' · [' + itemsOf(host).join(' ') + ']' + (cost ? ' · ' + cost : ''));
          updateSummary();
          return res;
        });
      }

      function playAll(key, force) {
        logEl.innerHTML = '';
        return Promise.all(DEMOS.map(function (demo) {
          var keys = Object.keys(demo.spec.outcomes || {});
          var k = !force && key && Object.prototype.hasOwnProperty.call(demo.spec.outcomes || {}, key) ? key : (force ? key : keys[0]);
          return playOne(demo, k);
        }));
      }

      document.getElementById('play-all').addEventListener('click', function () {
        playAll(params.get('key') || 'A');
      });
      document.getElementById('reset-all').addEventListener('click', function () {
        DEMOS.forEach(function (demo) {
          instances[demo.id].render(demo.spec);
          setCardState(demo._card, 'idle', '');
        });
        logEl.innerHTML = '';
        updateSummary();
      });

      window.__dsdsVizDemo = {
        demos: DEMOS,
        instances: instances,
        playOne: playOne,
        playAll: playAll,
        snapshot: updateSummary
      };

      if (params.has('autoplay')) {
        var autoKey = params.get('key') || 'A';
        document.documentElement.setAttribute('data-demo-state', 'playing');
        // ?missing=1 forces the requested key even when no outcome exists (pulse path).
        playAll(autoKey, params.has('missing')).then(function () {
          updateSummary();
          document.documentElement.setAttribute('data-demo-state', 'done');
        });
      } else {
        updateSummary();
      }
    })();
