"""DSDS accessibility + states pass.

Static contract for items 14, 20, 21, 22, 24-30 and the review badge (62/63 UI),
plus live API checks that the client id used by the page really fills the queue.
Mirrors the house pattern in tests/test_quiz_a11y.py and tests/test_forge_a11y.py.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from dsds.web import store
from dsds.web.app import app
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "dsds" / "web" / "static"
APP_JS = STATIC / "app.js"
STYLES = STATIC / "styles.css"
INDEX = STATIC / "index.html"

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DSDS_DB_PATH", str(tmp_path / "a11y.sqlite3"))


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _css() -> str:
    return _read(STYLES)


def _js() -> str:
    return _read(APP_JS)


def _index() -> str:
    return _read(INDEX)


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    channels = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(fg: str, bg: str) -> float:
    a, b = _luminance(fg), _luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------- 24: landmarks
def test_skip_link_is_first_body_child_and_landmarks_exist():
    html = _index()
    body = html.split("<body>", 1)[1]
    first_el = re.search(r"<([a-z0-9]+)[\s>]", body, re.I)
    assert first_el and first_el.group(1).lower() == "a"
    assert '<a class="skip-link" href="#main">Skip to content</a>' in body
    assert body.index('class="skip-link"') < body.index("<header")
    assert '<header class="topbar">' in html
    assert '<nav class="topnav" aria-label="Primary">' in html
    assert '<main id="main" tabindex="-1"></main>' in html
    assert "<footer" in html
    css = _css()
    assert ".skip-link{position:fixed" in css
    assert "min-height:44px" in css.split(".skip-link{", 1)[1].split("}", 1)[0]


def test_decorative_layers_are_hidden():
    html = _index()
    assert '<div class="ambient" aria-hidden="true">' in html
    assert '<div class="bg-grid" aria-hidden="true"></div>' in html
    assert '<span class="brand-mark" aria-hidden="true">' in html


# ---------------------------------------------------------------- 21: live regions
def test_polite_live_regions_exist_and_are_written():
    html = _index()
    assert 'id="sr-live" class="sr-only" role="status" aria-live="polite"' in html
    assert 'id="sr-progress" class="sr-only" role="status" aria-live="polite"' in html
    js = _js()
    assert 'document.getElementById("sr-live")' in js
    assert 'document.getElementById("sr-progress")' in js
    assert "function announceProgress(" in js
    assert "announceProgress(`Decision ${decNo || 1} of ${total}.`)" in js
    assert "announce(`Score ${grade.score} out of 5." in js
    assert "announce(`Your answer was not saved." in js
    assert "Report ready. Score" in js


# ---------------------------------------------------------------- 22: focus ring
def test_focus_visible_ring_and_no_bare_outline_removal():
    css = _css()
    assert "a:focus-visible,button:focus-visible,summary:focus-visible" in css
    assert ".opt-btn:focus-visible,.btn:focus-visible,.case-card:focus-visible" in css
    block = css.split("/* 22 — one visible 3px ring", 1)[1].split("}", 1)[0]
    assert "outline:3px solid #ffe04a" in block
    assert "outline-offset:2px" in block
    assert "box-shadow:0 0 0 2px #0c1f47" in block
    assert ".skip-link:focus,.skip-link:focus-visible{top:12px;outline:3px solid #0c1f47" in css
    assert "outline:none" not in css.replace(" ", "")


# ---------------------------------------------------------------- 25: type + contrast
def test_no_text_below_12px_except_aria_hidden_viz_chrome():
    css = _css()
    # the viz label override is the only allowed sub-12px rule (host is aria-hidden)
    viz_block = css.split("/* 25 — viz labels", 1)[1].split("/* 26 —", 1)[0]
    assert "font-size:10px!important" in viz_block
    scanned = css.replace(viz_block, "")
    for value, unit in re.findall(r"font-size:\s*([0-9.]+)(px|rem)", scanned):
        size = float(value) * (16 if unit == "rem" else 1)
        assert size >= 12, f"font-size {value}{unit} is below 12px"
    js = _js()
    assert 'id="viz-panel" class="viz-panel" aria-hidden="true"' in js
    for token in ["font-size:7px", "font-size:8px", "font-size:9px", "font-size:10.5px", "font-size:7.5px"]:
        assert token not in css


def test_contrast_repairs_meet_aa_against_real_backgrounds():
    pairs = [
        ("#0c1f47", "#5c94fc"),  # hero h1 on sky
        ("#560c00", "#5c94fc"),  # hero strong on sky
        ("#5a3200", "#fbd000"),  # primary button on yellow
        ("#5a3200", "#ffe04a"),  # mode tag / review pill on yellow-hi
        ("#0a6f59", "#ffffff"),  # good pill / done flag / marks
        ("#0a6f59", "#fffaf0"),  # good on cream
        ("#8a5a00", "#fffaf0"),  # mid on cream
        ("#b3261e", "#fffaf0"),  # low / trap on cream
        ("#b04a00", "#fffaf0"),  # big score / stats on cream
        ("#5a4a33", "#fffaf0"),  # muted on cream
        ("#5a3200", "#fffaf0"),  # best-answer label on cream
        ("#0c1f47", "#fffaf0"),  # ink on cream
    ]
    for fg, bg in pairs:
        assert _contrast(fg, bg) >= 4.5, f"{fg} on {bg} is {_contrast(fg, bg):.2f}"
    css = _css()
    assert ".pill.good{color:#0a6f59}" in css
    assert ".pill.mid{color:#8a5a00}" in css
    assert ".pill.low{color:#b3261e}" in css
    assert ".hero p strong,.hero .muted strong{color:#560c00!important" in css
    assert ".answer-list .mark.good{color:#0a6f59}" in css
    assert ".answer-list .mark.mid{color:#8a5a00}" in css
    assert ".answer-list .mark.low{color:#b3261e}" in css
    assert ".big-score{background:none!important;color:#b04a00!important" in css
    # report marks no longer use the dark-theme variables inline
    assert 'style="color:${' not in _js()
    assert "var(--good)" not in _js() and "var(--bad)" not in _js()


# ---------------------------------------------------------------- 26: tap targets
def test_tap_targets_at_or_below_700px():
    css = _css()
    mobile = css.split("@media (max-width:700px){", 1)[1].split("\n}", 1)[0]
    assert ".opt-btn{min-height:48px;min-width:44px}" in mobile
    assert ".topbar a,.topbar .brand,.topnav-link,.review-pill{min-height:44px;min-width:44px}" in mobile
    assert ".btn,.btn-sm,.btn-ghost,.btn-primary{min-height:44px;min-width:44px}" in mobile
    assert ".review-item{min-height:48px}" in mobile
    assert ".case-card{min-height:44px}" in mobile
    assert ".review-item{" in css and "min-height:44px" in css.split(".review-item{", 1)[1].split("}", 1)[0]


# ---------------------------------------------------------------- 27: reduced motion
def test_reduced_motion_disables_smooth_scroll_and_shimmer():
    css = _css()
    assert "html{scroll-behavior:smooth}" in css
    assert "@keyframes dsds-shimmer" in css
    reduce_block = css.split("@media (prefers-reduced-motion: reduce){", 1)[1]
    assert "html{scroll-behavior:auto}" in reduce_block
    assert ".sk::after,.skeleton::after{animation:none!important;display:none!important}" in reduce_block
    js = _js()
    assert "function prefersReducedMotion()" in js
    assert 'behavior: prefersReducedMotion() ? "auto" : "smooth"' in js
    assert "if (prefersReducedMotion()) target.scrollIntoView();" in js
    assert 'window.scrollTo({ top: 0, behavior: "smooth" })' not in js


# ---------------------------------------------------------------- 28: radiogroup
def test_options_are_a_labelled_radiogroup():
    js = _js()
    assert 'role="radiogroup"' in js
    assert 'aria-labelledby="${esc(promptId)}"' in js
    assert 'aria-describedby="${esc(describedBy)}"' in js
    assert 'const promptId = `prompt-d${d.id}`;' in js
    assert 'role="radio"' in js
    assert 'aria-checked="${' in js
    assert 'aria-pressed="${locked && state.selectedKey === o.key ? "true" : "false"}"' in js
    assert 't.closest(".options[role=\'radiogroup\']")' in js
    assert '"ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft"' in js
    # error + feedback are wired as descriptions
    assert 'const describedBy = locked ? fbId : err ? errId : kbdId;' in js
    assert 'id="${esc(fbId)}" role="status" aria-live="polite"' in js


# ---------------------------------------------------------------- 29: focus moves
def test_route_and_step_changes_move_focus():
    js = _js()
    assert "function focusMainHeading()" in js
    assert "focusMainHeading();" in js  # called after renderHome
    assert '<h1 id="home-title" tabindex="-1">' in js
    assert '<h1 class="pl-title">' in js
    assert "<span class=\"pl-title\">" not in js
    assert "function focusForStep(step)" in js
    assert 'role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done}"' in js
    assert '<div class="panel report-hero" tabindex="-1">' in js
    assert '<h1 class="sr-only">Score report:' in js
    # on-popstate / boot paths still route through the same renderers
    assert "function renderReport()" in js and "hero.focus({ preventScroll: true })" in js


# ---------------------------------------------------------------- 30: viz alt text
def test_viz_drawing_is_aria_hidden_with_text_alternative():
    js = _js()
    assert '<p class="sr-only viz-alt" id="viz-state-text">${esc(vizSummary(decision))}</p>' in js
    assert 'id="viz-panel" class="viz-panel" aria-hidden="true"' in js
    assert 'role="img" aria-label="${esc(vizSummary(decision))}"' not in js
    assert "function setVizAlt(text)" in js
    assert "setVizAlt(" in js and "After option ${key}:" in js
    assert '<i class="live" aria-hidden="true"></i>' in js
    assert '<svg viewBox="0 0 84 84" aria-hidden="true" focusable="false">' in js


# ---------------------------------------------------------------- 14: skeletons
def test_home_loading_skeleton():
    js = _js()
    assert "function renderHomeSkeleton()" in js
    assert 'aria-busy="true" aria-label="Loading cases"' in js
    assert '<div class="sk-card" aria-hidden="true">' in js
    assert js.count("${card}${card}${card}") == 1
    assert '<div class="sk sk-title" aria-hidden="true"></div>' in js
    assert 'Loading cases…' in js
    css = _css()
    assert ".sk-card{" in css and ".sk::after{" in css
    assert "animation:dsds-shimmer 1.4s ease-in-out infinite" in css
    assert "function loadHome()" in js and "renderHomeSkeleton();" in js


# ---------------------------------------------------------------- 20: empty/error
def test_home_empty_error_and_answer_error_states():
    js = _js()
    assert "function renderHomeError(err)" in js
    assert "function renderHomeEmpty()" in js
    assert "Could not load the case list" in js
    assert "No cases yet" in js
    assert 'id="homeRetry" data-action="retry-home"' in js
    assert "No cases are published right now" in js
    assert "if (!cases.length)" in js
    assert "renderHomeEmpty();" in js

    assert "state.answerError = { decisionId: decision.id, key, message: msg };" in js
    assert "Your answer was not saved" in js
    assert "data-action=\"retry-answer\"" in js
    assert "submitAnswer(decision, err.key)" in js
    assert "window.alert(msg)" not in js  # answer failures render inline, never a modal
    assert "state.answerError = null;" in js  # cleared on next step / retry

    css = _css()
    assert ".state-box.state-error{" in css
    assert ".state-actions{" in css
    assert ".answer-error{" in css


# ---------------------------------------------------------------- 62/63 UI
def test_review_badge_client_id_and_due_list():
    js = _js()
    assert 'const CLIENT_KEY = "dsds.client.v1";' in js
    assert "localStorage.getItem(CLIENT_KEY)" in js
    assert "localStorage.setItem(CLIENT_KEY, id)" in js
    assert "`/api/review?client=${encodeURIComponent(cid)}`" in js
    assert "function updateReviewPill()" in js
    assert "function renderReviewSection()" in js
    assert "Number(q.due_count)" in js
    assert "el.hidden = true;" in js  # hides silently when API fails / not on home
    assert "state.review = null; // badge hides silently" in js
    # client is sent with both POSTs so the queue fills automatically
    assert "client: clientId()," in js
    assert "decision_id: decision.id, choice_key: key, client: clientId()" in js
    assert 'class="review-item"' in js
    assert 'href="${DSDS_BASE}/play/${encodeURIComponent(it.case_id)}"' in js
    assert "id=\"review\" aria-labelledby=\"review-title\"" in js
    assert "review-list" in js and "rv-meta" in js

    html = _index()
    assert 'class="pill review-pill" id="review-pill" href="#review" hidden' in html
    assert 'id="review-count"' in html
    css = _css()
    assert ".review-pill[hidden]{display:none!important}" in css
    assert ".review-item{" in css


# ---------------------------------------------------------------- live checks
def test_live_shell_and_review_queue_accept_client():
    r = client.get("/")
    assert r.status_code == 200
    html = r.text
    assert '<a class="skip-link" href="#main">Skip to content</a>' in html
    assert 'id="sr-live"' in html and 'id="sr-progress"' in html
    assert 'id="review-pill"' in html

    cid = "a11y-test-client"
    q = client.get("/api/review", params={"client": cid})
    assert q.status_code == 200
    payload = q.json()
    assert payload["due_count"] == 0
    assert payload["due"] == []
    assert "next_due_at" in payload

    case = client.get("/api/cases").json()["cases"][0]
    detail = client.get(f"/api/cases/{case['id']}").json()
    decisions = [
        *detail["setup_decisions"],
        *[s["decision"] for s in detail["stages"]],
        *detail["closing_decisions"],
        *detail["reflection_questions"],
    ]
    decision = decisions[0]
    keys = [o["key"] for o in decision["options"]]
    # send every option until one scores below 3; that miss must be queued for this client
    missed = False
    for key in keys:
        a = client.post(
            f"/api/cases/{case['id']}/answer",
            json={"decision_id": decision["id"], "choice_key": key, "client": cid},
        )
        assert a.status_code == 200
        if a.json()["score"] < 3:
            missed = True
            break
    assert missed, "expected at least one option of the first decision to score below 3"
    # a fresh miss is scheduled one day out, so it is next_due_at now, not due yet
    q2 = client.get("/api/review", params={"client": cid})
    assert q2.status_code == 200
    payload2 = q2.json()
    assert payload2["due_count"] == 0
    assert payload2["next_due_at"] is not None
    # once its interval passes it shows up in due[] (what the badge and list read)
    later = store.review_queue(cid, now=time.time() + 2 * 86400)
    assert later["due_count"] == len(later["due"]) >= 1
    assert any(
        item["case_id"] == case["id"] and item["decision_id"] == decision["id"]
        for item in later["due"]
    )
