/**
 * DSDS student SPA — home catalog + guided MCQ play + score report.
 *
 * Features: server+local resume (exact stage/decision), best-answer
 * rationale after every answer, review-missed replay, keyboard A–D/Enter
 * with focus management, progress export/import, next-unit links.
 */

const $main = () => document.getElementById("main");
const $pill = () => document.getElementById("score-pill");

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
  selectedKey: null,
  busy: false,
  report: null,
  // resume / modes
  resumed: false,
  missedIds: null, // Set of decision ids when replaying missed decisions
  practice: false, // missed-mode run: does not overwrite track progress
  currentUnit: null,
};

// ---------- API ----------
const DSDS_BASE = location.pathname.startsWith("/dsds") ? "/dsds" : "";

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

document.addEventListener("click", (e) => {
  const a = e.target.closest("a[href]");
  if (!a) return;
  const href = a.getAttribute("href") || "";
  // SPA routes only
  if (!href.startsWith("/") || href.startsWith("//")) return;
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
    steps.push({ type: "intro" });
    steps.push({ type: "ops" });
  }
  const keep = (d) => !missedIds || missedIds.has(d.id);
  for (const d of caseData.setup_decisions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Setup", decision: d });
  }
  for (const s of caseData.stages || []) {
    if (!keep(s.decision)) continue;
    steps.push({
      type: "stage",
      stage: s,
      decision: s.decision,
      section: `Stage ${s.stage}`,
    });
  }
  for (const d of caseData.closing_decisions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Lock the design", decision: d });
  }
  for (const d of caseData.reflection_questions || []) {
    if (keep(d)) steps.push({ type: "decision", section: "Reflect", decision: d });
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

/* one deterministic hue per unit, so every case card has its own identity */
function unitHue(i) {
  return (196 + i * 47) % 360;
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
}

async function importProgressFile(file) {
  let parsed;
  try { parsed = JSON.parse(await file.text()); }
  catch { window.alert("That file is not valid JSON."); return; }
  const known = new Set(state.cases.map((c) => c.id));
  const { progress, skipped } = sanitizeProgress(parsed, known);
  const incoming = Object.keys(progress);
  if (!incoming.length) {
    window.alert("No known DSDS cases found in that file. Nothing imported.");
    return;
  }
  const merged = loadProgress();
  for (const id of incoming) merged[id] = progress[id];
  try { localStorage.setItem(PROGRESS_KEY, JSON.stringify(merged)); }
  catch { window.alert("Could not save progress (storage blocked)."); return; }
  renderHome();
  window.alert(
    `Imported progress for ${incoming.length} case${incoming.length === 1 ? "" : "s"}.` +
      (skipped.length ? ` Skipped ${skipped.length} unknown/invalid entr${skipped.length === 1 ? "y" : "ies"}.` : "")
  );
}

function renderHome() {
  const cases = state.cases;
  const progress = loadProgress();
  const done = cases.filter((c) => progress[c.id] && progress[c.id].percent != null);
  const nextUp = cases.find((c) => !progress[c.id] || progress[c.id].percent == null) || cases[0];
  const avg = done.length
    ? Math.round(done.reduce((a, c) => a + (progress[c.id].percent || 0), 0) / done.length)
    : 0;
  const currentUnit = loadUnit();
  state.currentUnit = currentUnit;
  const labels = ["Arrays", "Linked lists", "Stack", "Queue", "Map & set", "Heap"];

  $main().innerHTML = `
    <section class="hero">
      <p class="eyebrow"><i class="live"></i> ${cases.length}-UNIT PROGRESSIVE TRACK</p>
      <h1>Learn data structures by <em>choosing under pressure</em></h1>
      <p>
        Work through a clear path: arrays → linked lists → stack → queue →
        hash maps &amp; sets → heaps. Each case is about
        <strong>which structure fits the operations</strong>,
        not vague product strategy. Pick A–D, get a score from 1–5, learn why.
      </p>
      <div class="how">
        ${cases
          .map((c, i) => {
            const p = progress[c.id];
            const state_ = p && p.percent != null ? "done" : c === nextUp ? "next" : "";
            return `<span class="chip track-chip ${state_} ${c.id === currentUnit ? "current" : ""}" style="--uh:${unitHue(i)}" data-unit="${esc(c.id)}">
              <b>${i + 1}</b>${esc(labels[i] || c.title)}</span>`;
          })
          .join("")}
      </div>
    </section>

    <section class="progress-panel">
      <div class="pp-ring">
        <svg viewBox="0 0 84 84">
          <circle cx="42" cy="42" r="34" class="trk"/>
          <circle cx="42" cy="42" r="34" class="val" style="stroke-dasharray:213.6;stroke-dashoffset:${
            213.6 - 213.6 * (avg / 100)}"/>
        </svg>
        <b>${avg}<sup>%</sup></b>
      </div>
      <div class="pp-txt">
        <h3>${done.length ? "Your progress" : "Start the track"}</h3>
        <p>${
          done.length
            ? `<strong>${done.length} of ${cases.length}</strong> units completed · average score <strong>${avg}%</strong>. ${
                nextUp ? `Next up: <strong>${esc(nextUp.title)}</strong>.` : "Track complete."
              }`
            : "Work through the units in order. Every answer is scored 1–5 and explained immediately."
        }</p>
        <div class="pp-tools">
          <button class="btn btn-ghost btn-sm" type="button" data-action="export-progress">Export progress</button>
          <label class="btn btn-ghost btn-sm" for="import-progress">Import progress
            <input id="import-progress" type="file" accept="application/json,.json" data-action="import-progress" hidden />
          </label>
        </div>
      </div>
      ${
        nextUp
          ? `<a class="btn btn-primary pp-cta" href="${DSDS_BASE}/play/${esc(nextUp.id)}" data-nav="play">
              ${done.length ? "Continue" : "Start Unit 1"} →</a>`
          : ""
      }
    </section>

    <p class="track-label">Curriculum track — ${
      done.length ? `${done.length} of ${cases.length} complete` : "start at Unit 1"
    }${currentUnit ? ` · current unit: <strong>${esc((cases.find((c) => c.id === currentUnit) || {}).title || currentUnit)}</strong>` : ""}</p>

    <div class="case-grid">
      ${cases
        .map((c, i) => {
          const p = progress[c.id] || {};
          const complete = p.percent != null;
          const hue = unitHue(i);
          return `
        <a class="case-card ${complete ? "is-complete" : c === nextUp ? "is-next" : ""} ${c.id === currentUnit ? "is-current" : ""}"
           href="${DSDS_BASE}/play/${esc(c.id)}" data-nav="play" data-case="${esc(c.id)}" style="--uh:${hue}">
          <div class="cc-art" aria-hidden="true">
            ${Array.from({ length: 5 }, (_, k) => `<i style="--k:${k}"></i>`).join("")}
          </div>
          <div class="meta">
            <span class="unit-badge">Unit ${i + 1}</span>
            <span>${esc(c.episode || c.domain)}</span>
            <span>·</span>
            <span>L${c.difficulty}</span>
            ${complete ? `<span class="done-flag">✓ ${p.percent}%</span>` : ""}
            ${c.id === currentUnit ? `<span class="current-flag">▶ current</span>` : ""}
          </div>
          <h2>${esc(c.title)}</h2>
          <p class="blurb">${esc(c.blurb)}</p>
          <div class="stats">
            <span>${c.decision_count} decisions</span>
            <span>${c.stage_count} stages</span>
            <span class="go ${c === nextUp && !complete ? "is-next-go" : ""}">${complete ? "Play again" : c === nextUp ? "Continue →" : "Start →"}</span>
          </div>
        </a>`;
        })
        .join("")}
    </div>
  `;
  updatePill();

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

function renderPlay() {
  const step = state.steps[state.stepIndex];
  if (!step) {
    finishCase();
    return;
  }
  const { done, total } = decisionProgress();
  const pct = total ? Math.round((100 * done) / total) : 0;

  let body = `
    <div class="progress-wrap">
      <div class="progress-label">
        <span>${esc(state.caseData.title)}${
          state.practice
            ? ` <em class="mode-tag">review missed</em>`
            : ""
        }</span>
        <span data-progress>${done}/${total} decisions</span>
      </div>
      <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
      ${
        state.resumed
          ? `<p class="resume-note">▶ Resumed where you left off — your earlier answers are restored.</p>`
          : ""
      }
    </div>
  `;

  if (step.type === "intro") {
    body += renderIntro(state.caseData);
  } else if (step.type === "ops") {
    body += renderOps(state.caseData);
  } else if (step.type === "stage") {
    body += renderStageDecision(step);
  } else if (step.type === "decision") {
    body += renderDecision(step.section, step.decision);
  }

  $main().innerHTML = body;
  wirePlayHandlers(step);
  updatePill();
  focusForStep(step);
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

function renderIntro(c) {
  return `
    <div class="panel">
      <h3>${esc(c.episode || c.domain)}</h3>
      <h2>${esc(c.title)}</h2>
      <p class="muted" style="margin:0 0 1rem;font-family:var(--mono);font-size:0.8rem">
        Level ${c.difficulty} · ${esc(c.difficulty_label)} · ${esc(c.domain)}
      </p>
      <p class="story">${esc(c.story)}</p>
      <div class="constraint-box">
        <strong>Your job</strong>
        ${esc(c.initial_problem)}
      </div>
      ${
        c.data_description
          ? `<p class="muted" style="margin-top:1rem"><strong style="color:var(--text)">Data in this world</strong><br/>${esc(
              c.data_description
            )}</p>`
          : ""
      }
      <div class="btn-row">
        <button class="btn btn-primary" data-action="next">Begin</button>
        <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">Back to track</a>
      </div>
      <p class="kbd-hint">Keys: <kbd>Enter</kbd> continue · <kbd>A</kbd>–<kbd>D</kbd> pick an option</p>
    </div>
  `;
}

function renderOps(c) {
  const ops = (c.operations || [])
    .map((o) => {
      const flags = [];
      if (o.frequency) flags.push(o.frequency);
      if (o.latency_sensitive) flags.push("latency-sensitive");
      return `<li>
        <span class="name">${esc(o.name)}</span>
        ${flags.length ? `<span class="flags">${esc(flags.join(" · "))}</span>` : ""}
        <div class="muted">${esc(o.description)}</div>
      </li>`;
    })
    .join("");
  return `
    <div class="panel">
      <h2>Operations that matter</h2>
      <p class="muted">Hot paths should dominate your design choices.</p>
      <ul class="ops-list">${ops}</ul>
      <div class="btn-row">
        <button class="btn btn-primary" data-action="next">Continue to decisions</button>
      </div>
      <p class="kbd-hint">Press <kbd>Enter</kbd> to continue</p>
    </div>
  `;
}

function renderStageDecision(step) {
  const s = step.stage;
  const d = step.decision;
  return `
    <div class="panel">
      <h3>Stage ${s.stage} · ${esc(s.title)}</h3>
      ${s.scale_hint ? `<p class="muted" style="font-family:var(--mono);font-size:0.8rem;margin:0 0 0.75rem">Scale: ${esc(s.scale_hint)}</p>` : ""}
      <p class="story">${esc(s.narrative)}</p>
      <div class="constraint-box">
        <strong>New constraint</strong>
        ${esc(s.constraint)}
      </div>
      ${
        s.forces_reconsideration_of
          ? `<p class="muted" style="margin-top:0.75rem">Under pressure: ${esc(
              s.forces_reconsideration_of
            )}</p>`
          : ""
      }
    </div>
    ${renderDecisionBody(d, `Stage ${s.stage}`)}
  `;
}

function renderDecision(section, d) {
  return `
    <div class="panel" style="padding-bottom:0.5rem">
      <h3>${esc(section)}</h3>
    </div>
    ${renderDecisionBody(d, section)}
  `;
}

function renderDecisionBody(d, sectionLabel) {
  const graded = state.pendingGrade;
  const locked = !!graded;

  const opts = (d.options || [])
    .map((o) => {
      let cls = "opt-btn";
      if (locked && state.selectedKey === o.key) {
        cls += graded.is_best ? " selected best-reveal" : " selected wrong-pick";
      } else if (locked && o.key === graded.best_key && !graded.is_best) {
        cls += " best-reveal";
      }
      return `
        <button class="${cls}" data-choice="${esc(o.key)}" ${locked ? "disabled" : ""} aria-pressed="${
          locked && state.selectedKey === o.key ? "true" : "false"
        }">
          <span class="opt-key">${esc(o.key)}</span>
          <span>${esc(o.text)}</span>
        </button>`;
    })
    .join("");

  let fb = "";
  if (graded) {
    const sc = scoreClass(graded.score);
    const rationale = graded.best_feedback || graded.best_rationale || "";
    fb = `
      <div class="feedback ${sc}" aria-live="polite">
        <div class="score-row">
          <span class="score-dots">${scoreDots(graded.score)}</span>
          <span class="score-num">${graded.score}/5</span>
          ${graded.tag ? `<span class="tag">${esc(graded.tag)}</span>` : ""}
        </div>
        <p style="margin:0 0 0.5rem"><strong>Feedback:</strong> ${esc(graded.feedback)}</p>
        <div class="best-answer">
          <strong>${graded.is_best ? "Best answer — you picked it" : "Best answer"} (5/5):</strong>
          <span class="ba-opt">[${esc(graded.best_key)}] ${esc(graded.best_text)}</span>
          ${
            rationale
              ? `<div class="ba-why"><span class="ba-label">Why it's the best:</span> ${esc(rationale)}</div>`
              : ""
          }
        </div>
        ${
          graded.teaching_note
            ? `<p style="margin:0.5rem 0 0" class="muted"><strong style="color:var(--text)">Takeaway:</strong> ${esc(
                graded.teaching_note
              )}</p>`
            : ""
        }
        ${
          graded.best_path_summary
            ? `<div class="best-path"><strong>Design so far (best path):</strong> ${esc(
                graded.best_path_summary
              )}</div>`
            : ""
        }
        <div class="btn-row">
          <button class="btn btn-primary" data-action="next-after-grade">Continue</button>
        </div>
        <p class="kbd-hint">Keys: <kbd>Enter</kbd> continue</p>
      </div>`;
  }

  return `
    <div class="panel">
      <p class="prompt">${esc(d.prompt)}</p>
      <div class="options" data-decision="${esc(d.id)}" role="group" aria-label="Answer options">${opts}</div>
      ${
        locked
          ? ""
          : `<p class="kbd-hint">Keys: <kbd>A</kbd>–<kbd>D</kbd> pick an option · <kbd>Enter</kbd> confirm</p>`
      }
      ${fb}
    </div>
  `;
}

function advance() {
  state.pendingGrade = null;
  state.selectedKey = null;
  state.stepIndex += 1;
  if (state.stepIndex >= state.steps.length) {
    finishCase();
  } else {
    persistSession();
    renderPlay();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

function wirePlayHandlers(step) {
  $main().querySelectorAll("[data-action='next']").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.stepIndex += 1;
      persistSession();
      renderPlay();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  $main().querySelectorAll("[data-action='next-after-grade']").forEach((btn) => {
    btn.addEventListener("click", advance);
  });

  $main().querySelectorAll("[data-choice]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (state.busy || state.pendingGrade) return;
      const key = btn.getAttribute("data-choice");
      const decision =
        step.type === "stage" ? step.decision : step.type === "decision" ? step.decision : null;
      if (!decision) return;
      await submitAnswer(decision, key);
    });
  });
}

async function submitAnswer(decision, key) {
  if (state.busy || state.pendingGrade) return;
  state.busy = true;
  state.selectedKey = key;
  try {
    const grade = await api(`/api/cases/${state.caseData.id}/answer`, {
      method: "POST",
      body: JSON.stringify({ decision_id: decision.id, choice_key: key }),
    });
    state.pendingGrade = grade;
    state.answers.push({ decision_id: decision.id, choice_key: key, grade });
    state.earned += grade.weighted;
    state.maximum += grade.max_weighted;
    state.resumed = false;
    renderPlay();
    persistSession(); // saves graded answers + cursor
    announce(`Score ${grade.score} out of 5. Best answer: ${grade.best_key}.`);
    const fb = $main().querySelector(".feedback");
    if (fb) fb.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    state.selectedKey = null;
    window.alert(err.message || String(err));
    renderPlay();
  } finally {
    state.busy = false;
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
  if (state.practice) {
    state.report = practiceReport();
    state.view = "report";
    renderReport();
    return;
  }
  $main().innerHTML = `<div class="loading">Building your score report…</div>`;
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
    $main().innerHTML = `<div class="error">Could not complete session: ${esc(
      err.message
    )}<div class="btn-row" style="justify-content:center"><a class="btn btn-primary" href="${DSDS_BASE}/" data-nav="home">Home</a></div></div>`;
  }
}

function renderReport() {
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
    .map((a) => {
      const star = a.is_best ? "★" : "·";
      return `<li>
        <div class="q">${esc(a.prompt)}</div>
        <div>
          <span class="mark" style="color:${
            a.score >= 5 ? "var(--good)" : a.score >= 3 ? "var(--warn)" : "var(--bad)"
          }">${star} ${a.score}/5</span>
          You chose <strong>${esc(a.chosen_key)}</strong>: ${esc(a.chosen_text)}
          ${
            !a.is_best
              ? `<div class="muted" style="margin-top:0.25rem">Best was <strong>${esc(
                  a.best_key
                )}</strong>: ${esc(a.best_text)}</div>`
              : ""
          }
        </div>
      </li>`;
    })
    .join("");

  const weak =
    (r.weak || []).length > 0
      ? `<div class="debrief-section">
          <h3>Focus review</h3>
          <ul class="answer-list">
            ${r.weak
              .map(
                (w) =>
                  `<li><strong>${w.score}/5</strong> — ${esc(w.prompt)}<div class="muted">${esc(
                    w.feedback
                  )}</div></li>`
              )
              .join("")}
          </ul>
        </div>`
      : "";

  const candidates = (d.candidates || [])
    .map((c) => {
      const tags = [];
      if (c.is_strong_fit) tags.push('<span class="tag strong">STRONG FIT</span>');
      if (c.is_common_trap) tags.push('<span class="tag trap">TRAP</span>');
      return `<li>
        <strong>${esc(c.name)}</strong> ${tags.join(" ")}
        <div class="muted">Fits: ${esc(c.when_it_fits)}</div>
        <div class="muted">Fails: ${esc(c.when_it_fails)}</div>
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
        )}">Replay the ${missedIds.length} decision${missedIds.length === 1 ? "" : "s"} you scored &lt; 3</button>`
      : "";

  const nextLink = nextCase
    ? `<a class="btn btn-primary" href="${DSDS_BASE}/play/${esc(nextCase.id)}" data-nav="play" data-next-case="${esc(
        nextCase.id
      )}">Next unit: ${esc(nextCase.title)} →</a>`
    : `<a class="btn btn-primary" href="${DSDS_BASE}/?unit=${esc(r.case_id)}" data-nav="home">Track complete — back to units</a>`;

  const debriefPanel = r.practice
    ? `<div class="panel"><h2>Practice run</h2><p class="muted">You replayed ${answers ? (r.answers || []).length : 0} missed decision${
        (r.answers || []).length === 1 ? "" : "s"
      }. Practice runs don't change your saved unit score — go back to the unit to try the full case again.</p></div>`
    : `<div class="panel">
      <h2>Debrief</h2>
      <div class="debrief-section">
        <h3>Learning objective</h3>
        <p style="margin:0">${esc(d.learning_objective)}</p>
      </div>
      <div class="debrief-section">
        <h3>Expected reasoning arc</h3>
        <ol style="margin:0;padding-left:1.2rem;color:var(--muted)">${reasoning}</ol>
      </div>
      <div class="debrief-section">
        <h3>Candidate structures</h3>
        <ul class="answer-list">${candidates}</ul>
      </div>
      ${
        d.tradeoff_discussion
          ? `<div class="debrief-section"><h3>Trade-offs</h3><p class="muted" style="margin:0">${esc(
              d.tradeoff_discussion
            )}</p></div>`
          : ""
      }
      ${
        d.algorithm_sketch
          ? `<div class="debrief-section"><h3>Algorithm sketch</h3><pre class="code-block">${esc(
              d.algorithm_sketch
            )}</pre></div>`
          : ""
      }
      ${
        d.code_sketch
          ? `<div class="debrief-section"><h3>Code sketch</h3><pre class="code-block">${esc(
              d.code_sketch
            )}</pre></div>`
          : ""
      }
      ${
        d.extension_challenge
          ? `<div class="debrief-section"><h3>Extension</h3><p class="muted" style="margin:0">${esc(
              d.extension_challenge
            )}</p></div>`
          : ""
      }
    </div>`;

  $main().innerHTML = `
    <div class="panel report-hero" tabindex="-1">
      ${r.practice ? `<p class="mode-tag">Practice run</p>` : ""}
      <div class="big-score">${Math.round(r.percent)}%</div>
      <div class="band">${esc(r.band)}</div>
      <div class="substats">
        ${r.earned} / ${r.maximum} points · avg closeness ${r.average_closeness}/5
      </div>
      <p class="muted" style="margin-top:0.75rem">${esc(r.title)}</p>
      <div class="btn-row" style="justify-content:center">
        ${nextLink}
        <a class="btn btn-ghost" href="${DSDS_BASE}/play/${esc(r.case_id)}" data-nav="replay">Try again</a>
        ${missedBtn}
        <a class="btn btn-ghost" href="${DSDS_BASE}/" data-nav="home">All cases</a>
      </div>
    </div>

    <div class="panel">
      <h2>Per-decision breakdown</h2>
      <ul class="answer-list">${answers}</ul>
      ${weak}
    </div>

    ${debriefPanel}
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
  if (hero) hero.focus();
}

// ---------- keyboard shortcuts (A–D select, Enter confirm/continue) ----------
document.addEventListener("keydown", (e) => {
  if (state.view !== "play" || state.busy) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const t = e.target;
  const tag = (t && t.tagName ? t.tagName : "").toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select" || (t && t.isContentEditable)) return;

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
  const step = state.steps[state.stepIndex];
  if (isDecisionStep(step)) {
    const prior = state.answers.find((a) => a.decision_id === step.decision.id);
    if (prior) {
      state.pendingGrade = prior.grade;
      state.selectedKey = prior.choice_key;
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
  state.selectedKey = null;
  state.report = null;
  state.resumed = false;
  state.missedIds = missedIds || null;
  state.practice = !!missedIds;
  rememberUnit(caseId);
  syncUrl(missedIds ? `/play/${caseId}?missed=1` : `/play/${caseId}`);
  $main().innerHTML = `<div class="loading">Loading case…</div>`;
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
    $main().innerHTML = `<div class="error">${esc(err.message)}
      <div class="btn-row" style="justify-content:center"><a class="btn btn-primary" href="${DSDS_BASE}/" data-nav="home">Home</a></div></div>`;
  }
}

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
  state.view = "home";
  $main().innerHTML = `<div class="loading">Loading cases…</div>`;
  try {
    const data = await api("/api/cases");
    state.cases = data.cases || [];
    renderHome();
  } catch (err) {
    $main().innerHTML = `<div class="error">API error: ${esc(err.message)}</div>`;
  }
}

boot();
