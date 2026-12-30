/**
 * DSDS student SPA — home catalog + guided MCQ play + score report.
 *
 * Features: server+local resume (exact stage/decision), best-answer
 * rationale after every answer, review-missed replay, keyboard A–D/Enter
 * with focus management, progress export/import, next-unit links.
 */

const $main = () => document.getElementById("main");
const $pill = () => document.getElementById("score-pill");

/* item 68 — UI chrome strings come from the shared dictionary (static/i18n.js, loaded before this file). */
const L = (key, vars) => (window.PlatformI18n ? window.PlatformI18n.t(key, vars) : key);

const state = {
  view: "home", // home | play | report
  cases: [],
  caseData: null,
  // play state
  phase: "intro", // intro | ops | decision | feedback | done
  stepIndex: 0, // index into flat steps
  steps: [], // built from case
  answers: [], // {decision_id, choice_key, grade}
  earned: 0,
  maximum: 0,
  pendingGrade: null,
  demo: null, // { decisionId, key, graded } — the answered question's animated demo
  selectedKey: null,
  busy: false,
  inflight: null, // decision id whose grade request is in flight
  animating: false,
  vizInstance: null, // active window.DSDSViz instance (null when viz.js is absent)
  report: null,
  // resume / modes
  resumed: false,
  missedIds: null, // Set of decision ids when replaying missed decisions
  practice: false, // missed-mode run: does not overwrite track progress
  currentUnit: null,
  review: null, // last /api/review payload for this client (null = unavailable)
  answerError: null, // { decisionId, key, message } after a failed answer POST
  lastAnnouncedStep: -1, // step index whose progress was last announced
};

// ---------- API ----------
const DSDS_BASE = location.pathname.startsWith("/dsds") ? "/dsds" : "";

/* One stable review client id per browser, created once and reused for all
   answer/session POSTs so missed decisions queue themselves for review. */
const CLIENT_KEY = "dsds.client.v1";

