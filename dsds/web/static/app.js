/**
 * DSDS student SPA — home catalog + guided MCQ play + score report.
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
};

// ---------- API ----------
const DSDS_BASE = location.pathname.startsWith("/dsds") ? "/dsds" : "";

async function api(path, opts = {}) {
  const res = await fetch(`${DSDS_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText || "Request failed");
  return data;
}

// ---------- routing ----------
function routeFromLocation() {
  const path = location.pathname.replace(/\/+$/, "") || "/";
  const localPath = DSDS_BASE && path.startsWith(DSDS_BASE)
    ? path.slice(DSDS_BASE.length) || "/"
    : path;
  const m = localPath.match(/^\/play\/([a-z0-9_]+)$/i);
  if (m) return { view: "play", caseId: m[1] };
  if (localPath === "/report") return { view: "report" };
  return { view: "home" };
}

function navigate(url, { replace = false } = {}) {
  const target = DSDS_BASE && url.startsWith(DSDS_BASE)
    ? url
    : DSDS_BASE && url.startsWith("/")
      ? `${DSDS_BASE}${url}`
      : url;
  if (replace) history.replaceState({}, "", target);
  else history.pushState({}, "", target);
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

function buildSteps(caseData) {
  const steps = [];
  steps.push({ type: "intro" });
  steps.push({ type: "ops" });
  for (const d of caseData.setup_decisions || []) {
    steps.push({ type: "decision", section: "Setup", decision: d });
  }
  for (const s of caseData.stages || []) {
    steps.push({
      type: "stage",
      stage: s,
      decision: s.decision,
      section: `Stage ${s.stage}`,
    });
  }
  for (const d of caseData.closing_decisions || []) {
    steps.push({ type: "decision", section: "Lock the design", decision: d });
  }
  for (const d of caseData.reflection_questions || []) {
    steps.push({ type: "decision", section: "Reflect", decision: d });
  }
  return steps;
}

function decisionProgress() {
  const decSteps = state.steps.filter(
    (s) => s.type === "decision" || s.type === "stage"
  );
  const done = state.answers.length;
  return { done, total: decSteps.length };
}

// ---------- views ----------
/* ---- local progress: which cases are done, and how well ---- */
const PROGRESS_KEY = "dsds.progress.v1";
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

/* one deterministic hue per unit, so every case card has its own identity */
function unitHue(i) {
  return (196 + i * 47) % 360;
}

