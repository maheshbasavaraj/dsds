"""Contract tests for the DSDS visualizer (viz.js / viz.css / viz-demo.html).

The JS/CSS is verified three ways:
  * textual checks that the public API and all six renderers exist (always),
  * the demo's JSON specs are parsed and validated against the viz-spec contract (always),
  * optional real-browser check: node --check and headless Chrome --dump-dom (skipped when
    node / Chrome is not installed).
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "dsds" / "web" / "static"
VIZ_JS = STATIC / "viz.js"
VIZ_CSS = STATIC / "viz.css"
DEMO_HTML = STATIC / "viz-demo.html"
DEMO_JS = STATIC / "viz-demo.js"

STRUCTURES = ["array", "linked_list", "stack", "queue", "hashmap", "heap"]
RENDERERS = {
    "array": "stageArray",
    "linked_list": "stageLinkedList",
    "stack": "stageStack",
    "queue": "stageQueue",
    "hashmap": "stageHashmap",
    "heap": "stageHeap",
}
CHROME_CANDIDATES = [
    Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
    Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
    Path("/usr/bin/google-chrome"),
    Path("/usr/bin/chromium"),
    Path("/usr/bin/chromium-browser"),
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _demo_specs() -> list[dict]:
    src = _read(DEMO_HTML)
    m = re.search(
        r'<script[^>]*id="demo-specs"[^>]*>(.*?)</script>',
        src,
        re.S,
    )
    assert m, "viz-demo.html must embed its sample specs in <script id='demo-specs' type='application/json'>"
    return json.loads(m.group(1))


def _chrome() -> Path | None:
    for cand in CHROME_CANDIDATES:
        if cand.exists():
            return cand
    return None


# --------------------------------------------------------------------------- files / API


def test_visualizer_files_exist_and_are_self_contained():
    for path in (VIZ_JS, VIZ_CSS, DEMO_HTML):
        assert path.exists(), f"missing {path.name}"
        assert path.stat().st_size > 2000, f"{path.name} looks like a stub"
    src = _read(VIZ_JS)
    assert "window.DSDSViz" in src, "viz.js must document/expose the window.DSDSViz global"
    assert "global.DSDSViz = DSDSViz" in src, "DSDSViz must be assigned to the window global"
    assert "module.exports = DSDSViz" in src, "optional CommonJS export should stay guarded"


def test_viz_js_exposes_create_render_play_destroy():
    src = _read(VIZ_JS)
    assert re.search(r"function create\(\s*hostEl", src), "create(hostEl) factory missing"
    assert "Viz.prototype.render = function" in src, "render() missing"
    assert "Viz.prototype.play = function" in src, "play() missing"
    assert "Viz.prototype.destroy = function" in src, "destroy() missing"
    assert "return new Viz(hostEl" in src
    assert "create: create" in src, "create must be exported on the DSDSViz object"
    # play() must return a Promise and resolve it explicitly
    play_body = src.split("Viz.prototype.play = function", 1)[1].split("Viz.prototype.destroy", 1)[0]
    assert "new Promise" in play_body, "play() must return a Promise"
    assert "pending.resolve(" in play_body, "play() must resolve its Promise when the animation ends"
    assert "return promise;" in play_body
    # render/play/destroy implementation markers
    assert "Viz.prototype._paint = function" in src
    assert "Viz.prototype._runPlan = async function" in src


def test_viz_js_supports_all_six_structures():
    src = _read(VIZ_JS)
    m = re.search(r"var STRUCTURES = \[(.*?)\];", src, re.S)
    assert m, "STRUCTURES list missing"
    listed = re.findall(r"'([a-z_]+)'", m.group(1))
    assert listed == STRUCTURES, f"expected the 6 contract structures, got {listed}"
    for structure, fn in RENDERERS.items():
        assert f"function {fn}(" in src, f"renderer for {structure} ({fn}) missing"
    for needle in ("data-viz-item", "data-viz-pointer", "is-touched", "createElementNS"):
        assert needle in src, f"viz.js should emit {needle}"
    assert "SVG_NS = 'http://www.w3.org/2000/svg'" in src, "SVG renderers must be namespace-aware"


def test_viz_js_has_no_framework_or_network_dependencies():
    src = _read(VIZ_JS)
    stripped = src.replace("http://www.w3.org/2000/svg", "")
    assert "http://" not in stripped and "https://" not in stripped, "viz.js must not fetch anything"
    assert not re.search(r"^\s*import\s", src, re.M), "viz.js must be a plain script, not an ES module"
    assert not re.search(r"^\s*export\s", src, re.M)
    lowered = src.lower()
    for banned in ("jsav", "react", "vue", "jquery", "d3.select", "fetch(", "xmlhttprequest", "cdn."):
        assert banned not in lowered, f"viz.js must stay dependency-free (found {banned!r})"
    assert "require(" not in src, "no runtime require() calls in viz.js"


def test_viz_css_matches_arcade_palette():
    css = _read(VIZ_CSS)
    for token in ("#141210", "#1e1b18", "#2a2520", "#d4a359", "#e6dfd3", "#5c5346", "Press Start 2P"):
        assert token.lower() in css.lower(), f"viz.css missing theme token {token}"
    assert ".dsds-viz.is-pulsing" in css, "pulse animation rule for missing outcomes missing"
    assert "prefers-reduced-motion" in css, "viz.css should respect reduced-motion"
    assert ".dsds-viz .is-touched" in css, "touched highlight rule missing"
    assert "@keyframes" in css, "play() animations need keyframes"


# --------------------------------------------------------------------------- demo page


def test_demo_links_local_viz_assets_only():
    src = _read(DEMO_HTML)
    demo_js = _read(DEMO_JS)
    assert '<link rel="stylesheet" href="./viz.css"' in src
    assert '<script src="./viz.js"></script>' in src
    assert '<script src="./viz-demo.js"></script>' in src, "item 90: demo script is an external file"
    assert "<script>" not in src, "item 90: no inline executable script in the demo page"
    assert "window.DSDSViz.create(" in demo_js, "demo must build instances with window.DSDSViz.create(host)"
    assert ".play(" in demo_js and ".render(" in demo_js, "demo must call render() and play()"
    script_srcs = re.findall(r'<script[^>]*\bsrc="([^"]+)"', src)
    assert script_srcs == ["./viz.js", "./viz-demo.js"], f"only local demo scripts may load, got {script_srcs}"
    for banned in ("fetch(", "XMLHttpRequest", 'type="module"'):
        assert banned not in src and banned not in demo_js, f"demo must work offline without {banned}"
    # buttons for both options of every structure plus a missing-outcome pulse button
    assert "data-play" in demo_js and "data-pulse" in demo_js


def test_demo_specs_cover_all_six_structures_and_match_contract():
    demos = _demo_specs()
    assert [d["id"] for d in demos] == STRUCTURES
    assert {d["spec"]["structure"] for d in demos} == set(STRUCTURES)
    for demo in demos:
        spec = demo["spec"]
        assert spec["structure"] == demo["id"]
        assert isinstance(spec["op"], str) and spec["op"], f"{demo['id']}: op missing"
        assert isinstance(spec["n"], int) and spec["n"] == len(spec["items"])
        assert spec["items"] and all(isinstance(v, str) for v in spec["items"]), f"{demo['id']}: items must be strings"
        assert isinstance(spec["pointers"], dict) and spec["pointers"], f"{demo['id']}: pointers missing"
        assert isinstance(spec["touched"], list) and spec["touched"], f"{demo['id']}: touched missing"
        assert all(isinstance(i, int) and 0 <= i < len(spec["items"]) for i in spec["touched"])
        assert spec["cost"]["label"] in {"O(1)", "O(n)", "O(log n)"}
        outcomes = spec["outcomes"]
        assert {"A", "B"} <= set(outcomes), f"{demo['id']}: expected demo options A and B"
        for key, outcome in outcomes.items():
            after = outcome["after"]
            assert isinstance(after["items"], list) and all(isinstance(v, str) for v in after["items"]), f"{demo['id']}.{key}"
            assert isinstance(after["pointers"], dict), f"{demo['id']}.{key}"
            assert isinstance(outcome["cost"], str) and outcome["cost"].startswith("O(")
            assert isinstance(outcome["ops"], int)
        # option A must actually change something so play() has something to animate
        after_a = outcomes["A"]["after"]
        assert after_a["items"] != spec["items"] or after_a["pointers"] != spec["pointers"], f"{demo['id']}: A is a no-op"


# --------------------------------------------------------------------------- real execution


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_viz_js_passes_node_syntax_check():
    proc = subprocess.run(
        ["node", "--check", str(VIZ_JS)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr


def _run_headless_demo(query: str, budget_ms: int = 9000, timeout: int = 120) -> str:
    chrome = _chrome()
    if chrome is None:
        pytest.skip("headless Chrome not installed")
    url = DEMO_HTML.resolve().as_uri() + "?" + query
    cmd = [
        str(chrome),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        f"--virtual-time-budget={budget_ms}",
        "--dump-dom",
        url,
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
    out = proc.stdout.decode("utf-8", errors="replace")
    assert "<html" in out, f"Chrome returned no DOM: {proc.stderr[:400]!r}"
    return out


def _summary_from_dump(dumped: str) -> dict:
    m = re.search(r'<pre id="demo-summary"[^>]*>(.*?)</pre>', dumped, re.S)
    assert m and m.group(1).strip(), "demo did not write its state snapshot"
    return json.loads(html.unescape(m.group(1)))


@pytest.mark.skipif(os.environ.get("DSDS_VIZ_NO_CHROME") == "1", reason="Chrome check disabled by env")
def test_headless_chrome_renders_all_six_and_plays_option_a():
    dumped = _run_headless_demo("autoplay=1&key=A&speed=0", budget_ms=4000)
    # render(): every structure root + all items + touched + pointer nodes exist in the DOM
    assert dumped.count("data-viz-root") >= 6
    for structure in STRUCTURES:
        assert f'data-structure="{structure}"' in dumped, f"{structure} root not rendered"
        assert f"dsds-viz--{structure}" in dumped
    assert dumped.count("data-viz-item") >= sum(
        len(d["spec"]["outcomes"]["A"]["after"]["items"]) for d in _demo_specs()
    ), "rendered item nodes are missing after play()"
    expected_pointers = sum(
        len(d["spec"]["outcomes"]["A"]["after"].get("pointers", {})) for d in _demo_specs()
    )
    assert dumped.count("data-viz-pointer") >= expected_pointers
    assert 'data-demo-state="done"' in dumped
    assert dumped.count("data-state=\"played\"") >= 6

    summary = _summary_from_dump(dumped)
    for demo in _demo_specs():
        sid = demo["id"]
        after = demo["spec"]["outcomes"]["A"]["after"]
        got = summary[sid]
        assert got["state"] == "played", f"{sid}: card state {got['state']}"
        assert got["playing"] == "false", f"{sid}: root still marked playing"
        assert got["key"] == "A"
        assert got["option"] == "A"
        assert got["items"] == after["items"], f"{sid}: items did not reach outcomes.A.after.items"
        for name, value in after["pointers"].items():
            assert got["pointers"].get(name) == str(value), f"{sid}: pointer {name} != {value} ({got['pointers']})"


@pytest.mark.skipif(os.environ.get("DSDS_VIZ_NO_CHROME") == "1", reason="Chrome check disabled by env")
def test_headless_chrome_timed_play_and_missing_outcome_pulse():
    # real animation path (timers under virtual time), option B everywhere
    dumped = _run_headless_demo("autoplay=1&key=B", budget_ms=9000)
    assert 'data-demo-state="done"' in dumped
    summary = _summary_from_dump(dumped)
    for demo in _demo_specs():
        sid = demo["id"]
        after = demo["spec"]["outcomes"]["B"]["after"]
        got = summary[sid]
        assert got["state"] == "played", f"{sid}: timed play did not finish"
        assert got["items"] == after["items"], f"{sid}: timed play ended on the wrong items"
        assert got["playing"] == "false"
        assert got["option"] == "B"

    # unknown option key -> pulse the touched part and resolve without changing state
    dumped = _run_headless_demo("autoplay=1&key=C&missing=1", budget_ms=9000)
    assert 'data-demo-state="done"' in dumped
    summary = _summary_from_dump(dumped)
    for demo in _demo_specs():
        sid = demo["id"]
        got = summary[sid]
        assert got["state"] == "pulsed", f"{sid}: missing outcome should pulse, got {got['state']}"
        assert got["items"] == demo["spec"]["items"], f"{sid}: pulse must not change items"
        assert got["playing"] == "false"
        assert got["touched"] == ",".join(str(i) for i in demo["spec"]["touched"])


_EDGE_HARNESS = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>edge</title><link rel="stylesheet" href="./viz.css"></head>
<body><pre id="edge"></pre>
<script src="./viz.js"></script>
<script>
(async function () {
  var res = [];
  function ok(name, cond, detail) { res.push({ name: name, pass: !!cond, detail: detail === undefined ? '' : String(detail) }); }
  function make() { var d = document.createElement('div'); document.body.appendChild(d); return d; }
  function vals(host) {
    var nodes = Array.prototype.slice.call(host.querySelectorAll('[data-viz-item]'));
    nodes.sort(function (a, b) { return Number(a.getAttribute('data-index')) - Number(b.getAttribute('data-index')); });
    return nodes.map(function (n) { return n.getAttribute('data-value'); });
  }
  try {
    var h = make(), inst = window.DSDSViz.create(h);
    inst.render({ structure: 'array', items: ['1', '2', '3'], pointers: { size: 3, capacity: 6 }, touched: [0] });
    ok('capacity: 3 spare dashed slots', h.querySelectorAll('[data-viz-slot="empty"]').length === 3);
    ok('capacity: spare slots not counted as items', h.querySelectorAll('[data-viz-item]').length === 3);
    ok('capacity: stat chip', /capacity 6/.test(h.textContent));
    ok('capacity: queue unaffected', (function () {
      var qh = make(); window.DSDSViz.create(qh).render({ structure: 'queue', items: ['j1'], pointers: { front: 0, rear: 0, size: 1, capacity: 4 } });
      return qh.querySelectorAll('[data-viz-slot="empty"]').length === 0;
    })());

    h = make(); inst = window.DSDSViz.create(h);
    inst.render({ structure: 'hashmap', items: ['S1042', 'S1088', 'S1103', 'S1177'], pointers: { bucket: 2, size: 4 }, touched: [2] });
    var entry = h.querySelector('[data-viz-item][data-index="2"]');
    ok('hashmap: touched entry sits in the named bucket', entry && entry.getAttribute('data-bucket') === '2', entry && entry.getAttribute('data-bucket'));
    ok('hashmap: named bucket row is pointed', !!h.querySelector('[data-viz-bucket="2"].is-pointed'));
    ok('hashmap: 5 buckets by default', h.querySelectorAll('[data-viz-bucket]').length === 5);
    h = make(); inst = window.DSDSViz.create(h);
    inst.render({ structure: 'hashmap', items: ['a'], pointers: { bucket: 7, size: 1 } });
    ok('hashmap: table grows to the named bucket', h.querySelectorAll('[data-viz-bucket]').length === 8);

    h = make(); inst = window.DSDSViz.create(h);
    inst.render({ structure: 'linked_list', items: ['P1', 'P2', 'P3'], pointers: { head: 0, tail: 2, size: 3 }, touched: [1] });
    ok('list: head and tail chips', h.querySelectorAll('[data-viz-pointer="head"]').length === 1 && h.querySelectorAll('[data-viz-pointer="tail"]').length === 1);
    h = make(); inst = window.DSDSViz.create(h);
    inst.render({ structure: 'heap', items: ['9:B', '7:D', '5:C'], pointers: { root: 0, size: 3 } });
    ok('heap: root chip', h.querySelectorAll('[data-viz-pointer="root"]').length === 1);

    h = make(); inst = window.DSDSViz.create(h, { speed: 0 });
    var noopSpec = { structure: 'array', items: ['1', '2'], pointers: { size: 2 }, touched: [0],
      outcomes: { A: { after: { items: ['1', '2'], pointers: { size: 2 } }, ops: 1, cost: 'O(1)' } } };
    var r1 = await inst.play(noopSpec, 'A');
    ok('no-op outcome: still played', r1.status === 'played' && r1.changed === false, r1.status + '/' + r1.changed);
    ok('no-op outcome: cost carried', r1.cost === 'O(1)' && r1.ops === 1);

    var r2 = await inst.play(noopSpec, 'D');
    ok('missing outcome: pulsed', r2.status === 'pulsed' && r2.items.join(',') === '1,2', r2.status);

    var r3 = await inst.play(noopSpec, 'a');
    ok('lowercase key matches option A', r3.status === 'played' && r3.key === 'a', r3.status + '/' + r3.key);

    var grow = { structure: 'stack', items: ['old'], pointers: { top: 0, size: 1 }, outcomes: { A: { after: { items: ['old', 'new'], pointers: { top: 1, size: 2 } }, ops: 1, cost: 'O(1)' } } };
    var r4 = await inst.play(grow, 'A');
    ok('stack push: items reach after', vals(h).join(',') === 'old,new' && r4.status === 'played', vals(h).join(','));
    ok('stack push: top pointer moved', h.querySelector('[data-viz-pointer="top"]').textContent === 'top 1');

    var threw = '';
    [null, undefined, { structure: 'nope', items: 'x' }, { structure: 'array', items: [1, null], touched: ['a', 99], pointers: { head: 'zzz' } }].forEach(function (spec, i) {
      try { window.DSDSViz.create(make()).render(spec); } catch (e) { threw += '[' + i + ']' + e.message + ' '; }
    });
    ok('garbage specs never throw', threw === '', threw);
    var gh = make(); window.DSDSViz.create(gh).render({ structure: 'array', items: ['a'], pointers: { head: 9 } });
    ok('out-of-range pointer becomes a ghost chip', gh.querySelectorAll('[data-viz-pointer="head"].dsds-viz__ptr--ghost').length === 1);

    var dh = make(); var di = window.DSDSViz.create(dh);
    di.render({ structure: 'array', items: ['a'] });
    di.destroy();
    ok('destroy empties the host', dh.innerHTML === '');
  } catch (e) {
    res.push({ name: 'harness threw', pass: false, detail: e && e.stack ? e.stack : String(e) });
  }
  var failed = res.filter(function (r) { return !r.pass; });
  document.getElementById('edge').textContent = JSON.stringify({ total: res.length, failed: failed.length, failures: failed });
  document.documentElement.setAttribute('data-edge', failed.length ? 'fail' : 'pass');
})();
</script></body></html>
"""