function newClientId() {
  const bytes = new Uint8Array(12);
  try {
    crypto.getRandomValues(bytes);
  } catch {
    for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
  }
  return "c-" + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

function clientId() {
  try {
    let id = localStorage.getItem(CLIENT_KEY);
    if (!id || !/^[A-Za-z0-9_.:-]{1,64}$/.test(id)) {
      id = newClientId();
      localStorage.setItem(CLIENT_KEY, id);
    }
    return id;
  } catch {
    return null;
  }
}

async function loadReview() {
  const cid = clientId();
  if (!cid) {
    state.review = null;
    updateReviewPill();
    return;
  }
  try {
    const data = await api(`/api/review?client=${encodeURIComponent(cid)}`);
    state.review = data && typeof data === "object" ? data : null;
  } catch {
    state.review = null; // badge hides silently, play is unaffected
  }
  updateReviewPill();
}

function updateReviewPill() {
  const el = document.getElementById("review-pill");
  if (!el) return;
  const q = state.review;
  const n = q && Number.isFinite(Number(q.due_count)) ? Number(q.due_count) : 0;
  if (state.view !== "home" || !q || n <= 0) {
    el.hidden = true;
    return;
  }
  el.hidden = false;
  const count = document.getElementById("review-count");
  if (count) count.textContent = String(n);
  el.setAttribute("aria-label", n === 1 ? L("dsds.home.review.ariaOne") : L("dsds.home.review.aria", { n }));
}

function announceProgress(msg) {
  const live = document.getElementById("sr-progress");
  if (live) live.textContent = msg;
}

function focusMainHeading() {
  const main = $main();
  const target = main
    ? main.querySelector("h1") || main.querySelector(".report-hero, [data-focus-target]")
    : null;
  if (!target) return;
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  try {
    target.focus({ preventScroll: true });
  } catch {
    target.focus();
  }
}

async function api(path, opts = {}) {
  const res = await fetch(`${DSDS_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || res.statusText || "Request failed");
    err.status = res.status;
    throw err;
  }
  return data;
}

// ---------- routing ----------
function routeFromLocation() {
  const path = location.pathname.replace(/\/+$/, "") || "/";
  const localPath = DSDS_BASE && path.startsWith(DSDS_BASE)
    ? path.slice(DSDS_BASE.length) || "/"
    : path;
  const m = localPath.match(/^\/play\/([a-z0-9_]+)$/i);
  if (m) {
    const missed = new URLSearchParams(location.search).get("missed") === "1";
    return { view: "play", caseId: m[1], missed };
  }
  if (localPath === "/report") return { view: "report", missed: false };
  return { view: "home", missed: false };
}

function syncUrl(url, { replace = false } = {}) {
  const target = DSDS_BASE && url.startsWith(DSDS_BASE)
    ? url
    : DSDS_BASE && url.startsWith("/")
      ? `${DSDS_BASE}${url}`
      : url;
  if (replace) history.replaceState({}, "", target);
  else history.pushState({}, "", target);
}

function navigate(url, { replace = false } = {}) {
  syncUrl(url, { replace });
  boot();
}

window.addEventListener("popstate", () => boot());

/* Skip link: move focus (not just the scroll position) to <main>. */
document.addEventListener("click", (e) => {
  const skip = e.target.closest(".skip-link");
  if (!skip) return;
  const target = document.getElementById("main");
  if (!target) return;
  e.preventDefault();
  try { target.focus({ preventScroll: true }); } catch { target.focus(); }
  if (prefersReducedMotion()) target.scrollIntoView();
  else target.scrollIntoView({ behavior: "smooth", block: "start" });
});

/* Retry buttons live in error/empty states that are painted imperatively. */
document.addEventListener("click", (e) => {
  const retry = e.target.closest("[data-action='retry-home']");
  if (retry) {
    e.preventDefault();
    loadHome();
  }
});

document.addEventListener("click", (e) => {
  const a = e.target.closest("a[href]");
  if (!a) return;
  const href = a.getAttribute("href") || "";
  // SPA routes only
  if (!href.startsWith("/") || href.startsWith("//")) return;
  // When mounted under /dsds, links that leave the module (the platform hub at
  // "/" and the other modules) must do a real navigation, not a DSDS route.
  if (
    DSDS_BASE &&
    href !== DSDS_BASE &&
    !href.startsWith(`${DSDS_BASE}/`) &&
    !href.startsWith(`${DSDS_BASE}?`) &&
    !href.startsWith(`${DSDS_BASE}#`)
  ) return;
  if (a.target === "_blank" || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  if (a.dataset.nav === "replay" || a.dataset.nav === "resume") return; // handled directly
  const caseMatch = href.match(/\/play\/([a-z0-9_]+)/i);
  if (caseMatch) rememberUnit(caseMatch[1]);
  e.preventDefault();
  navigate(href);
});

// ---------- helpers ----------
function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function scoreDots(n) {
  let h = "";
  for (let i = 1; i <= 5; i++) {
    h += `<span class="${i <= n ? "on" : "off"}">${i <= n ? "●" : "○"}</span>`;
  }
  return h;
}

function scoreClass(n) {
  if (n >= 5) return "good";
  if (n >= 3) return "mid";
  return "low";
}

function pillClass(pct) {
  if (pct >= 75) return "good";
  if (pct >= 50) return "mid";
  return "low";
}

function isDecisionStep(s) {
  return !!s && (s.type === "decision" || s.type === "stage");
}

function announce(msg) {
  const live = document.getElementById("sr-live");
  if (live) live.textContent = msg;
}

/* item 19 — shared toast for saves, exports and API errors (no-op without toast.js) */
function toast(message, type = "info") {
  if (window.PlatformToast) window.PlatformToast.show(message, { type });
}

/* item 18 — printing the report opens the folded debrief, then restores it */
let printOpened = [];
window.addEventListener("beforeprint", () => {
  printOpened = Array.from(document.querySelectorAll("details.debrief-fold:not([open])"));
  printOpened.forEach((d) => { d.open = true; });
});
window.addEventListener("afterprint", () => {
  printOpened.forEach((d) => { d.open = false; });
  printOpened = [];
});

function updatePill() {
  const el = $pill();
  if (!el) return;
  if (state.view !== "play" || !state.maximum) {
    el.hidden = true;
    return;
  }
  const pct = Math.round((100 * state.earned) / state.maximum);
  el.hidden = false;
  el.className = `pill ${pillClass(pct)}`;
  el.textContent = `${state.earned.toFixed(1)} / ${state.maximum.toFixed(1)}  (${pct}%)`;
}

function buildSteps(caseData, missedIds = null) {
  const steps = [];
  if (!missedIds) {
    // No intro/ops click gate: the first decision is the first screen. The two
    // slots stay in the list (never rendered) so session step_index values
    // saved before this change still land on the same decision.
    steps.push({ type: "intro", skipped: true });
    steps.push({ type: "ops", skipped: true });
  }
  const keep = (d) => !missedIds || missedIds.has(d.id);
  for (const d of caseData.setup_decisions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Setup", sectionKey: "dsds.play.sec.setup", decision: d });
  }
  for (const s of caseData.stages || []) {
    if (!keep(s.decision)) continue;
    steps.push({
      type: "stage",
      stage: s,
      decision: s.decision,
      section: `Stage ${s.stage}`,
      sectionKey: "dsds.play.stage",
      sectionN: s.stage,
    });
  }
  for (const d of caseData.closing_decisions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Lock the design", sectionKey: "dsds.play.sec.lock", decision: d });
  }
  for (const d of caseData.reflection_questions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Reflect", sectionKey: "dsds.play.sec.reflect", decision: d });
  }
  return steps;
}

/** Progress derived from THIS run's steps (so missed-mode totals are honest). */
function decisionProgress() {
  const decSteps = state.steps.filter(isDecisionStep);
  const ids = new Set(decSteps.map((s) => s.decision.id));
  const done = state.answers.filter((a) => ids.has(a.decision_id)).length;
  return { done: Math.min(done, decSteps.length), total: decSteps.length };
}

// ---------- local progress: which cases are done, and how well ----------
const PROGRESS_KEY = "dsds.progress.v1";
const UNIT_KEY = "dsds.unit.v1";
const REPORT_PREFIX = "dsds.report.v1.";
const SESSION_PREFIX = "dsds.session.v1.";

function loadProgress() {
  try { return JSON.parse(localStorage.getItem(PROGRESS_KEY)) || {}; }
  catch { return {}; }
}

function saveCase(caseId, data) {
  try {
    const all = loadProgress();
    all[caseId] = { ...(all[caseId] || {}), ...data, at: Date.now() };
    localStorage.setItem(PROGRESS_KEY, JSON.stringify(all));
  } catch { /* storage blocked - progress is best-effort */ }
}

function rememberUnit(caseId) {
  try { localStorage.setItem(UNIT_KEY, caseId); } catch { /* ignore */ }
  state.currentUnit = caseId;
}

function loadUnit() {
  try {
    const q = new URLSearchParams(location.search).get("unit");
    return q || localStorage.getItem(UNIT_KEY) || state.currentUnit || null;
  } catch { return state.currentUnit || null; }
}

function saveLastReport(caseId, report) {
  try {
    localStorage.setItem(REPORT_PREFIX + caseId, JSON.stringify({ report, at: Date.now() }));
  } catch { /* ignore */ }
}

function loadLastReport(caseId) {
  try { return JSON.parse(localStorage.getItem(REPORT_PREFIX + caseId)) || null; }
  catch { return null; }
}

/* ---- session persistence: local first, server as backup ---- */
function saveLocalSession() {
  if (!state.caseData || state.practice) return;
  try {
    localStorage.setItem(
      SESSION_PREFIX + state.caseData.id,
      JSON.stringify({
        answers: state.answers.map((a) => ({
          decision_id: a.decision_id,
          choice_key: a.choice_key,
          grade: a.grade,
        })),
        step_index: state.stepIndex,
        updated_at: Date.now(),
      })
    );
  } catch { /* storage blocked */ }
}

function readLocalSession(caseId) {
  try {
    const raw = localStorage.getItem(SESSION_PREFIX + caseId);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

function clearLocalSession(caseId) {
  try { localStorage.removeItem(SESSION_PREFIX + caseId); } catch { /* ignore */ }
}

async function saveServerSession() {
  if (!state.caseData || state.practice) return;
  const step = state.steps[state.stepIndex];
  const stage = step && step.type === "stage" ? step.stage.stage : null;
  try {
    await api(`/api/cases/${state.caseData.id}/session`, {
      method: "POST",
      body: JSON.stringify({
        answers: state.answers.map((a) => ({
          decision_id: a.decision_id,
          choice_key: a.choice_key,
        })),
        step_index: state.stepIndex,
        stage,
        client: clientId(),
      }),
    });
  } catch { /* offline / old server: local session still works */ }
}

function persistSession() {
  saveLocalSession();
  saveServerSession(); // fire-and-forget backup
}

async function clearServerSession(caseId) {
  try { await api(`/api/cases/${caseId}/session`, { method: "DELETE" }); }
  catch { /* nothing saved or old server */ }
}

/* ---- progress export / import (validated against known case ids) ---- */
function sanitizeProgress(raw, knownIds) {
  const source = raw && typeof raw === "object" && raw.cases && typeof raw.cases === "object"
    ? raw.cases
    : raw && typeof raw === "object" ? raw : {};
  const clean = {};
  const skipped = [];
  for (const [id, val] of Object.entries(source)) {
    if (!knownIds.has(id) || !val || typeof val !== "object") {
      skipped.push(id);
      continue;
    }
    const entry = {};
    if (val.percent != null && Number.isFinite(Number(val.percent))) {
      entry.percent = Math.max(0, Math.min(100, Math.round(Number(val.percent))));
    }
    if (typeof val.title === "string") entry.title = val.title.slice(0, 200);
    if (val.decisions != null && Number.isFinite(Number(val.decisions))) {
      entry.decisions = Math.max(0, Math.round(Number(val.decisions)));
    }
    if (!Object.keys(entry).length) {
      skipped.push(id);
      continue;
    }
    entry.at = Date.now();
    clean[id] = entry;
  }
  return { progress: clean, skipped };
}

function exportProgress() {
  const payload = {
    schema: "dsds.progress.v1",
    exported_at: new Date().toISOString(),
    cases: loadProgress(),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "dsds-progress.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  announce("Progress exported.");
  toast("Progress exported.", "success");
}

async function importProgressFile(file) {
  let parsed;
  try { parsed = JSON.parse(await file.text()); }
  catch { toast("That file is not valid JSON. Nothing imported.", "error"); return; }
  const known = new Set(state.cases.map((c) => c.id));
  const { progress, skipped } = sanitizeProgress(parsed, known);
  const incoming = Object.keys(progress);
  if (!incoming.length) {
    toast("No known DSDS cases found in that file. Nothing imported.", "error");
    return;
  }
  const merged = loadProgress();
  for (const id of incoming) merged[id] = progress[id];
  try { localStorage.setItem(PROGRESS_KEY, JSON.stringify(merged)); }
  catch { toast("Could not save progress (storage blocked).", "error"); return; }
  renderHome();
  toast(
    (incoming.length === 1 ? L("dsds.home.importedOne") : L("dsds.home.imported", { n: incoming.length })) +
      (skipped.length
        ? skipped.length === 1
          ? L("dsds.home.skippedOne")
          : L("dsds.home.skipped", { n: skipped.length })
        : ""),
    "success"
  );
}

function renderReviewSection() {
  const q = state.review;
  const due = q && Array.isArray(q.due) ? q.due : [];
  if (!due.length) return "";
  const known = new Map((state.cases || []).map((c) => [c.id, c]));
  const items = due
    .map((it) => {
      const c = known.get(it.case_id) || {};
      const title = c.title || it.case_id;
      const days = Number(it.interval_days);
      const meta =
        L("dsds.home.review.meta", { id: esc(it.decision_id) }) +
        (Number.isFinite(days)
          ? days === 1
            ? L("dsds.home.review.intervalOne")
            : L("dsds.home.review.interval", { n: days })
          : "");
      return `<li>
        <a class="review-item" href="${DSDS_BASE}/play/${encodeURIComponent(it.case_id)}" data-nav="play" data-case="${esc(
          it.case_id
        )}">
          <span>
            <span class="rv-case">${esc(title)}</span>
            <span class="rv-meta">${meta}</span>
          </span>
          <span class="rv-go" aria-hidden="true">${L("dsds.home.review.go")}</span>
        </a>
      </li>`;
    })
    .join("");
  return `
    <section class="review-section" id="review" aria-labelledby="review-title">
      <div class="review-head">
        <h2 id="review-title">${L("dsds.home.review.title")}</h2>
        <span class="review-count" aria-hidden="true">${due.length}</span>
      </div>
      <p class="muted">${L("dsds.home.review.blurb")}</p>
      <ul class="review-list">${items}</ul>
    </section>`;
}

/* ---- loading skeleton + empty/error states (items 14, 20) ---- */
function renderHomeSkeleton() {
  const card = `
    <div class="sk-card" aria-hidden="true">
      <div class="sk sm"></div>
      <div class="sk lg"></div>
      <div class="sk md"></div>
      <div class="sk long"></div>
    </div>`;
  $main().innerHTML = `
    <div class="home-skeleton" aria-busy="true" aria-label="${L("dsds.home.loading.aria")}">
      <div class="sk sk-title" aria-hidden="true"></div>
      <div class="sk sk-line" aria-hidden="true"></div>
      <div class="sk sk-line short" aria-hidden="true"></div>
      <div class="case-grid">${card}${card}${card}</div>
      <p class="sr-only" role="status" aria-live="polite">${L("dsds.home.loading.text")}</p>
    </div>`;
}

function renderHomeError(err) {
  const detail = err && err.message ? err.message : "Request failed";
  $main().innerHTML = `
    <div class="state-box state-error" role="alert">
      <h2>${L("dsds.home.error.title")}</h2>
      <p>${L("dsds.home.error.lead", { detail: esc(detail) })}</p>
      <div class="state-actions">
        <button class="btn btn-primary" type="button" id="homeRetry" data-action="retry-home">${L("dsds.home.retry")}</button>
      </div>
    </div>`;
  updatePill();
  updateReviewPill();
  const btn = document.getElementById("homeRetry");
  if (btn) btn.focus();
}

function renderHomeEmpty() {
  $main().innerHTML = `
    <div class="state-box state-empty">
      <h2 tabindex="-1">${L("dsds.home.empty.title")}</h2>
      <p>${L("dsds.home.empty.lead")}</p>
      <div class="state-actions">
        <button class="btn btn-primary" type="button" id="homeRetry" data-action="retry-home">${L("dsds.home.retry")}</button>
      </div>
    </div>`;
  const h = $main().querySelector("h2");
  if (h) h.focus();
}

function renderHome() {
  setPlayChrome(false);
  setDemoChrome(false);
  const cases = state.cases;
  const progress = loadProgress();
  const done = cases.filter((c) => progress[c.id] && progress[c.id].percent != null);
  const nextUp = cases.find((c) => !progress[c.id] || progress[c.id].percent == null) || cases[0];
  const avg = done.length
    ? Math.round(done.reduce((a, c) => a + (progress[c.id].percent || 0), 0) / done.length)
    : 0;
  const currentUnit = loadUnit();
  state.currentUnit = currentUnit;

  $main().innerHTML = `
    <div class="home">
      <section class="home-hero">
        <h1 id="home-title" tabindex="-1">${L("dsds.home.title")}</h1>
        <p class="lead">${L("dsds.home.lead")}</p>
      </section>

      <section class="track-bar" aria-label="${L("dsds.home.trackAria")}">
        <div class="track-ring">
          <svg viewBox="0 0 84 84" aria-hidden="true" focusable="false">
            <circle cx="42" cy="42" r="34" class="trk"/>
            <circle cx="42" cy="42" r="34" class="val" style="stroke-dasharray:213.6;stroke-dashoffset:${
              213.6 - 213.6 * (avg / 100)}"/>
          </svg>
          <b>${avg}<sup>%</sup></b>
        </div>
        <div class="track-copy">
          <h2>${done.length ? L("dsds.home.progress") : L("dsds.home.startTrack")}</h2>
          <p>${
            done.length
              ? L("dsds.home.trackSummary", { done: done.length, total: cases.length, avg }) +
                (nextUp ? L("dsds.home.nextUp", { title: esc(nextUp.title) }) : L("dsds.home.complete"))
              : L("dsds.home.intro", { n: cases.length })
          }</p>
          <details class="track-tools">
            <summary>${L("dsds.home.tools")}</summary>
            <div class="pp-tools">
              <button class="btn btn-ghost btn-sm" type="button" data-action="export-progress">${L("dsds.home.export")}</button>
              <label class="btn btn-ghost btn-sm" for="import-progress">${L("dsds.home.import")}
                <input id="import-progress" type="file" accept="application/json,.json" data-action="import-progress" hidden />
              </label>
            </div>
          </details>
        </div>
        ${
          nextUp
            ? `<a class="btn btn-primary pp-cta" href="${DSDS_BASE}/play/${esc(nextUp.id)}" data-nav="play">
                ${done.length ? L("dsds.home.cta.continue") : L("dsds.home.cta.startFirst")} →</a>`
            : ""
        }
      </section>

      ${renderReviewSection()}

      <div class="case-grid">
        ${cases
          .map((c, i) => {
            const p = progress[c.id] || {};
            const complete = p.percent != null;
            const pct = complete ? Math.max(0, Math.min(100, Number(p.percent) || 0)) : 0;
            const dots = Array.from(
              { length: 5 },
              (_, k) => `<i class="${complete && pct >= (k + 1) * 20 - 10 ? "on" : ""}"></i>`
            ).join("");
            return `
        <a class="case-card ${complete ? "is-complete" : c === nextUp ? "is-next" : ""} ${c.id === currentUnit ? "is-current" : ""}"
           href="${DSDS_BASE}/play/${esc(c.id)}" data-nav="play" data-case="${esc(c.id)}">
          <span class="cc-top">
            <span class="cc-unit">${L("dsds.home.unit", { n: i + 1 })}</span>
            <span class="cc-level">${L("dsds.home.level", { n: c.difficulty })}</span>
          </span>
          <h2>${esc(c.title)}</h2>
          <p class="blurb">${esc(c.blurb)}</p>
          <span class="cc-foot">
            <span class="progress-dots" aria-hidden="true">${dots}</span>
            <span class="sr-only">${complete ? L("dsds.home.pct", { pct }) : L("dsds.home.notStarted")}</span>
            <span class="cc-go">${complete ? L("dsds.home.playAgain") : c === nextUp && done.length ? L("dsds.home.cta.continue") : L("dsds.home.start")} →</span>
          </span>
        </a>`;
          })
          .join("")}
      </div>
    </div>
  `;
  updatePill();
  updateReviewPill();
  focusMainHeading();

  $main().querySelectorAll("[data-action='export-progress']").forEach((btn) => {
    btn.addEventListener("click", exportProgress);
  });
  const fileInput = $main().querySelector("[data-action='import-progress']");
  if (fileInput) {
    fileInput.addEventListener("change", async () => {
      const f = fileInput.files && fileInput.files[0];
      if (f) await importProgressFile(f);
      fileInput.value = "";
    });
  }
  $main().querySelectorAll("[data-case]").forEach((el) => {
    el.addEventListener("click", () => rememberUnit(el.getAttribute("data-case")));
  });
}

/* Play view chrome: normal page flow with a sticky top strip. */
function setPlayChrome(on) {
  document.body.classList.toggle("is-play", !!on);
  document.body.classList.toggle("is-page", !on);
  if (!on) setDemoChrome(false);
}

/** Demo view: after a choice, the visualizer takes over and every other panel hides. */
function setDemoChrome(on) {
  document.body.classList.toggle("is-demo", !!on);
}

/** The story + preview + briefing live in one fold: open on desktop, closed on phones. */
function syncCtxFold(open) {
  const details = document.querySelector(".ctx-fold");
  if (!details) return;
  if (typeof open === "boolean") details.open = open;
  else details.open = window.matchMedia("(min-width: 941px)").matches;
}

/** Skip the legacy intro/ops slots: the first rendered step is the first decision. */
function normalizeStepIndex() {
  while (state.stepIndex < state.steps.length && !isDecisionStep(state.steps[state.stepIndex])) {
    state.stepIndex += 1;
  }
}

function prefersReducedMotion() {
  try {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  } catch {
    return false;
  }
}

function scrollToTop() {
  try {
    window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
  } catch {
    window.scrollTo(0, 0);
  }
}

/* ---------------- visualizer bridge: window.DSDSViz is optional ---------------- */
function vizSpecOf(decision) {
  return decision && decision.viz && typeof decision.viz === "object" ? decision.viz : null;
}

function destroyViz() {
  if (state.vizInstance) {
    try {
      state.vizInstance.destroy();
    } catch { /* viz is best-effort */ }
  }
  state.vizInstance = null;
  if (state.vizMo) {
    try { state.vizMo.disconnect(); } catch { /* noop */ }
    state.vizMo = null;
  }
  const host = document.getElementById("viz-panel");
  if (host && host.__vizRO) {
    try { host.__vizRO.disconnect(); } catch { /* noop */ }
  }
}

/** Fade the bottom of the visualizer card only while there is more to scroll to. */
function updateVizScroll(host) {
  if (!host) return;
  const card = host.closest(".viz-card");
  if (!card) return;
  const more = host.scrollHeight - host.clientHeight > 2;
  const atEnd = host.scrollTop + host.clientHeight >= host.scrollHeight - 2;
  card.classList.toggle("can-scroll", more && !atEnd);
}

function watchVizScroll(host) {
  updateVizScroll(host);
  if (host.dataset.scrollWatched) return;
  host.dataset.scrollWatched = "1";
  host.addEventListener("scroll", () => updateVizScroll(host), { passive: true });
  try {
    if (typeof ResizeObserver === "function") {
      const ro = new ResizeObserver(() => updateVizScroll(host));
      ro.observe(host);
      ro.observe(host.firstElementChild || host);
      host.__vizRO = ro;
    }
  } catch { /* the fade is an affordance, never required */ }
}

function vizSummary(decision) {
  const spec = vizSpecOf(decision);
  if (!spec) return L("dsds.play.structure");
  const items = Array.isArray(spec.items) ? spec.items.join(", ") : "";
  const touched = Array.isArray(spec.touched) && spec.touched.length
    ? L("dsds.play.vizTouched", { list: spec.touched.join(", ") })
    : "";
  const count = Array.isArray(spec.items) ? spec.items.length : 0;
  return L("dsds.play.vizSummary", { structure: spec.structure || "structure", n: count, items }) + touched;
}

function mountViz(decision) {
  const host = document.getElementById("viz-panel");
  if (!host) return;
  const spec = vizSpecOf(decision);
  if (!spec) {
    host.innerHTML = `<p class="viz-fallback muted">${esc(L("dsds.play.vizNoSpec"))}</p>`;
    return;
  }
  const api = window.DSDSViz;
  if (!api || typeof api.create !== "function") {
    host.innerHTML = `<p class="viz-fallback muted">${esc(L("dsds.play.vizUnavailable"))}</p>`;
    return;
  }
  try {
    const inst = api.create(host, { speed: 0.85 });
    if (!inst || typeof inst.render !== "function") throw new Error("viz instance has no render()");
    inst.render(spec);
    state.vizInstance = inst;
    host.classList.add("has-viz");
    watchVizScroll(host);
  } catch {
    state.vizInstance = null;
    host.classList.remove("has-viz");
    host.innerHTML = `<p class="viz-fallback muted">${esc(L("dsds.play.vizFailed"))}</p>`;
  }
  if (!state.vizInstance) {
    const card = host.closest(".viz-card");
    if (card) card.classList.remove("can-scroll");
  }
}

/* ---------------- cost badges (#32) + live operation counters (#31) ---------------- */
function costUnit(decision) {
  const c = decision && decision.cost;
  if (c && typeof c === "object" && c.unit) return String(c.unit);
  const vc = decision && decision.viz && decision.viz.cost;
  if (vc && typeof vc === "object" && vc.unit) return String(vc.unit);
  return "ops";
}

function costInfo(decision, key) {
  if (!decision) return null;
  const costs = decision.option_costs;
  let raw = costs && typeof costs === "object" ? costs[key] : null;
  if (raw == null) {
    const out = decision.viz && decision.viz.outcomes ? decision.viz.outcomes[key] : null;
    if (out) raw = { label: out.cost, ops: out.ops };
  }
  if (raw == null) return null;
  if (typeof raw === "string") return { label: raw, ops: null };
  if (typeof raw !== "object") return null;
  const ops = raw.ops != null && Number.isFinite(Number(raw.ops)) ? Number(raw.ops) : null;
  const label = raw.label != null ? String(raw.label) : "";
  if (!label && ops == null) return null;
  return { label, ops };
}

function chosenOps(decision) {
  if (!decision || !state.selectedKey) return null;
  const info = costInfo(decision, state.selectedKey);
  if (info && info.ops != null) return info.ops;
  const c = decision.cost;
  if (c && typeof c === "object" && c.ops != null && Number.isFinite(Number(c.ops))) return Number(c.ops);
  return null;
}

/** Before answering: the O(…) badge. After answering: the same badge plus live ops. */
function costBadge(decision, key, locked) {
  const info = costInfo(decision, key);
  if (!info) return "";
  if (!locked) {
    return info.label
      ? `<span class="cost-badge" data-cost-for="${esc(key)}" title="${esc(L("dsds.play.costHint"))}">${esc(info.label)}</span>`
      : "";
  }
  const label = info.label ? `<span class="cost-label">${esc(info.label)}</span>` : "";
  const ops = info.ops != null
    ? `${label ? " · " : ""}<b data-count-to="${info.ops}">${info.ops}</b> ${esc(opsUnit(info.ops, costUnit(decision)))}`
    : "";
  if (!label && !ops) return "";
  return `<span class="cost-badge is-live" data-cost-for="${esc(key)}" title="${esc(L("dsds.play.liveOpsTitle"))}">${label}${ops}</span>`;
}

/** "1 scan" but "6 scans" — the API sends units as singular or plural words. */
function opsUnit(ops, unit) {
  const raw = String(unit || "ops").trim() || "ops";
  if (Number(ops) === 1) {
    return /s$/i.test(raw) && !/(sh|ch|x|z)$/i.test(raw) ? raw.slice(0, -1) : raw;
  }
  if (/(sh|ch|x|z)$/i.test(raw)) return `${raw}es`;
  if (/s$/i.test(raw)) return raw;
  return `${raw}s`;
}

function animateCount(el, to, duration = 520) {
  if (!el) return;
  const target = Number(to);
  if (!Number.isFinite(target) || target <= 0 || prefersReducedMotion()) return;
  const started = performance.now();
  const tick = (now) => {
    const t = Math.min(1, (now - started) / duration);
    el.textContent = String(Math.round(t * target));
    if (t < 1) requestAnimationFrame(tick);
  };
  el.textContent = "0";
  requestAnimationFrame(tick);
}

/** Count every badge and the viz live counter up to its final value. */
function animateOps(root) {
  if (!root) return;
  root.querySelectorAll("[data-count-to]").forEach((el) => animateCount(el, el.getAttribute("data-count-to")));
  const live = root.querySelector("[data-live-n]");
  if (live) animateCount(live, live.getAttribute("data-live-to"));
}

function oneSentence(text) {
  const s = String(text || "").trim().replace(/\s+/g, " ");
  if (!s) return "";
  const parts = (s.match(/[^.!?]+[.!?]+(?=\s|$)/g) || []).map((x) => x.trim());
  if (!parts.length) return s;
  // Skip a bare "Yes." / "No." interjection so the result line carries content.
  const i = /^(yes|no|right|correct|exactly|true)[.!]$/i.test(parts[0]) && parts.length > 1 ? 1 : 0;
  return parts[i];
}

/* ---------------- play screen ---------------- */
function playHeaderHtml(decNo, total, done, pct, compact) {
  const title = esc(state.caseData.title);
  const mode = state.practice ? ` <em class="mode-tag">${esc(L("dsds.play.modeTag"))}</em>` : "";
  const brand = compact
    ? `<a class="brand demo-brand" href="${DSDS_BASE}/" data-nav="home" aria-label="${esc(L("dsds.play.homeAria"))}"><span class="brand-mark" aria-hidden="true">DSDS</span></a>`
    : "";
  return `
    <div class="${compact ? "demo-head" : "play-progress"}">
      <div class="${compact ? "demo-head-row" : "progress-label"}">
        ${brand}
        <h1 class="pl-title">${title}${mode}</h1>
        <span class="pl-count"><b>${esc(L("dsds.play.question", { n: decNo || 1, total }))}</b></span>
      </div>
      <div class="progress-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done}" aria-label="${esc(L("dsds.play.progressAria"))}"><div class="progress-fill" style="width:${pct}%"></div></div>
    </div>`;
}

/** "linked_list" -> "linked list" for narration copy. */
function prettyStructure(name) {
  return String(name || "structure").replace(/_/g, " ");
}

/** Short verdict line for the demo caption. */
function shortVerdict(graded) {
  if (!graded) return L("dsds.play.verdict.result");
  if (graded.is_best) return L("dsds.play.verdict.best");
  if (graded.score >= 3) return L("dsds.play.verdict.close");
  return L("dsds.play.verdict.notBest");
}

/** One readable sentence explaining the best choice. */
function demoWhy(graded) {
  if (!graded) return "";
  return oneSentence(graded.best_feedback || graded.best_rationale || graded.feedback || "");
}

/** A short story teaser shown above the question on small screens. */
function storyTeaser(step) {
  const s = step.stage;
  const text = (s && s.narrative) || (state.caseData && state.caseData.story) || "";
  if (!text) return "";
  const flat = String(text).replace(/\s+/g, " ").trim();
  const short = flat.length > 220 ? `${flat.slice(0, 217).trimEnd()}…` : flat;
  return `<p class="story-teaser">${esc(short)}</p>`;
}

/** Learning objectives (#61): shown above the first decision, before any answer. */
function renderObjectives() {
  const list = ((state.caseData || {}).objectives || []).filter(Boolean);
  if (!list.length) return "";
  return `<section class="objectives-box" aria-label="${esc(L("dsds.play.objectivesAria"))}">
      <strong>${esc(L("dsds.play.objectives"))}</strong>
      <ul>${list.map((o) => `<li>${esc(o)}</li>`).join("")}</ul>
    </section>`;
}

/** Demo view: only a slim header, the large visualizer, the caption and Continue. */
function renderDemo(decision, { decNo, total, done, pct }) {
  const graded = state.pendingGrade;
  const key = state.selectedKey;
  const spec = vizSpecOf(decision);
  const op = decision.operation || (spec && spec.op) || "";
  const ops = chosenOps(decision);
  const live = ops != null
    ? `<span class="viz-live" data-viz-live><b data-live-n data-live-to="${ops}">${ops}</b> ${esc(opsUnit(ops, costUnit(decision)))}</span>`
    : "";
  const why = demoWhy(graded);
  const opts = Array.isArray(decision.options) ? decision.options : [];
  const chosen = opts.find((o) => o && o.key === key);
  const chosenText = chosen && chosen.text ? chosen.text : "";
  const structureLabel = prettyStructure(spec && spec.structure);
  const bestLine = !graded.is_best && graded.best_text
    ? `<p class="demo-best"><span class="best-label">${esc(L("dsds.play.best"))}</span> <b>${esc(graded.best_key)}</b> — ${esc(graded.best_text)}</p>`
    : "";
  const more = [];
  if (graded.teaching_note) {
    more.push(`<p><strong>${esc(L("dsds.play.takeaway"))}</strong> ${esc(graded.teaching_note)}</p>`);
  }
  if (graded.best_path_summary) {
    more.push(`<p><strong>${esc(L("dsds.play.designSoFar"))}</strong> ${esc(graded.best_path_summary)}</p>`);
  }
  const deepDive = graded.deep_dive || "";
  return `
    <div class="demo-shell" data-demo="${esc(decision.id)}" data-demo-key="${esc(key || "")}">
      ${playHeaderHtml(decNo, total, done, pct, true)}
      ${chosenText ? `<p class="demo-ask"><span class="ask-key" aria-hidden="true">${esc(key || "?")}</span>${esc(L("dsds.play.youChose"))} <b>${esc(chosenText)}</b></p>` : ""}
      <p class="demo-narration" data-demo-narration aria-hidden="true">${esc(L("dsds.play.watch", { structure: structureLabel }))}</p>
      <div class="demo-stage" data-viz-stage aria-label="${esc(L("dsds.play.demoAria"))}">
        <p class="sr-only viz-alt" id="viz-state-text">${esc(vizSummary(decision))}</p>
        <div id="viz-panel" class="demo-viz" aria-hidden="true"></div>
      </div>
      <section class="demo-caption" role="status" aria-live="polite" aria-atomic="true" data-demo-caption>
        <div class="demo-score">
          <span class="score-dots" aria-hidden="true">${scoreDots(graded.score)}</span>
          <span class="score-num">${graded.score}/5</span>
          <span class="demo-verdict">${esc(shortVerdict(graded))}</span>
          ${live}
        </div>
        ${why ? `<p class="demo-why"><span class="why-label">${esc(L("dsds.play.keyIdea"))}</span> ${esc(why)}</p>` : ""}
        ${bestLine}
        ${more.length ? `<details class="demo-more"><summary>${esc(L("dsds.play.more"))}</summary>${more.join("")}</details>` : ""}
        ${deepDive ? `<details class="go-deeper"><summary>${esc(L("dsds.play.goDeeper"))}</summary><p class="deep-dive-text">${esc(deepDive)}</p></details>` : ""}
      </section>
      <div class="demo-actions">
        <button class="btn btn-ghost btn-lg" type="button" data-action="replay-demo">${esc(L("dsds.play.replay"))}</button>
        <button class="btn btn-primary btn-lg" type="button" data-action="next-after-grade">${esc(L("dsds.play.continue"))}</button>
      </div>
    </div>`;
}

/** Mirror the visualizer's live status into the big "what is happening" line. */
function watchDemoNarration(host) {
  const line = $main().querySelector("[data-demo-narration]");
  if (!host || !line || typeof MutationObserver !== "function") return;
  const sync = () => {
    const st = host.querySelector(".dsds-viz__status");
    const txt = st && st.textContent ? st.textContent.trim() : "";
    const done = !!host.querySelector(".dsds-viz.is-done");
    // Once the run finished, app.js writes the plain-English closing line; keep it.
    if (txt && !(done && line.classList.contains("is-done"))) line.textContent = txt;
    line.classList.toggle("is-done", done);
  };
  const mo = new MutationObserver(sync);
  mo.observe(host, { childList: true, subtree: true, characterData: true });
  state.vizMo = mo;
  sync();
}

/** Mount a fresh visualizer inside the demo stage and return the instance (or null). */
function mountDemoViz(decision) {
  const host = document.getElementById("viz-panel");
  if (!host) return null;
  const spec = vizSpecOf(decision);
  const api = window.DSDSViz;
  if (!spec || !api || typeof api.create !== "function") return null;
  try {
    const inst = api.create(host, { speed: 0.62 });
    if (!inst || typeof inst.render !== "function") throw new Error("viz instance has no render()");
    inst.render(spec);
    state.vizInstance = inst;
    host.classList.add("has-viz");
    return inst;
  } catch {
    state.vizInstance = null;
    return null;
  }
}

function renderPlay() {
  normalizeStepIndex();
  const step = state.steps[state.stepIndex];
  if (!step) {
    finishCase();
    return;
  }
  destroyViz();
  setPlayChrome(true);
  const decSteps = state.steps.filter(isDecisionStep);
  const decNo = decSteps.findIndex((s) => s.decision && s.decision.id === step.decision.id) + 1;
  const total = decSteps.length;
  const { done } = decisionProgress();
  const pct = total ? Math.round((100 * done) / total) : 0;
  const decision = step.decision;

  // Demo: an answered question shows only the animated structure, caption and Continue.
  if (state.demo && state.pendingGrade && state.demo.decisionId === decision.id) {
    setDemoChrome(true);
    $main().innerHTML = renderDemo(decision, { decNo: decNo || 1, total, done, pct });
    updatePill();
    updateReviewPill();
    const inst = mountDemoViz(decision);
    wirePlayHandlers(step);
    watchDemoNarration(document.getElementById("viz-panel"));
    if (!inst) {
      // No viz spec / engine: the caption alone is the clean result card.
      const stage = $main().querySelector("[data-viz-stage]");
      if (stage) stage.remove();
      state.demo.vizFailed = true;
    } else {
      const cont = $main().querySelector("[data-action='next-after-grade']");
      if (cont) {
        try { cont.focus({ preventScroll: true }); } catch { cont.focus(); }
      }
      const graded = state.pendingGrade;
      announce(L("dsds.play.scoreLine", { n: graded.score, verdict: shortVerdict(graded), why: demoWhy(graded) }));
      // #15 animate the chosen outcome — right or wrong, so the student sees what happens.
      playGradeAnim(decision, state.selectedKey);
    }
    return;
  }
  setDemoChrome(false);

  $main().innerHTML = `
    ${playHeaderHtml(decNo || 1, total, done, pct, false)}
    ${
      state.resumed
        ? `<p class="resume-note">${esc(L("dsds.play.resumed"))}</p>`
        : ""
    }
    <div class="play-grid">
      <div class="play-col play-right" data-col="options">
        ${decNo === 1 ? renderObjectives() : ""}
        ${storyTeaser(step)}
        ${renderDecisionBody(decision, step.section || "")}
      </div>
      <details class="play-col play-left ctx-fold" data-col="context">
        <summary>${esc(L("dsds.play.storyStructure"))}</summary>
        <div class="ctx-body">
          ${renderStory(step)}
          ${renderVizCard(decision)}
          ${renderBriefingFold()}
        </div>
      </details>
    </div>
  `;
  syncCtxFold();
  if (!state.vizInstance || !document.getElementById("viz-panel")?.classList.contains("has-viz")) {
    mountViz(decision);
  }
  wirePlayHandlers(step);
  updatePill();
  updateReviewPill();
  focusForStep(step);
  if (state.lastAnnouncedStep !== state.stepIndex) {
    state.lastAnnouncedStep = state.stepIndex;
    announceProgress(L("dsds.play.progress", { n: decNo || 1, total }));
  }
}

/** Focus management: move into the option list on every decision stage. */
function focusForStep(step) {
  let target = null;
  if (isDecisionStep(step)) {
    target = state.pendingGrade
      ? $main().querySelector("[data-action='next-after-grade']")
      : $main().querySelector(".options .opt-btn:not([disabled])");
  } else {
    target = $main().querySelector("[data-action='next']");
  }
  if (target) {
    try { target.focus({ preventScroll: false }); } catch { target.focus(); }
  }
}

/** Localised kicker for a step's section label (falls back to the raw section text). */
function sectionKicker(step) {
  if (step && step.sectionKey) return L(step.sectionKey, { n: step.sectionN });
  return (step && step.section) || L("dsds.play.setup");
}

/** Left column: the stage narrative (or the case story) for this decision. */
function renderStory(step) {
  const s = step.stage;
  if (s) {
    return `
      <section class="story-card" aria-label="${esc(L("dsds.play.stageAria"))}">
        <p class="story-kicker">${esc(L("dsds.play.stage", { n: s.stage }))}</p>
        <h2 class="story-title">${esc(s.title)}</h2>
        ${s.scale_hint ? `<p class="muted scale-hint">${esc(L("dsds.play.scale", { hint: s.scale_hint }))}</p>` : ""}
        <p class="story">${esc(s.narrative)}</p>
        <div class="constraint-box">
          <strong>${esc(L("dsds.play.newConstraint"))}</strong>
          ${esc(s.constraint)}
        </div>
        ${
          s.forces_reconsideration_of
            ? `<p class="muted forces">${esc(L("dsds.play.underPressure", { x: s.forces_reconsideration_of }))}</p>`
            : ""
        }
      </section>`;
  }
  const c = state.caseData || {};
  // The case title already sits in the progress row; skip the duplicate heading.
  return `
    <section class="story-card" aria-label="${esc(L("dsds.play.caseAria"))}">
      <p class="story-kicker">${esc(sectionKicker(step))}</p>
      ${c.story ? `<p class="story">${esc(c.story)}</p>` : ""}
      ${
        c.initial_problem
          ? `<div class="constraint-box"><strong>${esc(L("dsds.play.yourJob"))}</strong>${esc(c.initial_problem)}</div>`
          : ""
      }
    </section>`;
}

/** Left column: visualizer panel header (#11/#13/#17) + mount host for viz.js. */
function renderVizCard(decision) {
  const spec = vizSpecOf(decision);
  const api = window.DSDSViz;
  const vizLive = !!(spec && api && typeof api.create === "function");
  const op = decision.operation || (spec && spec.op) || "";
  const nRaw = decision.n != null ? decision.n : spec ? spec.n : null;
  const cost = decision.cost || (spec && spec.cost) || null;
  const costLabel = cost && typeof cost === "object" ? cost.label : cost;
  if (!spec && !op && !costLabel) return "";
  // viz.js draws its own header (structure · op · n · cost); show our chips only
  // when there is no visualizer to draw them, so the panel header never doubles.
  const chips = vizLive
    ? ""
    : `${`<span class="viz-op">${esc(op || (spec && spec.structure) || L("dsds.play.structureWord"))}</span>`}${
        nRaw != null ? `<span class="viz-n">n = ${esc(nRaw)}</span>` : ""
      }${costLabel ? `<span class="viz-cost">${esc(costLabel)}</span>` : ""}`;
  const head = chips ? `<header class="viz-head">${chips}</header>` : "";
  return `
    <section class="viz-card${vizLive ? " has-viz" : ""}" aria-label="${esc(L("dsds.play.vizAria"))}">
      ${head}
      <p class="sr-only viz-alt" id="viz-state-text">${esc(vizSummary(decision))}</p>
      <div id="viz-panel" class="viz-panel" aria-hidden="true"></div>
    </section>`;
}

function setVizAlt(text) {
  const el = document.getElementById("viz-state-text");
  if (el && text) el.textContent = text;
}

/** Collapsed briefing: intro + operations stay reachable without a click gate (#2). */
function renderBriefingFold() {
  const c = state.caseData;
  if (!c) return "";
  return `
    <details class="briefing-fold">
      <summary>${esc(L("dsds.play.briefing"))}</summary>
      <div class="briefing-body">
        ${renderIntro(c, { embedded: true })}
        ${renderOps(c, { embedded: true })}
      </div>
    </details>`;
}

function renderIntro(c, { embedded = false } = {}) {
  const objectives = (c.objectives || []).filter(Boolean);
  const objectivesHtml = objectives.length
    ? `<div class="objectives-box">
        <strong>${esc(L("dsds.play.objectives"))}</strong>
        <ul>${objectives.map((o) => `<li>${esc(o)}</li>`).join("")}</ul>
      </div>`
    : "";
  return `
    <div class="${embedded ? "briefing-part" : "panel"}">
      <h3>${esc(c.episode || c.domain)}</h3>
      <h2>${esc(c.title)}</h2>
      <p class="muted" style="margin:0 0 1rem;font-family:var(--mono);font-size:0.8rem">
        ${esc(L("dsds.play.level", { level: c.difficulty, label: c.difficulty_label || "", domain: c.domain || "" }))}
      </p>
      <p class="story">${esc(c.story)}</p>
      <div class="constraint-box">
        <strong>${esc(L("dsds.play.yourJob"))}</strong>
        ${esc(c.initial_problem)}
      </div>
      ${objectivesHtml}
      ${
        c.data_description
          ? `<p class="muted" style="margin-top:1rem"><strong style="color:var(--text)">${esc(L("dsds.play.dataInWorld"))}</strong><br/>${esc(
              c.data_description
            )}</p>`
          : ""
      }
      ${
        embedded
          ? ""
          : `<div class="btn-row">
              <button class="btn btn-primary" data-action="next">${esc(L("dsds.play.begin"))}</button>
              <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">${esc(L("dsds.play.backToTrack"))}</a>
            </div>
            <p class="kbd-hint">${L("dsds.play.introKeys")}</p>`
      }
    </div>
  `;
}

function renderOps(c, { embedded = false } = {}) {
  const ops = (c.operations || [])
    .map((o) => {
      const flags = [];
      if (o.frequency) flags.push(o.frequency);
      if (o.latency_sensitive) flags.push(L("dsds.play.opsLatency"));
      return `<li>
        <span class="name">${esc(o.name)}</span>
        ${flags.length ? `<span class="flags">${esc(flags.join(" · "))}</span>` : ""}
        <div class="muted">${esc(o.description)}</div>
      </li>`;
    })
    .join("");
  return `
    <div class="${embedded ? "briefing-part" : "panel"}">
      <h2>${esc(L("dsds.play.opsTitle"))}</h2>
      <p class="muted">${esc(L("dsds.play.opsLead"))}</p>
      <ul class="ops-list">${ops}</ul>
      ${
        embedded
          ? ""
          : `<div class="btn-row">
              <button class="btn btn-primary" data-action="next">${esc(L("dsds.play.opsContinue"))}</button>
            </div>
            <p class="kbd-hint">${L("dsds.play.opsEnter")}</p>`
      }
    </div>
  `;
}

/** Right column: prompt + full-width option cards. After a choice the demo takes over. */
function renderDecisionBody(d, sectionLabel) {
  const err = state.answerError && state.answerError.decisionId === d.id ? state.answerError : null;
  const promptId = `prompt-d${d.id}`;
  const kbdId = `kbd-d${d.id}`;
  const errId = `err-d${d.id}`;

  const opts = (d.options || [])
    .map((o) => {
      return `
        <div class="opt-wrap" data-option="${esc(o.key)}">
          <button class="opt-btn" type="button" role="radio" data-choice="${esc(o.key)}" aria-checked="false" aria-pressed="false">
            <span class="opt-key" aria-hidden="true">${esc(o.key)}</span>
            <span class="opt-text">${esc(o.text)}</span>
            ${costBadge(d, o.key, false)}
          </button>
        </div>`;
    })
    .join("");

  const errBox = err
    ? `
      <div class="state-box state-error answer-error" id="${esc(errId)}" role="alert">
        <h2>${esc(L("dsds.play.errorTitle"))}</h2>
        <p>${esc(err.message)}</p>
        <div class="state-actions">
          <button class="btn btn-primary btn-sm" type="button" data-action="retry-answer">${esc(L("dsds.play.retryAnswer", { key: err.key }))}</button>
        </div>
      </div>`
    : "";

  const describedBy = err ? errId : kbdId;

  return `
    <div class="decision-panel" data-section="${esc(sectionLabel || "")}">
      <p class="prompt" id="${esc(promptId)}" role="heading" aria-level="2">${esc(d.prompt)}</p>
      <div class="options" data-decision="${esc(d.id)}" role="radiogroup" aria-labelledby="${esc(promptId)}" aria-describedby="${esc(describedBy)}">${opts}</div>
      <p class="sr-only" id="${esc(kbdId)}">${esc(L("dsds.play.keys"))}</p>
      ${errBox}
    </div>
  `;
}

function advance() {
  state.pendingGrade = null;
  state.demo = null;
  state.selectedKey = null;
  state.answerError = null;
  state.stepIndex += 1;
  if (state.stepIndex >= state.steps.length) {
    finishCase();
  } else {
    persistSession();
    renderPlay();
    scrollToTop();
  }
}

function wirePlayHandlers(step) {
  $main().querySelectorAll("[data-action='next']").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.stepIndex += 1;
      persistSession();
      renderPlay();
      scrollToTop();
    });
  });

  $main().querySelectorAll("[data-action='next-after-grade']").forEach((btn) => {
    btn.addEventListener("click", advance);
  });

  $main().querySelectorAll("[data-action='replay-demo']").forEach((btn) => {
    btn.addEventListener("click", () => {
      const decision = step && step.decision ? step.decision : null;
      if (!decision || state.animating) return;
      const line = $main().querySelector("[data-demo-narration]");
      if (line) {
        line.classList.remove("is-done");
        line.textContent = L("dsds.play.watchAgain");
      }
      playGradeAnim(decision, state.selectedKey);
    });
  });

  $main().querySelectorAll("[data-choice]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      // Ignore every click once a grade is in flight or on screen.
      if (state.busy || state.pendingGrade || btn.disabled) return;
      const key = btn.getAttribute("data-choice");
      const decision = step && step.decision ? step.decision : null;
      if (!decision) return;
      await submitAnswer(decision, key);
    });
  });

  $main().querySelectorAll("[data-action='retry-answer']").forEach((btn) => {
    btn.addEventListener("click", () => {
      const err = state.answerError;
      const decision = step && step.decision ? step.decision : null;
      if (!err || !decision || state.busy) return;
      submitAnswer(decision, err.key);
    });
  });
}

