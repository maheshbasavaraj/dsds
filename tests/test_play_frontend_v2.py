"""Play screen: calm two-column question view + animated demo after a choice.

Static assets are checked textually (same house pattern as
tests/test_quiz_frontend.py) and the payload the screen reads is checked
through the real API. The browser run at 1280x900 and 360x800 is verified
separately with headless Chrome; here we pin the structure that makes it fit.

Contract:
  * one calm, scrolling two-column question screen (context left, question right);
  * the first decision is immediately interactive, briefing stays reachable;
  * the structure visualizer mounts through window.DSDSViz.create + render;
  * ANSWERING a question switches to the demo: only a slim header, the large
    visualizer, the caption and Continue remain, and the chosen option is
    animated through inst.play(spec, key) — right or wrong — with a clean
    fallback when a decision has no viz spec;
  * one grade per decision, chosen option is animated, no modal anywhere.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from dsds.web.app import app
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "dsds" / "web" / "static"
APP_JS = STATIC / "app.js"
STYLES = STATIC / "styles.css"
INDEX = STATIC / "index.html"
VIZ_CSS = STATIC / "viz.css"
THEME_CSS = STATIC / "arcade-theme.css"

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


def _css_section(name: str, end: str | None = None) -> str:
    css = _read(STYLES)
    start = css.index(f"/* {name} */")
    stop = css.index(f"/* {end} */") if end else len(css)
    return css[start:stop]


def _play_block() -> str:
    assert "PLAY LAYOUT" in _read(STYLES)
    return _css_section("PLAY LAYOUT", "DEMO LAYOUT")


def _demo_block() -> str:
    assert "DEMO LAYOUT" in _read(STYLES)
    return _css_section("DEMO LAYOUT", "REPORT LAYOUT")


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
    app_js = html.index('src="/dsds/static/app.js?v=3" type="module"')
    assert viz_css < app_js and viz_js < app_js
    # No framework arrives with the page: only DSDS's own scripts plus the shared
    # platform helpers (toast, navigation progress bar, local analytics — item 69,
    # class mode — item 65, night theme — item 17).
    scripts = re.findall(r"<script[^>]*>", html)
    srcs = []
    for s in scripts:
        m = re.search(r'src="([^"]+)"', s)
        if m:
            srcs.append(m.group(1))
    assert len(scripts) == 9 and len(srcs) == 9, scripts
    allowed = {
        "/dsds/static/viz.js",
        "/dsds/static/app.js",
        "/static/toast.js",
        "/static/nav-progress.js",
        "/static/analytics.js",
        "/static/class.js",  # item 65 — class mode score sharing
        "/static/sw-register.js",  # item 67 — offline service worker registration
        "/static/theme.js",  # item 17 — night theme switch
        "/static/i18n.js",  # item 68 — i18n scaffolding (strings + language switch)
    }
    assert {s.split("?")[0] for s in srcs} == allowed, srcs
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


# ------------------------------------------------- calm scrolling two-column play
def test_play_layout_is_a_calm_two_column_question_screen():
    block = _play_block()
    # the page scrolls; there is no fixed-height screen lock any more
    assert "height:100vh" not in block and "overflow:hidden" not in block
    assert "grid-template-columns: minmax(0, .42fr) minmax(0, .58fr)" in block
    assert "gap: 48px" in block
    assert ".play-left { grid-column: 1; grid-row: 1; }" in block
    assert ".play-right { grid-column: 2; grid-row: 1; }" in block
    # minimal chrome while answering: nav + score pill hidden, topbar is a slim strip
    assert "body.is-play .topnav, body.is-play .topbar-right { display: none; }" in block
    assert "body.is-play .foot { display: none; }" in block
    # prompt + option cards carry the hierarchy
    assert "font-size: clamp(1.25rem, 2.1vw, 1.7rem)" in block
    assert "max-width: 48ch" in block
    assert ".options { display: grid; gap: 12px; }" in block
    assert ".opt-btn {" in block
    assert "font-size: 16.5px" in block
    # the viz preview has no double border and never fights a scrollbar
    assert (
        ".viz-panel.has-viz { border: none; background: transparent; padding: 0; min-height: 0; display: block; }"
        in block
    )
    assert "max-height" not in block.split(".viz-panel {", 1)[1].split("}", 1)[0]


def test_narrow_screens_collapse_to_one_column_with_fold_context():
    css = _read(STYLES)
    assert "@media (max-width: 940px)" in css
    narrow = css[css.index("@media (max-width: 940px)"):]
    assert ".play-grid { display: flex; flex-direction: column; gap: 20px; }" in narrow
    assert ".play-right { order: 1; }" in narrow
    assert ".play-left { order: 2; }" in narrow
    assert ".story-teaser {" in narrow
    assert ".briefing-body { max-height: none; }" in narrow
    # teaser only exists on small screens; the fold markup is a real <details>
    play = _play_block()
    assert ".story-teaser { display: none; }" in play
    js = _read(APP_JS)
    assert "function syncCtxFold(open)" in js
    assert 'window.matchMedia("(min-width: 941px)").matches' in js
    assert "syncCtxFold();" in _fn(js, "renderPlay")


def test_play_screen_puts_question_right_and_context_in_a_fold_left():
    js = _read(APP_JS)
    play = _fn(js, "renderPlay")
    assert 'class="play-grid"' in play
    right = play.index('class="play-col play-right" data-col="options"')
    left = play.index('<details class="play-col play-left ctx-fold" data-col="context">')
    assert right < left  # options come first in the DOM (mobile order + reachability)
    assert "storyTeaser(step)" in play[right:left]
    assert "renderDecisionBody(decision" in play[right:left]
    assert "renderStory(step)" in play[left:]
    assert "renderVizCard(decision)" in play[left:]
    assert "renderBriefingFold()" in play[left:]
    assert '<summary>${esc(L("dsds.play.storyStructure"))}</summary>' in play
    assert "mountViz(decision);" in play
    assert "destroyViz();" in play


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
    assert '<summary>${esc(L("dsds.play.briefing"))}</summary>' in fold
    assert "renderIntro(c, { embedded: true })" in fold
    assert "renderOps(c, { embedded: true })" in fold
    assert 'data-action="next"' not in fold  # the fold never gates the first decision
    css = _play_block()
    assert ".briefing-fold summary {" in css
    assert "cursor: pointer" in css.split(".briefing-fold summary {", 1)[1].split("}", 1)[0]
    assert ".briefing-body { max-height: 300px; overflow: auto;" in css


# -------------------------------------- #11/#13/#15 visualizer mount + animation
def test_viz_panel_mounts_window_dsdsviz_and_renders_the_decision_spec():
    js = _read(APP_JS)
    assert "function vizSpecOf(decision)" in js
    assert "decision.viz" in _fn(js, "vizSpecOf")
    card = _fn(js, "renderVizCard")
    assert 'id="viz-panel"' in card and "vizSpecOf(decision)" in card
    mount = _fn(js, "mountViz")
    assert "const api = window.DSDSViz;" in mount
    assert "const inst = api.create(host, { speed: 0.85 });" in mount
    assert "inst.render(spec);" in mount
    assert "state.vizInstance = inst;" in mount
    assert 'host.classList.add("has-viz");' in mount
    demo_mount = _fn(js, "mountDemoViz")
    assert "const api = window.DSDSViz;" in demo_mount
    assert "const inst = api.create(host, { speed: 0.62 });" in demo_mount
    assert "inst.render(spec);" in demo_mount
    assert "state.vizInstance = inst;" in demo_mount
    render_play = _fn(js, "renderPlay")
    assert "mountViz(decision);" in render_play
    assert "mountDemoViz(decision);" in render_play
    assert "destroyViz();" in render_play


# ----------------------------------------------------------- demo after a choice
def test_demo_css_takes_over_the_screen():
    tail = _read(STYLES)
    tail = tail[tail.index("body.is-demo .topbar"):]
    assert "body.is-demo .topbar { display: none; }" in tail
    assert "body.is-demo .foot { display: none; }" in tail
    demo = _demo_block()
    assert "max-width: 920px" in demo.split(".demo-shell {", 1)[1].split("}", 1)[0]
    assert ".demo-viz { width: 100%; border: none;" in demo
    assert ".demo-caption {" in demo
    assert "role" not in demo  # semantics live in the markup, not the stylesheet
    assert ".demo-actions { display: flex; justify-content: flex-end; gap: 12px; }" in demo
    assert ".demo-best {" in demo
    assert "body.is-play .foot { display: none; }" in _play_block()


def test_render_demo_shows_only_header_viz_caption_and_continue():
    js = _read(APP_JS)
    demo = _fn(js, "renderDemo")
    for banned in ("renderStory(", "renderVizCard(", "renderBriefingFold(", "renderDecisionBody("):
        assert banned not in demo, f"demo must not re-render {banned}"
    assert 'class="demo-shell"' in demo
    assert 'data-demo="${esc(decision.id)}" data-demo-key="${esc(key || "")}"' in demo
    assert "playHeaderHtml(decNo, total, done, pct, true)" in demo
    assert 'class="demo-stage" data-viz-stage' in demo
    assert 'id="viz-panel" class="demo-viz" aria-hidden="true"' in demo
    assert 'class="demo-caption" role="status" aria-live="polite" aria-atomic="true"' in demo
    assert "scoreDots(graded.score)" in demo and "${graded.score}/5" in demo
    assert "shortVerdict(graded)" in demo
    assert "demoWhy(graded)" in demo
    assert 'class="demo-best"' in demo and "graded.best_text" in demo and "graded.best_key" in demo
    assert "!graded.is_best && graded.best_text" in demo
    assert 'data-action="next-after-grade"' in demo
    assert 'L("dsds.play.continue")' in demo
    # slim header: brand mark + case title + question counter + progress
    header = _fn(js, "playHeaderHtml")
    assert 'class="brand demo-brand"' in header
    assert 'L("dsds.play.question", { n: decNo || 1, total })' in header
    assert 'role="progressbar"' in header
    assert "function shortVerdict(graded)" in js and "function demoWhy(graded)" in js


def test_submit_answer_switches_to_demo_and_plays_the_chosen_key():
    js = _read(APP_JS)
    submit = _fn(js, "submitAnswer")
    assert "state.demo = { decisionId: decision.id, key, graded: grade };" in submit
    assert "renderPlay(); // switches to the animated demo of the chosen option" in submit
    # animation is driven from the demo branch, not from submit
    assert "playGradeAnim(decision, key);" not in submit

    play = _fn(js, "renderPlay")
    branch = play[play.index("if (state.demo && state.pendingGrade && state.demo.decisionId === decision.id)"):]
    assert "setDemoChrome(true);" in branch
    assert "renderDemo(decision, { decNo: decNo || 1, total, done, pct });" in branch
    assert "const inst = mountDemoViz(decision);" in branch
    assert "wirePlayHandlers(step);" in branch
    # wrong picks still animate: the chosen key is played, not the best key
    assert "playGradeAnim(decision, state.selectedKey);" in branch
    assert "graded.is_best" not in branch.split("playGradeAnim")[0]
    # focus lands on Continue, and the demo is announced with the score
    assert "cont.focus({ preventScroll: true })" in branch
    assert 'announce(L("dsds.play.scoreLine", { n: graded.score, verdict: shortVerdict(graded), why: demoWhy(graded) }));' in branch
    # no viz spec / engine failure: clean result card (stage removed, caption stays)
    assert "if (!inst) {" in branch
    assert 'const stage = $main().querySelector("[data-viz-stage]");' in branch
    assert "stage.remove();" in branch
    assert "state.demo.vizFailed = true;" in branch
    assert "setDemoChrome(false);" in play
    assert "function setDemoChrome(on)" in js
    assert 'document.body.classList.toggle("is-demo", !!on);' in _fn(js, "setDemoChrome")


def test_chosen_option_is_animated_through_dsdsviz_play():
    js = _read(APP_JS)
    anim = _fn(js, "playGradeAnim")
    assert "const inst = state.vizInstance;" in anim
    assert "await inst.play(spec, key);" in anim
    assert "setVizAlt(" in anim and "dsds.play.afterAlt" in anim
    # the previous visualizer instance is torn down between decisions
    destroy = _fn(js, "destroyViz")
    assert "state.vizInstance.destroy()" in destroy
    assert "destroyViz();" in _fn(js, "finishCase")
    assert "destroyViz();" in _fn(js, "startPlay")
    assert "destroyViz();" in _fn(js, "renderPlay")


def test_advance_leaves_demo_and_enter_continues_exactly_once():
    js = _read(APP_JS)
    adv = _fn(js, "advance")
    assert "state.pendingGrade = null;" in adv
    assert "state.demo = null;" in adv
    assert "state.selectedKey = null;" in adv
    assert "state.stepIndex += 1;" in adv
    # resume restores an answered decision into the same demo state
    resume = _fn(js, "applyResume")
    assert "state.demo = { decisionId: step.decision.id, key: prior.choice_key, graded: prior.grade };" in resume
    assert "state.demo = null;" in _fn(js, "startPlay")
    # Enter with a grade on screen clicks Continue; A–D are dead once graded
    keydown = js[js.index('document.addEventListener("keydown"'):]
    keydown = keydown[: keydown.index("\n});")]
    assert 'if (e.key === "Enter")' in keydown
    assert "if (state.pendingGrade) {" in keydown
    assert "querySelector(\"[data-action='next-after-grade']\")" in keydown
    assert "if (state.pendingGrade) return;" in keydown
    assert 'k >= "a" && k <= "d"' in keydown
    # Continue lives on the demo button only, so a second Enter is a no-op
    assert js.count('data-action="next-after-grade"') == 1
    assert "advance);" in _fn(js, "wirePlayHandlers")


def test_missing_viz_or_missing_api_degrades_gracefully():
    js = _read(APP_JS)
    mount = _fn(js, "mountViz")
    assert 'if (!api || typeof api.create !== "function")' in mount
    assert 'L("dsds.play.vizUnavailable")' in mount
    assert 'L("dsds.play.vizNoSpec")' in mount
    assert 'L("dsds.play.vizFailed")' in mount
    # renderVizCard only trusts DSDSViz when create() is really there
    card = _fn(js, "renderVizCard")
    assert 'const vizLive = !!(spec && api && typeof api.create === "function");' in card
    assert "viz-fallback" in js
    demo_mount = _fn(js, "mountDemoViz")
    assert 'if (!spec || !api || typeof api.create !== "function") return null;' in demo_mount
    assert "catch {" in demo_mount and "return null;" in demo_mount


def test_panel_header_never_doubles_with_the_viz_widget():
    js = _read(APP_JS)
    card = _fn(js, "renderVizCard")
    assert "const chips = vizLive" in card
    assert "viz.js draws its own header" in card
    assert "chips ? `<header class=\"viz-head\">${chips}</header>` : \"\"" in card


# ------------------------------- #31/#32 cost badges + live operation counter
def test_cost_badges_come_from_option_costs_before_answering():
    js = _read(APP_JS)
    info = _fn(js, "costInfo")
    assert "decision.option_costs" in info
    assert "decision.viz && decision.viz.outcomes" in info
    badge = _fn(js, "costBadge")
    assert 'class="cost-badge"' in badge
    assert "if (!locked)" in badge
    body = _fn(js, "renderDecisionBody")
    assert "costBadge(d, o.key, false)" in body
    # the badge is a quiet label, never a loud pill
    css = _play_block()
    badge_rule = css.split(".cost-badge {", 1)[1].split("}", 1)[0]
    assert "color: var(--muted)" in badge_rule and "font-size: 13px" in badge_rule


def test_answered_options_count_operations_live():
    js = _read(APP_JS)
    badge = _fn(js, "costBadge")
    assert 'class="cost-badge is-live"' in badge
    assert 'data-count-to="${info.ops}"' in badge
    assert "is-live" in badge and "opsUnit(info.ops, costUnit(decision))" in badge
    demo = _fn(js, "renderDemo")
    assert "data-viz-live" in demo and "data-live-n" in demo and "data-live-to" in demo
    assert "chosenOps(decision)" in demo
    anim = _fn(js, "animateOps")
    assert 'root.querySelectorAll("[data-count-to]")' in anim
    assert 'root.querySelector("[data-live-n]")' in anim
    assert "animateOps($main());" in _fn(js, "submitAnswer")
    counter = _fn(js, "animateCount")
    assert "prefersReducedMotion()" in counter and "requestAnimationFrame(tick)" in counter


# ------------------------------------------- question screen is clutter-free
def test_question_screen_drops_the_old_feedback_card_and_visible_key_hint():
    js = _read(APP_JS)
    body = _fn(js, "renderDecisionBody")
    assert "best-reveal" not in body and "wrong-pick" not in body
    assert "fb-more" not in body and "lock-flag" not in body
    assert 'role="heading" aria-level="2"' in body
    assert 'class="sr-only" id="${esc(kbdId)}"' in body
    assert "data-result-for=" not in body
    assert "showModal" not in js and "window.confirm(" not in js


def test_one_sentence_keeps_the_feedback_to_a_single_sentence():
    js = _read(APP_JS)
    helper = _fn(js, "oneSentence")
    assert "const parts = (s.match(/[^.!?]+[.!?]+(?=\\s|$)/g) || [])" in helper
    assert "parts[i]" in helper
    assert "oneSentence(" in _fn(js, "demoWhy")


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
    assert 'box.classList.add("is-locked")' in lock
    assert "state.busy = false;" in submit and "state.inflight = null;" in submit
    # once graded, the options are gone from the screen entirely (demo shows instead)
    play = _fn(js, "renderPlay")
    demo_branch = play.split("if (state.demo && state.pendingGrade", 1)[1].split("setDemoChrome(false);", 1)[0]
    assert "renderDecisionBody" not in demo_branch


def test_locked_options_are_disabled_marked_and_not_clickable():
    js = _read(APP_JS)
    lock = _fn(js, "lockOptionsDom")
    assert 'btn.setAttribute("aria-disabled", "true");' in lock
    assert 'btn.setAttribute("aria-checked", "false");' in lock
    assert 'btn.dataset.locked = "1";' in lock
    pending = _fn(js, "markPending")
    assert 'note.className = "opt-result pending";' in pending
    assert 'note.setAttribute("role", "status");' in pending
    assert 'L("dsds.play.checking")' in pending
    # server-side grading is still the single source of truth for Continue
    assert 'data-action="next-after-grade"' in _fn(js, "renderDemo")


# ------------------------------- keyboard, session, resume, replay-missed kept
def test_keyboard_a_to_d_and_enter_still_drive_the_screen():
    js = _read(APP_JS)
    keydown = js[js.index('document.addEventListener("keydown"'):]
    keydown = keydown[: keydown.index("\n});")]
    assert 'if (e.key === "Enter")' in keydown
    assert 'k >= "a" && k <= "d"' in keydown
    assert 'querySelector(`.options .opt-btn[data-choice="${k.toUpperCase()}"]:not([disabled])`)' in keydown
    assert "if (state.pendingGrade) return;" in keydown
    assert 'if (state.view !== "play" || state.busy) return;' in keydown


def test_server_session_resume_and_replay_missed_are_untouched():
    js = _read(APP_JS)
    assert "function persistSession()" in js
    assert "function applyResume(saved)" in js
    assert "function finishCase()" in js
    assert "function renderReport()" in js
    header = _fn(js, "playHeaderHtml")
    assert 'state.practice ? ` <em class="mode-tag">${esc(L("dsds.play.modeTag"))}</em>` : ""' in header
    assert 'data-action="replay-missed"' in js or "replay-missed" in js
    assert "dsds.play.modeTag" in js  # item 68: "review missed" lives in static/i18n.js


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
def test_arcade_theme_tokens_and_spa_still_intact():
    css = _read(STYLES)
    theme = _read(THEME_CSS)
    html = _read(INDEX)
    js = _read(APP_JS)
    # the light base theme is still in styles.css; the arcade theme layer must win over it
    for token in ("--bg: #f7f6f2", "--surface: #ffffff", "--ink: #0c1f47", "--accent: #1463d6"):
        assert token in css, f"base design token {token!r} disappeared"
    for token in (
        "--bg: var(--arc-bg);",
        "--surface: var(--arc-panel);",
        "--surface-2: var(--arc-panel-2);",
        "--ink: var(--arc-ink);",
        "--muted: var(--arc-dim);",
        "--accent: var(--arc-ochre);",
        "--accent-hover: var(--arc-ochre-hi);",
        "--good: var(--arc-sage);",
        "--warn: #E0B060;",
        "--bad: #E58A76;",
    ):
        assert token in theme, f"arcade theme token {token!r} missing"
    # shared palette values live in the single token sheet (item 11)
    tokens = _read(ROOT.parent / "platform_app" / "static" / "tokens.css")
    for token in ("--arc-bg: #141210;", "--arc-panel: #1E1B18;", "--arc-panel-2: #2A2520;",
                  "--arc-ink: #E6DFD3;", "--arc-dim: #A69B8C;", "--arc-ochre: #D4A359;",
                  "--arc-ochre-hi: #EBC68C;", "--arc-sage: #93B18E;"):
        assert token in tokens, f"shared token {token!r} missing"
    assert 'href="/static/tokens.css' in html
    assert html.index("tokens.css") < html.index("arcade-theme.css")
    # the theme layer loads last (after styles + viz) and the page reports the arcade theme colour
    assert 'href="/dsds/static/styles.css"' in html
    assert 'href="/dsds/static/viz.css"' in html
    assert 'href="/dsds/static/arcade-theme.css"' in html
    assert html.index("styles.css") < html.index("viz.css") < html.index("arcade-theme.css")
    assert '<meta name="theme-color" content="#141210" />' in html
    # decorative layers remain in the DOM (the theme layer hides them)
    assert '<div class="ambient" aria-hidden="true">' in html
    assert '<div class="bg-grid" aria-hidden="true"></div>' in html
    # the old Mario palette is gone from both the page theme and the visualizer
    for color in ("#5c94fc", "#fffaf0", "#fbd000"):
        assert color not in theme, f"Mario colour {color} leaked into the arcade theme"
        assert color not in _read(VIZ_CSS), f"Mario colour {color} leaked into the visualizer"
    assert "Press Start 2P" in _read(VIZ_CSS)
    assert "fonts.css" in html
    assert "VT323" in theme and "Press Start 2P" in theme
    assert "history.pushState" in js
    assert 'data-nav="home"' in js