@pytest.mark.skipif(os.environ.get("DSDS_VIZ_NO_CHROME") == "1", reason="Chrome check disabled by env")
def test_headless_chrome_edge_cases(tmp_path):
    """Capacity slots, named hash buckets, tail/root chips, no-op vs missing outcomes."""
    chrome = _chrome()
    if chrome is None:
        pytest.skip("headless Chrome not installed")
    (tmp_path / "viz.js").write_text(_read(VIZ_JS), encoding="utf-8")
    (tmp_path / "viz.css").write_text(_read(VIZ_CSS), encoding="utf-8")
    page = tmp_path / "edge.html"
    page.write_text(_EDGE_HARNESS, encoding="utf-8")
    proc = subprocess.run(
        [str(chrome), "--headless=new", "--disable-gpu", "--no-sandbox",
         "--virtual-time-budget=15000", "--dump-dom", page.resolve().as_uri()],
        capture_output=True,
        timeout=120,
    )
    dumped = proc.stdout.decode("utf-8", errors="replace")
    assert 'data-edge="pass"' in dumped, dumped[:600]
    m = re.search(r'<pre id="edge">(.*?)</pre>', dumped, re.S)
    assert m, "edge harness wrote no results"
    data = json.loads(html.unescape(m.group(1)))
    assert data["failed"] == 0, data["failures"]
    assert data["total"] >= 19