/** Lock every option in the DOM at once, before the grade request leaves. */
function lockOptionsDom() {
  $main().querySelectorAll(".options").forEach((box) => box.classList.add("is-locked"));
  $main().querySelectorAll(".options .opt-btn").forEach((btn) => {
    btn.disabled = true;
    btn.setAttribute("aria-disabled", "true");
    btn.setAttribute("aria-checked", "false");
    btn.dataset.locked = "1";
  });
}

/** Quiet "Checking…" line under the clicked option while the grade is in flight. */
function markPending(decision, key) {
  const btn = $main().querySelector(`.options .opt-btn[data-choice="${key}"]`);
  if (!btn) return;
  btn.classList.add("is-choosing");
  $main().querySelectorAll(".options .opt-btn").forEach((b) => {
    b.setAttribute("aria-checked", b === btn ? "true" : "false");
  });
  const wrap = btn.closest(".opt-wrap");
  if (wrap && !wrap.querySelector(".opt-result")) {
    const note = document.createElement("div");
    note.className = "opt-result pending";
    note.setAttribute("role", "status");
    note.textContent = L("dsds.play.checking");
    wrap.appendChild(note);
  }
}

async function submitAnswer(decision, key) {
  // #47 one grade per decision: ignore double-clicks, in-flight repeats, and
  // any attempt to answer a decision that already has a grade.
  if (state.busy || state.pendingGrade) return;
  if (state.inflight === decision.id) return;
  if (state.answers.some((a) => a.decision_id === decision.id)) return;
  state.busy = true;
  state.inflight = decision.id;
  state.selectedKey = key;
  state.answerError = null;
  lockOptionsDom();
  markPending(decision, key);

  const ctl = typeof AbortController === "function" ? new AbortController() : null;
  const timer = ctl ? window.setTimeout(() => ctl.abort(), 15000) : null;
  try {
    const grade = await api(`/api/cases/${state.caseData.id}/answer`, {
      method: "POST",
      body: JSON.stringify({ decision_id: decision.id, choice_key: key, client: clientId() }),
      signal: ctl ? ctl.signal : undefined,
    });
    if (!grade || typeof grade !== "object") throw new Error("Empty grade response");
    state.pendingGrade = grade;
    state.demo = { decisionId: decision.id, key, graded: grade };
    state.answers.push({ decision_id: decision.id, choice_key: key, grade });
    // item 69 — local-only analytics: score below 3 is a missed decision.
    if (window.PlatformAnalytics) {
      window.PlatformAnalytics.record({
        module: "dsds",
        scenarioId: state.caseData.id,
        scenarioTitle: state.caseData.title,
        decisionId: decision.id,
        prompt: decision.prompt,
        rating: grade.score,
        missed: Number(grade.score) < 3,
      });
    }
    state.earned += Number(grade.weighted) || 0;
    state.maximum += Number(grade.max_weighted) || 0;
    state.resumed = false;
    renderPlay(); // switches to the animated demo of the chosen option
    persistSession(); // saves graded answers + cursor
    // #31 count the live ops up; #15 the chosen outcome animates inside renderPlay's demo.
    animateOps($main());
  } catch (err) {
    state.selectedKey = null;
    const msg =
      err && err.name === "AbortError"
        ? L("dsds.play.timeout")
        : (err && err.message) || String(err);
    state.answerError = { decisionId: decision.id, key, message: msg };
    renderPlay();
    announce(L("dsds.play.notSaved", { msg }));
    toast(L("dsds.play.notSaved", { msg }), "error");
  } finally {
    if (timer) window.clearTimeout(timer);
    state.busy = false;
    state.inflight = null;
  }
}

