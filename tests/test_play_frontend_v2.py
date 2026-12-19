"""Play-screen v2: the week-1 loop (#1, #2, #11/#13/#15, #31/#32, #41, #47).

Static assets are checked textually (same house pattern as
tests/test_quiz_frontend.py) and the payload the screen reads is checked
through the real API. The browser run at 1280x800 is verified separately with
headless Chrome; here we pin the structure that makes it fit.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dsds.web.app import app

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "dsds" / "web" / "static"
APP_JS = STATIC / "app.js"
STYLES = STATIC / "styles.css"
INDEX = STATIC / "index.html"

client = TestClient(app)

MODE_TAG = "review missed"


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    """Every test gets its own SQLite file so sessions never leak."""
    monkeypatch.setenv("DSDS_DB_PATH", str(tmp_path / "play_v2.sqlite3"))


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _fn(src: str, name: str) -> str:
    """Body of a top-level `function name(...)` up to the next top-level function."""
    m = re.search(rf"\n(?:async )?function {re.escape(name)}\(", src)
    assert m, f"app.js must define {name}()"
    nxt = re.search(r"\n(?:async )?function \w+\(", src[m.end():])
    end = m.end() + nxt.start() if nxt else len(src)
    return src[m.start():end]


def _play_block() -> str:
    css = _read(STYLES)
    assert "PLAY V2" in css, "styles.css must keep the PLAY V2 block"
    return css[css.index("PLAY V2"):]


def _all_decisions(case: dict) -> list[dict]:
    out = list(case.get("setup_decisions") or [])
    out += [s["decision"] for s in case.get("stages") or []]
    out += list(case.get("closing_decisions") or [])
    out += list(case.get("reflection_questions") or [])
    return out


# --------------------------------------------------------------- assets / shell
def test_index_loads_viz_assets_before_the_app_module():
    html = _read(INDEX)
    viz_css = html.index("/dsds/static/viz.css")
    viz_js = html.index('src="/dsds/static/viz.js"')
    app_js = html.index('src="/dsds/static/app.js" type="module"')
    assert viz_css < app_js and viz_js < app_js
    # No framework arrives with the page: only stylesheets (fonts) and the two scripts.
    scripts = re.findall(r"<script[^>]*>", html)
    assert len(scripts) == 2 and all("src=\"/dsds/static/" in s for s in scripts)
    r = client.get("/")
    assert r.status_code == 200
    assert "/dsds/static/viz.js" in r.text and "/dsds/static/viz.css" in r.text


def test_play_assets_are_served_and_parse():
    for name in ("app.js", "viz.js", "viz.css", "styles.css"):
        assert client.get(f"/static/{name}").status_code == 200
    node = shutil.which("node")
    if node:
        proc = subprocess.run([node, "--check", str(APP_JS)], capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, proc.stderr or proc.stdout


# ------------------------------------------------- #1 single screen, two columns
def test_play_layout_is_one_fixed_two_column_screen():
    block = _play_block()
    assert "body.is-play #app{max-width:1180px;height:100vh;overflow:hidden" in block
    assert "body.is-play #main.play-main{flex:1 1 auto;min-height:0;display:flex;flex-direction:column}" in block
    assert "grid-template-columns:minmax(0,1fr) minmax(0,1.06fr)" in block
    assert "grid-template-rows:minmax(0,1fr)" in block
    assert ".play-col{display:flex;flex-direction:column;" in block
    assert "scrollbar-width:thin" in block
    # no floating-point row heights: the visualizer takes the leftover height
    assert ".viz-card{flex:1 1 auto;" in block
    assert ".viz-panel.has-viz{border:none;background:transparent;padding:0;min-height:0;max-height:none}" in block


def test_narrow_screens_collapse_to_one_column():
    block = _play_block()
    assert "@media (max-width:940px)" in block
    narrow = block[block.index("@media (max-width:940px)"):]
    assert ".play-grid{display:block}" in narrow
    assert "body.is-play #app{height:auto;overflow:visible" in narrow
    assert ".viz-panel{max-height:none}" in narrow


def test_play_screen_puts_story_and_viz_left_and_options_right():
    js = _read(APP_JS)
    play = _fn(js, "renderPlay")
    assert 'class="play-grid"' in play
    assert 'class="play-col play-left" data-col="story"' in play
    assert 'class="play-col play-right" data-col="options"' in play
    left = play[play.index('data-col="story"'):play.index('data-col="options"')]
    assert "renderStory(step)" in left and "renderVizCard(decision)" in left
    assert "renderDecisionBody(decision" in play[play.index('data-col="options"'):]


# ------------------------------------------------------ #2 no intro click gate
def test_first_decision_is_immediately_interactive():
    js = _read(APP_JS)
    assert 'steps.push({ type: "intro", skipped: true });' in js
    assert 'steps.push({ type: "ops", skipped: true });' in js
    play = _fn(js, "renderPlay")
    assert "renderIntro(" not in play and "renderOps(" not in play
    assert "normalizeStepIndex();" in play
    # old saved sessions skipped past the two unrendered slots
    norm = _fn(js, "normalizeStepIndex")
    assert "isDecisionStep(state.steps[state.stepIndex])" in norm
    assert "normalizeStepIndex();" in _fn(js, "applyResume")


def test_briefing_stays_reachable_in_a_collapsed_fold():
    js = _read(APP_JS)
    fold = _fn(js, "renderBriefingFold")
    assert '<details class="briefing-fold">' in fold
    assert "<summary>Briefing" in fold
    assert "renderIntro(c, { embedded: true })" in fold
    assert "renderOps(c, { embedded: true })" in fold
    assert "data-action=\"next\"" not in fold  # the fold never gates the first decision
    css = _play_block()
    assert ".briefing-fold summary{cursor:pointer;" in css
    assert ".briefing-body{max-height:250px;overflow:auto;" in css


# -------------------------------------- #11/#13/#15 visualizer mount + animation
def test_viz_panel_mounts_window_dsdsviz_and_renders_the_decision_spec():
    js = _read(APP_JS)
    assert "function vizSpecOf(decision)" in js
    assert "decision.viz" in _fn(js, "vizSpecOf")
    card = _fn(js, "renderVizCard")
    assert 'id="viz-panel"' in card and "vizSpecOf(decision)" in card
    mount = _fn(js, "mountViz")
    assert "const api = window.DSDSViz;" in mount
    assert "const inst = api.create(host);" in mount
    assert "inst.render(spec);" in mount
    assert "state.vizInstance = inst;" in mount
    assert "host.classList.add(\"has-viz\");" in mount
    render_play = _fn(js, "renderPlay")
    assert "mountViz(decision);" in render_play
    assert "destroyViz();" in render_play


def test_chosen_option_is_animated_through_dsdsviz_play():
    js = _read(APP_JS)
    anim = _fn(js, "playGradeAnim")
    assert "const inst = state.vizInstance;" in anim
    assert "await inst.play(spec, key);" in anim
    assert "playGradeAnim(decision, key);" in _fn(js, "submitAnswer")
    # the previous visualizer instance is torn down between decisions
    destroy = _fn(js, "destroyViz")
    assert "state.vizInstance.destroy()" in destroy
    assert "destroyViz();" in _fn(js, "finishCase")
    assert "destroyViz();" in _fn(js, "startPlay")


def test_missing_viz_or_missing_api_degrades_gracefully():
    js = _read(APP_JS)
    mount = _fn(js, "mountViz")
    assert 'if (!api || typeof api.create !== "function")' in mount
    assert "is not available right now" in mount
    assert "No structure preview for this decision" in mount
    assert "could not be drawn" in mount
    # renderVizCard only trusts DSDSViz when create() is really there
    card = _fn(js, "renderVizCard")
    assert 'const vizLive = !!(spec && api && typeof api.create === "function");' in card
    assert "viz-fallback" in js


def test_panel_header_never_doubles_with_the_viz_widget():
    js = _read(APP_JS)
    card = _fn(js, "renderVizCard")
    assert "const chips = vizLive" in card
    assert "viz.js draws its own header" in card
    css = _play_block()
    assert ".viz-card.has-viz{gap:.3rem;position:relative}" in css


# ------------------------------- #31/#32 cost badges + live operation counter
def test_cost_badges_come_from_option_costs_before_answering():
    js = _read(APP_JS)
    info = _fn(js, "costInfo")
    assert "decision.option_costs" in info
    assert "decision.viz && decision.viz.outcomes" in info
    badge = _fn(js, "costBadge")
    assert 'class=\\"cost-badge\\"' in badge or 'class="cost-badge"' in badge
    assert "if (!locked)" in badge
    body = _fn(js, "renderDecisionBody")
    assert "costBadge(d, o.key, locked)" in body


def test_answered_options_count_operations_live():
    js = _read(APP_JS)
    badge = _fn(js, "costBadge")
    assert 'class=\\"cost-badge is-live\\"'.replace('\\"', '"') in badge
    assert 'data-count-to="${info.ops}"' in badge
    assert "is-live" in badge and "opsUnit(info.ops, costUnit(decision))" in badge
    card = _fn(js, "renderVizCard")
    assert "data-viz-live" in card and "data-live-n" in card
    anim = _fn(js, "animateOps")
    assert 'root.querySelectorAll("[data-count-to]")' in anim
    assert 'root.querySelector("[data-live-n]")' in anim
    assert "animateOps($main());" in _fn(js, "submitAnswer")
    counter = _fn(js, "animateCount")
    assert "prefersReducedMotion()" in counter and "requestAnimationFrame(tick)" in counter


# ------------------------------------ #41 inline result under the clicked option
def test_result_is_inline_under_the_clicked_option_with_no_modal():
    js = _read(APP_JS)
    body = _fn(js, "renderDecisionBody")
    # the result is built as `inline` and dropped inside the same .opt-wrap, after the button
    result_html = body.index('<div class="opt-result ${ok ? "good" : "bad"}"')
    wrap_start = body.index('<div class="opt-wrap"')
    button = body.index("data-choice=", wrap_start)
    inline_slot = body.index("${inline}", wrap_start)
    assert result_html < wrap_start < button < inline_slot
    assert "data-result-for=" in body
    assert '${ok ? "✓" : "✗"}' in body
    assert "ir-mark" in body and "ir-text" in body
    assert "oneSentence(graded.feedback)" in body
    # the pending line is the only other place a result can appear, also inline
    pending = _fn(js, "markPending")
    assert 'note.className = "opt-result pending";' in pending
    assert "wrap.appendChild(note);" in pending
    # nothing about grading opens a dialog
    assert "showModal" not in js and "window.confirm(" not in js and "prompt(" not in js


def test_one_sentence_keeps_the_feedback_to_a_single_sentence():
    js = _read(APP_JS)
    helper = _fn(js, "oneSentence")
    assert "const parts = (s.match(/[^.!?]+[.!?]+(?=\\s|$)/g) || [])" in helper
    assert "parts[i]" in helper


# ---------------------------------------------------------- #47 answer lock
def test_option_clicks_are_ignored_while_a_grade_is_in_flight():
    js = _read(APP_JS)
    handlers = _fn(js, "wirePlayHandlers")
    assert "if (state.busy || state.pendingGrade || btn.disabled) return;" in handlers
    assert "await submitAnswer(decision, key);" in handlers
    submit = _fn(js, "submitAnswer")
    assert "if (state.busy || state.pendingGrade) return;" in submit
    assert "if (state.inflight === decision.id) return;" in submit
    assert "if (state.answers.some((a) => a.decision_id === decision.id)) return;" in submit
    assert "state.busy = true;" in submit
    assert "state.inflight = decision.id;" in submit
    assert "lockOptionsDom();" in submit
    assert "markPending(decision, key);" in submit
    lock = _fn(js, "lockOptionsDom")
    assert "btn.disabled = true;" in lock
    assert "box.classList.add(\"is-locked\")" in lock
    assert "state.busy = false;" in submit and "state.inflight = null;" in submit


def test_locked_options_are_disabled_marked_and_not_clickable():
    js = _read(APP_JS)
    body = _fn(js, "renderDecisionBody")
    assert '${locked ? "disabled" : ""}' in body
    assert 'aria-pressed="${' in body
    assert '<span class="lock-flag" title="One grade per decision">locked</span>' in body
    # server-side grading is still the single source of truth
    assert "action=\"next-after-grade\"" in body or "data-action=\"next-after-grade\"" in body


# ------------------------------- keyboard, session, resume, replay-missed kept
def test_keyboard_a_to_d_and_enter_still_drive_the_screen():
    js = _read(APP_JS)
    keydown = js[js.index('document.addEventListener("keydown"'):]
    keydown = keydown[: keydown.index("\n});")]
    assert 'if (e.key === "Enter")' in keydown
    assert "querySelector(\"[data-action='next-after-grade']\")" in keydown
    assert 'k >= "a" && k <= "d"' in keydown
    assert 'querySelector(`.options .opt-btn[data-choice="${k.toUpperCase()}"]:not([disabled])`)' in keydown
    assert "if (state.pendingGrade) return;" in keydown


def test_server_session_resume_and_replay_missed_are_untouched():
    js = _read(APP_JS)
    assert "function persistSession()" in js
    assert "function applyResume(saved)" in js
    assert "function finishCase()" in js
    assert "function renderReport()" in js
    assert 'state.practice ? ` <em class="mode-tag">review missed</em>` : ""' in _fn(js, "renderPlay")
    assert 'data-action="replay-missed"' in js or "replay-missed" in js
    assert MODE_TAG in js


# ---------------------------------------------------- payload the UI reads
def test_every_decision_payload_carries_the_fields_the_screen_reads():
    cases = client.get("/api/cases").json()["cases"]
    assert len(cases) == 6
    for meta in cases:
        case = client.get(f"/api/cases/{meta['id']}").json()
        for d in _all_decisions(case):
            keys = {o["key"] for o in d["options"]}
            assert keys <= set(d["option_costs"]), f"{d['id']} is missing option costs"
            for cost in d["option_costs"].values():
                assert cost.get("label") and isinstance(cost.get("ops"), int)
            assert d.get("operation") and d.get("cost") and d.get("structure")
            assert isinstance(d.get("touched"), list) and isinstance(d.get("code"), list)
            viz = d.get("viz") or {}
            assert viz.get("structure") in {"array", "linked_list", "stack", "queue", "hashmap", "heap"}
            assert set(viz.get("outcomes") or {}) == keys
            for out in viz["outcomes"].values():
                assert out["after"]["items"] is not None and isinstance(out["ops"], int)


# ------------------------------------------------------------- theme kept
def test_mario_pixel_theme_and_spa_still_intact():
    css = _read(STYLES)
    html = _read(INDEX)
    for color in ("#5c94fc", "#fffaf0", "#fbd000"):
        assert color in css, f"Mario palette colour {color} disappeared"
    assert "Press+Start+2P" in html and "Press Start 2P" in css
    assert "#0c1f47" in css
    js = _read(APP_JS)
    assert 'window.history.pushState' in js or "history.pushState" in js
    assert "data-nav=\"home\"" in js