function renderHome() {
  const cases = state.cases;
  const progress = loadProgress();
  const done = cases.filter((c) => progress[c.id] && progress[c.id].percent != null);
  const nextUp = cases.find((c) => !progress[c.id] || progress[c.id].percent == null) || cases[0];
  const avg = done.length
    ? Math.round(done.reduce((a, c) => a + (progress[c.id].percent || 0), 0) / done.length)
    : 0;

  $main().innerHTML = `
    <section class="hero">
      <p class="eyebrow"><i class="live"></i> 6-UNIT PROGRESSIVE TRACK</p>
      <h1>Learn data structures by <em>choosing under pressure</em></h1>
      <p>
        Work through a clear path: arrays → linked lists → stack → queue →
        hash maps &amp; sets → heaps. Each case is about
        <strong>which structure fits the operations</strong>,
        not vague product strategy. Pick A–D, get a score from 1–5, learn why.
      </p>
      <div class="how">
        ${["Arrays", "Linked lists", "Stack", "Queue", "Map & set", "Heap"]
          .map((label, i) => {
            const c = cases[i];
            const p = c ? progress[c.id] : null;
            const state_ = p && p.percent != null ? "done" : c === nextUp ? "next" : "";
            return `<span class="chip track-chip ${state_}" style="--uh:${unitHue(i)}">
              <b>${i + 1}</b>${label}</span>`;
          }).join("")}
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
            : "Work through the six units in order. Every answer is scored 1–5 and explained immediately."
        }</p>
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
    }</p>

    <div class="case-grid">
      ${cases
        .map((c, i) => {
          const p = progress[c.id] || {};
          const complete = p.percent != null;
          const hue = unitHue(i);
          return `
        <a class="case-card ${complete ? "is-complete" : c === nextUp ? "is-next" : ""}"
           href="${DSDS_BASE}/play/${esc(c.id)}" data-nav="play" style="--uh:${hue}">
          <div class="cc-art" aria-hidden="true">
            ${Array.from({ length: 5 }, (_, k) => `<i style="--k:${k}"></i>`).join("")}
          </div>
          <div class="meta">
            <span class="unit-badge">Unit ${i + 1}</span>
            <span>${esc(c.episode || c.domain)}</span>
            <span>·</span>
            <span>L${c.difficulty}</span>
            ${complete ? `<span class="done-flag">✓ ${p.percent}%</span>` : ""}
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
        <span>${esc(state.caseData.title)}</span>
        <span>${done}/${total} decisions</span>
      </div>
      <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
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
        <a class="btn btn-ghost" href="/" data-nav="home">Back</a>
      </div>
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
      } else if (locked) {
        cls += "";
      }
      return `
        <button class="${cls}" data-choice="${esc(o.key)}" ${locked ? "disabled" : ""}>
          <span class="opt-key">${esc(o.key)}</span>
          <span>${esc(o.text)}</span>
        </button>`;
    })
    .join("");

  let fb = "";
  if (graded) {
    const sc = scoreClass(graded.score);
    fb = `
      <div class="feedback ${sc}">
        <div class="score-row">
          <span class="score-dots">${scoreDots(graded.score)}</span>
          <span class="score-num">${graded.score}/5</span>
          ${graded.tag ? `<span class="tag">${esc(graded.tag)}</span>` : ""}
        </div>
        <p style="margin:0 0 0.5rem"><strong>Feedback:</strong> ${esc(graded.feedback)}</p>
        ${
          !graded.is_best
            ? `<p style="margin:0 0 0.5rem" class="muted"><strong style="color:var(--good)">Closer (5/5):</strong> [${esc(
                graded.best_key
              )}] ${esc(graded.best_text)}
              ${
                graded.best_feedback
                  ? `<br/><span style="opacity:0.9">${esc(graded.best_feedback)}</span>`
                  : ""
              }
            </p>`
            : ""
        }
        ${
          graded.teaching_note
            ? `<p style="margin:0" class="muted"><strong style="color:var(--text)">Takeaway:</strong> ${esc(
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
      </div>`;
  }

  return `
    <div class="panel">
      <p class="prompt">${esc(d.prompt)}</p>
      <div class="options" data-decision="${esc(d.id)}">${opts}</div>
      ${fb}
    </div>
  `;
}

function wirePlayHandlers(step) {
  $main().querySelectorAll("[data-action='next']").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.stepIndex += 1;
      renderPlay();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  $main().querySelectorAll("[data-action='next-after-grade']").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.pendingGrade = null;
      state.selectedKey = null;
      state.stepIndex += 1;
      if (state.stepIndex >= state.steps.length) {
        finishCase();
      } else {
        renderPlay();
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
  });

  $main().querySelectorAll("[data-choice]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (state.busy || state.pendingGrade) return;
      const key = btn.getAttribute("data-choice");
      const decision =
        step.type === "stage" ? step.decision : step.type === "decision" ? step.decision : null;
      if (!decision) return;
      state.busy = true;
      state.selectedKey = key;
      try {
        const grade = await api(`/api/cases/${state.caseData.id}/answer`, {
          method: "POST",
          body: JSON.stringify({ decision_id: decision.id, choice_key: key }),
        });
        state.pendingGrade = grade;
        state.answers.push({
          decision_id: decision.id,
          choice_key: key,
          grade,
        });
        state.earned += grade.weighted;
        state.maximum += grade.max_weighted;
        renderPlay();
        // scroll to feedback
        const fb = $main().querySelector(".feedback");
        if (fb) fb.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } catch (err) {
        alert(err.message || String(err));
      } finally {
        state.busy = false;
      }
    });
  });
}

async function finishCase() {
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
    } catch { /* progress is best-effort */ }
    renderReport();
  } catch (err) {
    $main().innerHTML = `<div class="error">Could not complete session: ${esc(
      err.message
    )}<div class="btn-row" style="justify-content:center"><a class="btn btn-primary" href="/" data-nav="home">Home</a></div></div>`;
  }
}

function renderReport() {
  const r = state.report;
  if (!r) {
    navigate("/", { replace: true });
    return;
  }
  const d = r.debrief || {};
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

  $main().innerHTML = `
    <div class="panel report-hero">
      <div class="big-score">${Math.round(r.percent)}%</div>
      <div class="band">${esc(r.band)}</div>
      <div class="substats">
        ${r.earned} / ${r.maximum} points · avg closeness ${r.average_closeness}/5
      </div>
      <p class="muted" style="margin-top:0.75rem">${esc(r.title)}</p>
      <div class="btn-row" style="justify-content:center">
        <a class="btn btn-primary" href="${DSDS_BASE}/play/${esc(r.case_id)}" data-nav="replay">Try again</a>
        <a class="btn btn-ghost" href="/" data-nav="home">All cases</a>
      </div>
    </div>

    <div class="panel">
      <h2>Per-decision breakdown</h2>
      <ul class="answer-list">${answers}</ul>
      ${weak}
    </div>

    <div class="panel">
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
    </div>
  `;
  updatePill();
  // rebind nav on dynamic links
  $main().querySelectorAll("a[data-nav='replay']").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      startPlay(r.case_id);
    });
  });
}

// ---------- boot ----------
async function startPlay(caseId) {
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
  navigate(`/play/${caseId}`);
  $main().innerHTML = `<div class="loading">Loading case…</div>`;
  try {
    const data = await api(`/api/cases/${caseId}`);
    state.caseData = data;
    state.steps = buildSteps(data);
    renderPlay();
  } catch (err) {
    $main().innerHTML = `<div class="error">${esc(err.message)}
      <div class="btn-row" style="justify-content:center"><a class="btn btn-primary" href="/" data-nav="home">Home</a></div></div>`;
  }
}

async function boot() {
  const r = routeFromLocation();
  if (r.view === "play") {
    await startPlay(r.caseId);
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