/** Best-effort: animate the chosen option through window.DSDSViz (no-op without it). */
async function playGradeAnim(decision, key) {
  const inst = state.vizInstance;
  const spec = vizSpecOf(decision);
  if (!inst || !spec || typeof inst.play !== "function") return;
  state.animating = true;
  try {
    await inst.play(spec, key);
    const outcome = spec.outcomes && spec.outcomes[key] && spec.outcomes[key].after;
    if (outcome && Array.isArray(outcome.items)) {
      setVizAlt(
        L(outcome.items.length === 1 ? "dsds.play.afterAltOne" : "dsds.play.afterAlt", {
          key,
          structure: spec.structure || "structure",
          n: outcome.items.length,
          items: outcome.items.join(", "),
        })
      );
    }
    const line = $main().querySelector("[data-demo-narration]");
    if (line && spec) {
      const before = Array.isArray(spec.items) ? spec.items.length : 0;
      const changedNow = outcome && Array.isArray(outcome.items) && outcome.items.length !== before;
      const label = prettyStructure(spec.structure);
      line.textContent = !outcome
        ? L("dsds.play.doneNothing", { label })
        : changedNow
        ? L(outcome.items.length === 1 ? "dsds.play.doneHoldsOne" : "dsds.play.doneHolds", {
            label,
            n: outcome.items.length,
          })
        : L("dsds.play.doneUnchanged", { label });
      line.classList.add("is-done");
    }
    announce(L("dsds.play.showing", { key }));
  } catch { /* animation is best-effort; the graded state is already on screen */ }
  finally {
    state.animating = false;
    updateVizScroll(document.getElementById("viz-panel"));
  }
}

async function ensureCases() {
  if (state.cases && state.cases.length) return;
  try {
    const data = await api("/api/cases");
    state.cases = data.cases || [];
  } catch { /* report still renders without next links */ }
}

function nextCaseFor(caseId) {
  const i = state.cases.findIndex((c) => c.id === caseId);
  return i >= 0 && i + 1 < state.cases.length ? state.cases[i + 1] : null;
}

function practiceReport() {
  const answers = state.answers.map((a) => ({ ...a.grade, decision_id: a.decision_id }));
  const earned = state.earned;
  const maximum = state.maximum;
  const percent = maximum ? (100 * earned) / maximum : 0;
  const avg = answers.length
    ? answers.reduce((s, a) => s + a.score, 0) / answers.length
    : 0;
  return {
    case_id: state.caseData.id,
    title: state.caseData.title,
    earned: Math.round(earned * 100) / 100,
    maximum: Math.round(maximum * 100) / 100,
    percent: Math.round(percent * 10) / 10,
    average_closeness: Math.round(avg * 100) / 100,
    band: percent >= 90 ? "Excellent reasoning" : percent >= 75 ? "Strong — minor gaps" : percent >= 60 ? "Developing — review feedback" : percent >= 40 ? "Shaky — re-run and compare choices" : "Needs rebuild of fundamentals",
    answers,
    weak: answers
      .filter((a) => a.score <= 2)
      .map((a) => ({ decision_id: a.decision_id, score: a.score, prompt: a.prompt, feedback: a.feedback })),
    debrief: {},
    practice: true,
  };
}

async function finishCase() {
  destroyViz();
  if (state.practice) {
    state.report = practiceReport();
    state.view = "report";
    renderReport();
    return;
  }
  $main().innerHTML = `<div class="loading" role="status">${esc(L("dsds.report.building"))}</div>`;
  try {
    const payload = {
      answers: state.answers.map((a) => ({
        decision_id: a.decision_id,
        choice_key: a.choice_key,
      })),
    };
    const report = await api(`/api/cases/${state.caseData.id}/complete`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.report = report;
    state.view = "report";
    // item 65 — class mode: a fresh completion shares only its percentage with the joined class.
    if (window.PlatformClass) window.PlatformClass.postScore("dsds", Math.round(report.percent || 0));
    // remember this unit so the home track can show real progress
    try {
      saveCase(state.caseData.id, {
        percent: Math.round(report.percent || 0),
        title: state.caseData.title,
        decisions: (report.answers || []).length,
      });
      saveLastReport(state.caseData.id, report);
    } catch { /* progress is best-effort */ }
    rememberUnit(state.caseData.id);
    // in-progress session is finished — clear it so the next visit starts fresh
    clearLocalSession(state.caseData.id);
    clearServerSession(state.caseData.id);
    await ensureCases();
    renderReport();
  } catch (err) {
    setPlayChrome(false);
    toast(L("dsds.report.completeFailedToast", { msg: err.message || L("dsds.report.requestFailed") }), "error");
    $main().innerHTML = `<div class="state-box state-error" role="alert">
      <h2>${esc(L("dsds.report.completeFailed"))}</h2>
      <p>${esc(L("dsds.report.stillSaved", { msg: err.message || L("dsds.report.requestFailed") }))}</p>
      <div class="state-actions">
        <button class="btn btn-primary" type="button" data-action="retry-complete">${esc(L("dsds.play.retry"))}</button>
        <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">${esc(L("nav.home"))}</a>
      </div>
    </div>`;
    const retry = $main().querySelector("[data-action='retry-complete']");
    if (retry) {
      retry.addEventListener("click", () => finishCase());
      retry.focus();
    }
  }
}

function renderReport() {
  setPlayChrome(false);
  setDemoChrome(false);
  const r = state.report;
  if (!r) {
    navigate("/", { replace: true });
    return;
  }
  const d = r.debrief || {};
  const missedIds = (r.answers || [])
    .filter((a) => a.score < 3)
    .map((a) => a.decision_id);
  const nextCase = nextCaseFor(r.case_id);
  const answers = (r.answers || [])
    .map((a, i) => {
      const markCls = a.score >= 5 ? "good" : a.score >= 3 ? "mid" : "low";
      const why = oneSentence(a.best_rationale || a.best_feedback || a.feedback || "");
      return `<li class="ans-row">
        <div class="ans-head">
          <span class="ans-no">Q${i + 1}</span>
          <span class="score-dots" aria-hidden="true">${scoreDots(a.score)}</span>
          <span class="mark ${markCls}">${a.score}/5</span>
        </div>
        <p class="ans-prompt">${esc(a.prompt)}</p>
        <p class="ans-choose">${esc(L("dsds.report.youChose"))} <b>${esc(a.chosen_key)}</b> ${esc(a.chosen_text)}</p>
        ${
          !a.is_best
            ? `<p class="ans-best">${esc(L("dsds.report.bestWas"))} <b>${esc(a.best_key)}</b> ${esc(a.best_text)}</p>`
            : ""
        }
        ${why ? `<p class="ans-why">${esc(why)}</p>` : ""}
        ${
          a.deep_dive
            ? `<details class="go-deeper ans-more"><summary>${esc(L("dsds.play.goDeeper"))}</summary><p class="deep-dive-text">${esc(a.deep_dive)}</p></details>`
            : ""
        }
      </li>`;
    })
    .join("");

  const candidates = (d.candidates || [])
    .map((c) => {
      const tags = [];
      if (c.is_strong_fit) tags.push(`<span class="tag strong">${esc(L("dsds.report.strongFit"))}</span>`);
      if (c.is_common_trap) tags.push(`<span class="tag trap">${esc(L("dsds.report.commonTrap"))}</span>`);
      return `<li>
        <strong>${esc(c.name)}</strong> ${tags.join(" ")}
        <div class="muted">${esc(L("dsds.report.fits", { text: c.when_it_fits }))}</div>
        <div class="muted">${esc(L("dsds.report.fails", { text: c.when_it_fails }))}</div>
      </li>`;
    })
    .join("");

  const reasoning = (d.expected_reasoning || [])
    .map((x) => `<li style="margin-bottom:0.35rem">${esc(x)}</li>`)
    .join("");

  const missedBtn =
    missedIds.length > 0
      ? `<button class="btn btn-ghost" type="button" data-action="replay-missed" data-ids="${esc(
          missedIds.join(",")
        )}">${esc(L("dsds.report.retryMissed", { n: missedIds.length }))}</button>`
      : "";

  const nextLink = nextCase
    ? `<a class="btn btn-primary" href="${DSDS_BASE}/play/${esc(nextCase.id)}" data-nav="play" data-next-case="${esc(
        nextCase.id
      )}">${esc(L("dsds.report.next", { title: nextCase.title }))}</a>`
    : `<a class="btn btn-primary" href="${DSDS_BASE}/?unit=${esc(r.case_id)}" data-nav="home">${esc(L("dsds.report.trackComplete"))}</a>`;

  const debriefBody = r.practice
    ? `<div class="debrief-section"><p class="muted" style="margin:0">${esc(
        L(
          (r.answers || []).length === 1 ? "dsds.report.practiceNoteOne" : "dsds.report.practiceNote",
          { n: (r.answers || []).length }
        )
      )}</p></div>`
    : `
      <div class="debrief-section">
        <h3>${esc(L("dsds.report.learningObjective"))}</h3>
        <p style="margin:0">${esc(d.learning_objective)}</p>
      </div>
      <div class="debrief-section">
        <h3>${esc(L("dsds.report.reasoningArc"))}</h3>
        <ol style="margin:0;padding-left:1.2rem;color:var(--muted)">${reasoning}</ol>
      </div>
      <div class="debrief-section">
        <h3>${esc(L("dsds.report.candidates"))}</h3>
        <ul class="answer-list">${candidates}</ul>
      </div>
      ${
        d.tradeoff_discussion
          ? `<div class="debrief-section"><h3>${esc(L("dsds.report.tradeoffs"))}</h3><p class="muted" style="margin:0">${esc(
              d.tradeoff_discussion
            )}</p></div>`
          : ""
      }
      ${
        d.algorithm_sketch
          ? `<div class="debrief-section"><h3>${esc(L("dsds.report.algoSketch"))}</h3><pre class="code-block">${esc(
              d.algorithm_sketch
            )}</pre></div>`
          : ""
      }
      ${
        d.code_sketch
          ? `<div class="debrief-section"><h3>${esc(L("dsds.report.codeSketch"))}</h3><pre class="code-block">${esc(
              d.code_sketch
            )}</pre></div>`
          : ""
      }
      ${
        d.extension_challenge
          ? `<div class="debrief-section"><h3>${esc(L("dsds.report.extension"))}</h3><p class="muted" style="margin:0">${esc(
              d.extension_challenge
            )}</p></div>`
          : ""
      }`;

  $main().innerHTML = `
    <div class="report">
      <section class="report-hero" tabindex="-1">
        ${r.practice ? `<p class="mode-tag">${esc(L("dsds.report.practiceTag"))}</p>` : ""}
        <h1 class="sr-only">${esc(L("dsds.report.scoreReport", { title: r.title }))}</h1>
        <p class="report-case">${esc(r.title)}</p>
        <div class="big-score">${Math.round(r.percent)}%</div>
        <div class="band">${esc(r.band)}</div>
        <div class="substats">${esc(L("dsds.report.substats", { earned: r.earned, maximum: r.maximum, avg: r.average_closeness }))}</div>
        <div class="btn-row">
          ${nextLink}
          ${missedBtn}
          <a class="btn btn-ghost" href="${DSDS_BASE}/play/${esc(r.case_id)}" data-nav="replay">${esc(L("dsds.report.tryAgain"))}</a>
          <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">${esc(L("dsds.report.allCases"))}</a>
        </div>
      </section>

      <section class="report-list" aria-label="${esc(L("dsds.report.reviewAria"))}">
        <h2>${esc(L("dsds.report.yourAnswers"))}</h2>
        <ul class="answer-list">${answers}</ul>
      </section>

      <details class="debrief-fold" ${r.practice ? "" : ""}>
        <summary>${esc(r.practice ? L("dsds.report.practiceDetails") : L("dsds.report.fullDebrief"))}</summary>
        <div class="debrief-body">${debriefBody}</div>
      </details>
    </div>
  `;
  updatePill();

  $main().querySelectorAll("a[data-nav='replay']").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      startPlay(r.case_id, { fresh: true });
    });
  });
  $main().querySelectorAll("[data-action='replay-missed']").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ids = (btn.getAttribute("data-ids") || "").split(",").filter(Boolean);
      startPlay(r.case_id, { missedIds: new Set(ids) });
    });
  });
  $main().querySelectorAll("[data-next-case]").forEach((a) => {
    a.addEventListener("click", () => rememberUnit(a.getAttribute("data-next-case")));
  });
  const hero = $main().querySelector(".report-hero");
  if (hero) {
    try { hero.focus({ preventScroll: true }); } catch { hero.focus(); }
  }
  updateReviewPill();
  announce(L("dsds.report.ready", { n: Math.round(Number(r.percent) || 0), band: r.band || "" }).trim());
}

// ---------- keyboard shortcuts (A–D select, Enter confirm/continue) ----------
document.addEventListener("keydown", (e) => {
  if (state.view !== "play" || state.busy) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const t = e.target;
  const tag = (t && t.tagName ? t.tagName : "").toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select" || (t && t.isContentEditable)) return;

  // Roving focus inside the answer radiogroup (WAI-ARIA radio keyboard pattern).
  const radio = t && t.closest ? t.closest(".options[role='radiogroup']") : null;
  if (radio && ["ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft"].includes(e.key)) {
    const items = Array.from($main().querySelectorAll(".options .opt-btn:not([disabled])"));
    if (items.length) {
      e.preventDefault();
      const cur = items.indexOf(t.closest(".opt-btn"));
      const dir = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : -1;
      items[(cur + dir + items.length) % items.length].focus();
    }
    return;
  }

  if (e.key === "Enter") {
    // Native activation on a focused choice/action button already handles Enter.
    if (t && t.closest && t.closest("button, a")) return;
    e.preventDefault();
    if (state.pendingGrade) {
      const next = $main().querySelector("[data-action='next-after-grade']");
      if (next) next.click();
      return;
    }
    const step = state.steps[state.stepIndex];
    if (step && (step.type === "intro" || step.type === "ops")) {
      const next = $main().querySelector("[data-action='next']");
      if (next) next.click();
    }
    return;
  }

  const k = (e.key || "").toLowerCase();
  if (state.pendingGrade) return;
  if (k.length === 1 && k >= "a" && k <= "d") {
    const step = state.steps[state.stepIndex];
    if (!isDecisionStep(step)) return;
    const btn = $main().querySelector(`.options .opt-btn[data-choice="${k.toUpperCase()}"]:not([disabled])`);
    if (btn) {
      e.preventDefault();
      btn.click();
    }
  }
});

// ---------- boot ----------
function applyResume(saved) {
  if (!saved || !Array.isArray(saved.answers) || !saved.answers.length) return false;
  const decIds = new Set(state.steps.filter(isDecisionStep).map((s) => s.decision.id));
  const seen = new Set();
  for (const a of saved.answers) {
    if (!a || !a.grade || !decIds.has(a.decision_id) || seen.has(a.decision_id)) continue;
    seen.add(a.decision_id);
    state.answers.push({ decision_id: a.decision_id, choice_key: a.choice_key, grade: a.grade });
    state.earned += Number(a.grade.weighted) || 0;
    state.maximum += Number(a.grade.max_weighted) || 0;
  }
  if (!state.answers.length) return false;
  const rawIdx = Number.isInteger(saved.step_index) ? saved.step_index : 0;
  state.stepIndex = Math.max(0, Math.min(rawIdx, state.steps.length));
  normalizeStepIndex();
  const step = state.steps[state.stepIndex];
  if (isDecisionStep(step)) {
    const prior = state.answers.find((a) => a.decision_id === step.decision.id);
    if (prior) {
      state.pendingGrade = prior.grade;
      state.selectedKey = prior.choice_key;
      state.demo = { decisionId: step.decision.id, key: prior.choice_key, graded: prior.grade };
    }
  }
  state.resumed = true;
  return true;
}

async function startPlay(caseId, { missedIds = null, fresh = false } = {}) {
  state.view = "play";
  state.caseData = null;
  state.steps = [];
  state.stepIndex = 0;
  state.answers = [];
  state.earned = 0;
  state.maximum = 0;
  state.pendingGrade = null;
  state.demo = null;
  state.selectedKey = null;
  state.report = null;
  state.resumed = false;
  state.busy = false;
  state.inflight = null;
  state.animating = false;
  state.lastAnnouncedStep = -1;
  state.answerError = null;
  destroyViz();
  setPlayChrome(false);
  updateReviewPill();
  state.missedIds = missedIds || null;
  state.practice = !!missedIds;
  rememberUnit(caseId);
  syncUrl(missedIds ? `/play/${caseId}?missed=1` : `/play/${caseId}`);
  $main().innerHTML = `<div class="loading" role="status">${esc(L("dsds.play.loadingCase"))}</div>`;
  try {
    const data = await api(`/api/cases/${caseId}`);
    state.caseData = data;
    state.steps = buildSteps(data, missedIds);
    if (!missedIds && !fresh) {
      // local first …
      let saved = readLocalSession(caseId);
      let applied = applyResume(saved);
      // … server as backup
      if (!applied) {
        try {
          const remote = await api(`/api/cases/${caseId}/session`);
          if (remote && remote.answers && remote.answers.length) {
            applied = applyResume(remote);
            if (applied) saveLocalSession(); // prime local with server state
          }
        } catch { /* 404 = nothing saved */ }
      }
      if (applied && state.stepIndex >= state.steps.length) {
        // finished run saved server-side — go straight to the score screen
        const stored = loadLastReport(caseId);
        if (stored && stored.report) {
          state.report = stored.report;
          state.view = "report";
          renderReport();
          return;
        }
      }
    } else if (fresh) {
      clearLocalSession(caseId);
    }
    renderPlay();
  } catch (err) {
    setPlayChrome(false);
    $main().innerHTML = `<div class="state-box state-error" role="alert">
      <h2>${esc(L("dsds.play.loadError"))}</h2>
      <p>${esc(err.message || L("dsds.play.requestFailed"))}</p>
      <div class="state-actions">
        <button class="btn btn-primary" type="button" data-action="retry-play">${esc(L("dsds.play.retry"))}</button>
        <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">${esc(L("nav.home"))}</a>
      </div>
    </div>`;
    const retryBtn = $main().querySelector("[data-action='retry-play']");
    if (retryBtn) retryBtn.addEventListener("click", () => startPlay(caseId, { missedIds, fresh: true }));
    if (retryBtn) retryBtn.focus();
  }
}

let homeRequestSeq = 0;

async function loadHome() {
  const seq = ++homeRequestSeq;
  state.view = "home";
  setPlayChrome(false);
  updatePill();
  updateReviewPill();
  renderHomeSkeleton();
  // Review queue is best-effort: it can fail without breaking the case list.
  const reviewPromise = loadReview();
  let casesRes;
  try {
    casesRes = { ok: true, value: await api("/api/cases") };
  } catch (err) {
    casesRes = { ok: false, reason: err };
  }
  await Promise.allSettled([reviewPromise]);
  if (seq !== homeRequestSeq) return;
  updateReviewPill();
  if (!casesRes.ok) {
    renderHomeError(casesRes.reason);
    return;
  }
  const cases = (casesRes.value && casesRes.value.cases) || [];
  state.cases = cases;
  if (!cases.length) {
    renderHomeEmpty();
    return;
  }
  renderHome();
}

/* item 68 — switching language rebuilds the current screen from the dictionary.
   Progress lives in localStorage and state.cases is already loaded, so the home
   repaint keeps every card, badge and the review list; play keeps its answers and
   report keeps state.report. */
document.addEventListener("slw:lang", () => {
  if (state.view === "play" && state.steps.length) {
    renderPlay();
    return;
  }
  if (state.view === "report" && state.report) {
    renderReport();
    return;
  }
  if (state.view !== "home") return;
  if (state.cases && state.cases.length) renderHome();
  else loadHome();
});

async function boot() {
  const r = routeFromLocation();
  if (r.view === "play") {
    let missedIds = null;
    if (r.missed) {
      const stored = loadLastReport(r.caseId);
      const rep = stored && stored.report;
      const ids = rep ? (rep.answers || []).filter((a) => a.score < 3).map((a) => a.decision_id) : [];
      if (ids.length) missedIds = new Set(ids);
    }
    await startPlay(r.caseId, { missedIds });
    return;
  }
  await loadHome();
}

boot();
