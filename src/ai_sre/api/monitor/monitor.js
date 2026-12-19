const byId = (id) => document.getElementById(id);
const activeStages = new Set(["queued", "collecting", "reporting", "cancelling"]);
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const PUBLIC_FALLBACK_URL = "https://api-production-c67bec29.up.railway.app";
const eventLabels = {
  incident_accepted: "Alert acknowledged",
  alert_repeated: "Repeat alert grouped",
  lease_claimed: "Worker claimed investigation",
  evidence_collected: "Evidence recorded",
  investigation_completed: "Investigation completed",
  investigation_failed: "Investigation failed",
  investigation_cancelled: "Investigation cancelled",
};
const fmt = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeStyle: "medium"});
const params = new URLSearchParams(location.search);
const incidentId = params.get("incident");
const isAppsView = params.get("view") === "apps" && !incidentId;

const state = {
  cursor: 0,
  version: null,
  accepted: null,
  eventCount: 0,
  authenticated: false,
  email: null,
  incidents: [],
  apps: [],
  statusFilter: "all",
  serviceFilter: "",
  searchQuery: "",
};

let pendingPayload = null;
let verifyTimer = null;
let pollTimer = null;
let feedbackTimer = null;
let busy = false;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function label(value) {
  const text = String(value ?? "").replaceAll("_", " ");
  return text ? text[0].toUpperCase() + text.slice(1) : "Unknown";
}

function relativeTime(value) {
  if (!value || Number.isNaN(Date.parse(value))) return "—";
  const diffSec = Math.round((Date.now() - Date.parse(value)) / 1000);
  if (diffSec < 10) return "just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.round(diffHr / 24)}d ago`;
}

function timeEl(value, useRelative = false) {
  if (!value || Number.isNaN(Date.parse(value))) return el("span", "—", "aui-muted");
  const node = el("time", useRelative ? relativeTime(value) : fmt.format(new Date(value)));
  node.dateTime = value;
  node.title = fmt.format(new Date(value));
  return node;
}

function auiBadge(value, variant = "ok") {
  return el("span", label(value), variant === "ok" ? "aui-badge" : `aui-badge ${variant}`);
}

function stageVariant(stage) {
  if (stage === "completed") return "ok";
  if (stage === "failed" || stage === "cancelled") return "error";
  if (activeStages.has(stage)) return "info";
  return "neutral";
}

function field(name, value) {
  const group = el("div");
  const data = el("dd");
  data.append(value);
  group.append(el("dt", name), data);
  return group;
}

function feedback(message, isError = false) {
  clearTimeout(feedbackTimer);
  const banner = byId("feedback");
  byId("feedback-text").textContent = message;
  banner.className = isError ? "aui-banner error" : "aui-banner";
  banner.hidden = false;
  if (!isError) {
    feedbackTimer = setTimeout(() => { banner.hidden = true; }, 5000);
  }
}

async function copyText(text, button) {
  const original = button.textContent;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.append(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
  button.textContent = "Copied!";
  button.classList.add("is-copied");
  setTimeout(() => {
    button.textContent = original;
    button.classList.remove("is-copied");
  }, 1600);
}

function auiCodeCard(title, code) {
  const wrap = el("div", null, "aui-code-card");
  const header = el("div", null, "aui-code-head");
  const copyBtn = el("button", "Copy", "aui-btn aui-btn-sm");
  copyBtn.type = "button";
  copyBtn.addEventListener("click", () => copyText(code, copyBtn));
  header.append(el("span", title), copyBtn);
  wrap.append(header, el("pre", code, "aui-mono"));
  return wrap;
}

function aiSreUrl() {
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:|$)/i.test(location.origin)
    ? PUBLIC_FALLBACK_URL
    : location.origin;
}

function agentPrompt(stack, service, environment) {
  const stackDetails = {
    fastapi: {
      framework: "FastAPI / Python",
      where: "Add a Starlette/FastAPI middleware (using Python stdlib urllib.request + threading, or httpx if already installed — no extra packages needed) in the main FastAPI app entrypoint.",
    },
    express: {
      framework: "Express / Node.js",
      where: "Add an Express error-handling middleware (app.use((err, req, res, next) => ...)) and a 5xx response hook using native fetch() in the main server entrypoint.",
    },
    nodejs: {
      framework: "Node.js (Fastify / Koa / Native HTTP)",
      where: "Add a global error handler (e.g. Fastify setErrorHandler or HTTP request error wrapper) plus process.on('unhandledRejection' / 'uncaughtException') hooks using native fetch().",
    },
    nextjs: {
      framework: "Next.js (App Router / API Routes)",
      where: "Add instrumentation in instrumentation.ts (register() + onRequestError) or a shared API route wrapper using native fetch().",
    },
  }[stack];

  return `Integrate AI-SRE incident monitoring into this ${stackDetails.framework} backend (${service} / ${environment}).

Rules:
- Implement the code changes immediately without asking questions or pausing for environment variables/deployment. After finishing, simply remind the user to set AI_SRE_URL and AI_SRE_KEY in their hosting environment (e.g. Railway/Render/Vercel) before deploying.
- Put all new monitoring code inside a dedicated "ai-sre-monitoring/" folder at the repo root, and make only the minimal single-line registration in the main server entrypoint so existing backend files stay clean.
- Do NOT implement any incident categorization or severity-mapping logic — just pass the raw error/incident details; AI-SRE handles classification on its side.
- Do NOT write or add any tests.

1. Environment variables:
   Read AI_SRE_URL and AI_SRE_KEY from environment variables (never hardcode them in committed files). If either is missing at runtime, silently skip sending without throwing.
   Enforce HTTPS for AI_SRE_URL in production (allow http:// only for localhost / 127.0.0.1).
   (Set AI_SRE_URL="${aiSreUrl()}" and your AI_SRE_KEY from Step 1 in your hosting environment before deploying.)

2. Startup handshake:
   On server startup, send a non-blocking POST to {AI_SRE_URL}/v1/apps/handshake with header "X-AI-SRE-Key: {AI_SRE_KEY}" and body "{}".
   Log the handshake outcome (HTTP status or failure reason) without exposing credentials.

3. Capture server errors (non-blocking, fire-and-forget, 3s timeout, swallow errors):
   ${stackDetails.where}
   On any unhandled server error, failed request/stream error, or HTTP >= 500 response (do NOT report normal client-aborted disconnects as server errors), send the raw incident details to:
   POST {AI_SRE_URL}/v1/alerts
   Headers:
     Content-Type: application/json
     X-AI-SRE-Key: {AI_SRE_KEY}
   JSON body (strict validation rules):
     {
       "alertname": "<must match ^[A-Za-z_][A-Za-z0-9_:-]{0,127}$ — sanitize invalid chars>",
       "component": "<must match ^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$ — NO slashes; convert '/' to '.' and fallback to 'server'>",
       "summary": "<short one-line error summary, max 512 chars>",
       "error_message": "<raw error message or stack trace, max 2000 chars>"
     }

4. Security, rate limiting & deployment packaging:
   - Redact credentials, Bearer/Basic tokens, cookies, and sensitive PII from summary and error_message; never include request bodies or auth headers.
   - Apply bounded concurrency and rate limiting on alert delivery (e.g. max 2 in-flight requests and coalesce/drop repeated alerts within a short window).
   - Ensure the "ai-sre-monitoring/" folder is included in the production build, Dockerfile / container image, and deployment ignore rules (.gitignore / .dockerignore).
   - Never block or crash requests if AI-SRE is unreachable.
   - Remind the user at the end to set AI_SRE_URL and AI_SRE_KEY in their hosting environment, deploy the updated source code, and verify from the deployed app's startup logs that the handshake returned HTTP 200.`;
}

function deriveService(raw) {
  const trimmed = raw.trim();
  if (!trimmed) throw new Error("Enter your backend URL to continue.");
  const normalized = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
  let url;
  try {
    url = new URL(normalized);
  } catch {
    throw new Error("Enter a valid URL like api-production.up.railway.app");
  }
  const hostPart = url.hostname.split(".")[0].replace(/[^A-Za-z0-9_.-]/g, "-");
  const service = hostPart.replace(/-production$|-staging$/i, "") || "backend";
  const environment = /-staging/i.test(url.hostname) ? "staging" : "production";
  return {service, environment, health_url: url.toString()};
}

function auiStep(num, titleText) {
  const step = el("div", null, "aui-step");
  const head = el("div", null, "aui-step-head");
  head.append(el("span", String(num), "aui-step-num"), el("strong", titleText));
  step.append(head);
  return step;
}

function showIngestCallout(saved) {
  clearTimeout(verifyTimer);
  const callout = byId("ingest-callout");

  const closeBtn = el("button", "✕", "aui-btn-icon");
  closeBtn.type = "button";
  closeBtn.setAttribute("aria-label", "Dismiss setup wizard");
  closeBtn.addEventListener("click", () => {
    clearTimeout(verifyTimer);
    callout.hidden = true;
  });

  const head = el("div", null, "aui-wizard-head");
  const headText = el("div");
  const title = el("h2");
  title.append(el("span", null, "aui-dot warn"), `Setup ${saved.service} / ${saved.environment}`);
  headText.append(
    title,
    el(
      "p",
      "Complete the 3 steps below. This service appears under Connected & verified services once both checks pass.",
      "aui-muted aui-small aui-mt-1",
    ),
  );
  head.append(headText, closeBtn);

  // Step 1: Secret key
  const step1 = auiStep(1, "Save your service ingest key");
  if (saved.ingest_key) {
    const keyRow = el("div", null, "aui-key-box");
    const keyCopy = el("button", "Copy key", "aui-btn aui-btn-sm");
    keyCopy.type = "button";
    keyCopy.addEventListener("click", () => copyText(saved.ingest_key, keyCopy));
    keyRow.append(el("code", `AI_SRE_KEY=${saved.ingest_key}`, "aui-mono"), keyCopy);
    step1.append(el("p", "Shown once — copy it into your hosting environment variables.", "aui-muted aui-small"), keyRow);
  } else {
    const rotateRow = el("div", null, "aui-row");
    const rotateBtn = el("button", "Generate new key", "aui-btn");
    rotateBtn.type = "button";
    rotateBtn.addEventListener("click", async () => {
      rotateBtn.disabled = true;
      try {
        const res = await fetch(`/v1/apps/${saved.id}/rotate-key`, {method: "POST"});
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const rotated = await res.json();
        feedback(`Generated new ingest key for ${rotated.service}.`);
        showIngestCallout(rotated);
      } catch (err) {
        feedback(err.message || "Could not rotate key.", true);
        rotateBtn.disabled = false;
      }
    });
    rotateRow.append(el("p", "Key was shown when created. Rotate if you need a new one.", "aui-muted aui-small"), rotateBtn);
    step1.append(rotateRow);
  }

  // Step 2: Coding-agent prompt
  const step2 = auiStep(2, "Give this prompt to your coding agent");
  step2.append(el("p", "Select your backend framework, copy the prompt into Cursor / Claude Code / Codex, and deploy.", "aui-muted aui-small"));

  const stackTabs = [
    {id: "fastapi", label: "FastAPI (Python)"},
    {id: "express", label: "Express (Node.js)"},
    {id: "nodejs", label: "Node.js (HTTP / Fastify)"},
    {id: "nextjs", label: "Next.js"},
  ];
  const tabsBar = el("div", null, "aui-tabs");
  const promptSlot = el("div");
  const tabButtons = [];
  function selectStack(stack) {
    for (const b of tabButtons) b.classList.toggle("is-active", b.dataset.stack === stack.id);
    promptSlot.replaceChildren(
      auiCodeCard(`Coding Agent Prompt — ${stack.label}`, agentPrompt(stack.id, saved.service, saved.environment)),
    );
  }
  for (const stack of stackTabs) {
    const btn = el("button", stack.label, "aui-tab");
    btn.type = "button";
    btn.dataset.stack = stack.id;
    btn.addEventListener("click", () => selectStack(stack));
    tabButtons.push(btn);
    tabsBar.append(btn);
  }
  selectStack(stackTabs[0]);
  step2.append(tabsBar, promptSlot);

  // Step 3: Verification gates
  const step3 = auiStep(3, "Verify after deploying your server");
  step3.append(el("p", "Once your coding agent finishes and your server is deployed, click Verify connection below.", "aui-muted aui-small"));

  const healthRow = el("div", null, "aui-check-item");
  const healthState = el("span", "Checking…", "aui-badge neutral");
  healthRow.append(el("span", `1. Service URL reachable (${saved.health_url || "not configured"})`), healthState);

  const eventRow = el("div", null, "aui-check-item");
  const eventState = el("span", "Waiting for deploy…", "aui-badge neutral");
  eventRow.append(el("span", "2. Server handshake received (from deployed app)"), eventState);

  const checklist = el("div", null, "aui-stack");
  checklist.style.gap = "8px";
  checklist.append(healthRow, eventRow);

  const actionsRow = el("div", null, "aui-row");
  const recheckBtn = el("button", "Verify connection", "aui-btn aui-btn-primary");
  recheckBtn.type = "button";
  const doneLink = el("a", "Service verified — View Incidents →", "aui-btn aui-btn-primary");
  doneLink.href = "./";
  doneLink.hidden = true;
  actionsRow.append(recheckBtn, doneLink);
  step3.append(checklist, actionsRow);

  const stepsWrap = el("div", null, "aui-stack");
  stepsWrap.append(step1, step2, step3);

  callout.replaceChildren(head, stepsWrap);
  callout.hidden = false;
  callout.scrollIntoView({behavior: "smooth", block: "start"});

  let attempts = 0;
  async function pollVerify(manual = false) {
    clearTimeout(verifyTimer);
    if (manual) recheckBtn.disabled = true;
    attempts += 1;
    try {
      const res = await read(`/v1/apps/${saved.id}/verify`);
      const healthOk = Boolean(res.online);
      const sdkOk = Boolean(res.sdk_verified);

      healthRow.className = `aui-check-item ${healthOk ? "pass" : "fail"}`;
      healthState.className = `aui-badge ${healthOk ? "" : "error"}`;
      healthState.textContent = healthOk
        ? `Online · HTTP ${res.status_code}`
        : (res.status_code ? `HTTP ${res.status_code}` : "Unreachable");

      eventRow.className = `aui-check-item ${sdkOk ? "pass" : ""}`;
      eventState.className = `aui-badge ${sdkOk ? "" : "warn"}`;
      eventState.textContent = sdkOk ? "Key & handshake verified" : "Waiting for handshake";

      if (healthOk && sdkOk) {
        title.replaceChildren(el("span", null, "aui-dot"), `${saved.service} / ${saved.environment} is verified & live`);
        doneLink.hidden = false;
        recheckBtn.disabled = false;
        if (isAppsView) updateApps();
        return;
      }
    } catch {
      healthRow.className = "aui-check-item fail";
      healthState.className = "aui-badge error";
      healthState.textContent = "Check failed";
    } finally {
      recheckBtn.disabled = false;
    }
    if (!callout.hidden && attempts < 30) {
      verifyTimer = setTimeout(() => pollVerify(false), 3000);
    }
  }
  recheckBtn.addEventListener("click", () => {
    attempts = 0;
    pollVerify(true);
  });
  pollVerify(false);
}

function renderReport(report, stage) {
  const target = byId("report");
  target.replaceChildren();
  if (!report) {
    const msg = activeStages.has(stage)
      ? "Worker is actively collecting evidence and preparing a cited diagnosis…"
      : "No investigation report has been recorded yet.";
    target.append(el("p", msg, "aui-muted"));
    return;
  }
  const handoff = el("div", null, "aui-handoff");
  handoff.append(el("h3", "Handoff · AI SRE → On-Call Engineer"), el("p", report.handoff));
  target.append(
    el("div", null, "aui-row")?.appendChild(auiBadge(report.classification, report.classification === "resolved" ? "ok" : "warn"))?.parentNode || auiBadge(report.classification),
    el("p", report.summary),
  );
  if (report.evidence_references?.length) {
    const refs = el("div", null, "aui-row aui-gap-sm");
    refs.style.justifyContent = "flex-start";
    for (const source of report.evidence_references) {
      const link = el("a", `↗ ${label(source)}`, "aui-badge info");
      link.href = `#evidence-${source}`;
      link.addEventListener("click", () => {
        const node = byId(`evidence-${source}`);
        if (node) {
          node.classList.add("highlight");
          setTimeout(() => node.classList.remove("highlight"), 1800);
        }
      });
      refs.append(link);
    }
    target.append(refs);
  }
  target.append(handoff);
  if (report.reason) target.append(el("p", `Note: ${label(report.reason)}`, "aui-muted aui-small"));
}

function renderEvidence(findings) {
  const target = byId("evidence");
  target.replaceChildren();
  if (!findings) {
    target.append(el("p", "Evidence has not been collected yet.", "aui-muted"));
    return;
  }
  const items = findings.evidence ?? [];
  if (!items.length) {
    target.append(el("p", "No evidence sources returned data.", "aui-muted"));
  }
  for (const item of items) {
    const card = el("details", null, "aui-tool-card");
    card.id = `evidence-${item.source}`;
    const summary = el("summary");
    const title = el("div", null, "aui-tool-title");
    title.append(
      el("span", "▸", "aui-muted"),
      el("span", label(item.source)),
      auiBadge(item.status, item.status === "observed" ? "ok" : "warn"),
    );
    if (item.http_status != null) {
      title.append(auiBadge(`HTTP ${item.http_status}`, item.http_status >= 500 ? "error" : "ok"));
    }
    summary.append(title, timeEl(item.observed_at));

    const body = el("div", null, "aui-tool-body");
    const queryRow = el("div", null, "aui-row");
    const copyBtn = el("button", "Copy query", "aui-btn aui-btn-sm");
    copyBtn.type = "button";
    copyBtn.addEventListener("click", () => copyText(item.query, copyBtn));
    queryRow.append(el("span", "Query", "aui-small aui-muted"), copyBtn);
    body.append(queryRow, el("pre", item.query, "aui-mono"));

    card.append(summary, body);
    target.append(card);
  }
  if (findings.observations?.length || findings.gaps?.length) {
    const notes = el("details");
    notes.append(el("summary", `Collection notes & gaps (${(findings.observations?.length ?? 0) + (findings.gaps?.length ?? 0)})`));
    const body = el("div", null, "aui-stack aui-mt-2");
    body.style.gap = "6px";
    for (const text of [...(findings.observations ?? []), ...(findings.gaps ?? [])]) {
      body.append(el("p", text, "aui-small aui-muted"));
    }
    notes.append(body);
    target.append(notes);
  }
}

function renderIncident(incident, accepted) {
  byId("scope").textContent = `${incident.service} / ${incident.environment}`;
  byId("title").textContent = incident.alertname;
  byId("incident-id").textContent = incident.incident_id;
  byId("header-badges").replaceChildren(
    auiBadge(incident.status, incident.status === "open" ? "error" : "ok"),
    auiBadge(incident.stage, stageVariant(incident.stage)),
  );
  const cancelBtn = byId("cancel-incident");
  cancelBtn.hidden = !activeStages.has(incident.stage) || incident.stage === "cancelling";
  cancelBtn.dataset.incidentId = incident.incident_id;

  byId("metadata").replaceChildren(
    field("Acknowledged", timeEl(accepted?.occurred_at ?? incident.first_occurrence_at)),
    field("Status", auiBadge(incident.status, incident.status === "open" ? "error" : "ok")),
    field("Investigation", auiBadge(incident.stage, stageVariant(incident.stage))),
    field("Grouped alerts", el("span", String(incident.occurrences), "aui-num")),
  );
  renderReport(incident.report, incident.stage);
  renderEvidence(incident.findings);
}

function appendEvents(events) {
  const list = byId("events");
  for (const event of events) {
    state.eventCount += 1;
    const item = el("li");
    item.append(
      el("strong", eventLabels[event.event_type] ?? label(event.event_type)),
      el("p", `#${event.seq} · ${label(event.actor)}`),
      timeEl(event.occurred_at),
    );
    list.append(item);
  }
  byId("events-count").textContent = `${state.eventCount} event${state.eventCount === 1 ? "" : "s"}`;
}

async function read(path) {
  const response = await fetch(path, {headers: {"X-AI-SRE-Monitor": "1"}});
  if (response.ok) return response.json();
  const error = new Error(`API returned HTTP ${response.status}.`);
  error.status = response.status;
  throw error;
}

async function refreshSession() {
  try {
    const res = await fetch("/v1/session");
    const data = await res.json();
    state.authenticated = Boolean(data.authenticated);
    state.email = data.email ?? null;
  } catch {
    state.authenticated = false;
    state.email = null;
  }
  const pill = byId("session-pill");
  pill.textContent = state.email ?? "Signed in";
  pill.hidden = !state.authenticated;
  byId("auth-toggle").textContent = state.authenticated ? "Sign out" : "Log in";
}

function openAuthModal() {
  byId("auth-error").hidden = true;
  const modal = byId("auth-modal");
  if (!modal.open) modal.showModal();
  byId("login-form").elements.email.focus();
}

async function registerService(payload) {
  if (!state.authenticated) {
    pendingPayload = payload;
    openAuthModal();
    return false;
  }
  const response = await fetch("/v1/apps", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  if (response.status === 401) {
    pendingPayload = payload;
    openAuthModal();
    return false;
  }
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.message || `HTTP ${response.status}`);
  }
  const saved = await response.json();
  showIngestCallout(saved);
  feedback(`Connected ${saved.service} / ${saved.environment}.`);
  return true;
}

function renderFilteredIncidents() {
  const target = byId("incidents");
  const query = state.searchQuery.trim().toLowerCase();
  const filtered = state.incidents.filter((i) => {
    if (state.statusFilter !== "all" && i.status !== state.statusFilter) return false;
    if (state.serviceFilter && i.service !== state.serviceFilter) return false;
    if (query) {
      const hay = `${i.alertname} ${i.service} ${i.environment} ${i.stage} ${i.status}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  target.replaceChildren();
  if (!state.incidents.length) {
    const empty = el("li", null, "aui-empty");
    empty.append(
      el("strong", state.apps.length ? "All systems quiet" : "No services connected yet"),
      el(
        "p",
        state.apps.length
          ? "Your registered services are being monitored. Incidents will appear here automatically."
          : "Add your backend URL to start catching database, API, timeout, and 5xx issues.",
        "aui-small",
      ),
    );
    if (!state.apps.length) {
      const cta = el("a", "+ Add your first service", "aui-btn aui-btn-primary");
      cta.href = "?view=apps";
      empty.append(cta);
    }
    target.append(empty);
    return;
  }

  if (!filtered.length) {
    const empty = el("li", null, "aui-empty");
    empty.append(el("strong", "No matching incidents"), el("p", "Try clearing your search or status filter.", "aui-small"));
    target.append(empty);
    return;
  }

  for (const incident of filtered) {
    const item = el("li");
    const link = el("a", null, "aui-list-row");
    link.href = `?incident=${encodeURIComponent(incident.incident_id)}`;

    const left = el("div", null, "aui-row aui-gap-sm");
    left.style.flexWrap = "nowrap";
    const info = el("div");
    const sub = el("div", null, "aui-muted aui-small");
    sub.append(el("span", `${incident.service} / ${incident.environment} · `), timeEl(incident.created_at, true));
    info.append(el("strong", incident.alertname), sub);
    left.append(el("span", null, incident.status === "open" ? "aui-dot error" : "aui-dot"), info);

    const badges = el("div", null, "aui-row aui-gap-sm");
    badges.append(
      auiBadge(incident.status, incident.status === "open" ? "error" : "ok"),
      auiBadge(incident.stage, stageVariant(incident.stage)),
    );
    link.append(left, badges);
    item.append(link);
    target.append(item);
  }
}

async function verifyAllApps(apps) {
  return Promise.all(
    apps.map(async (app) => {
      try {
        const verify = await read(`/v1/apps/${app.id}/verify`);
        return {app, verify};
      } catch {
        return {app, verify: {online: false, status_code: null, sdk_verified: false, alerts_received: 0}};
      }
    }),
  );
}

function renderServiceStatusList(verifiedApps, incidents) {
  const list = byId("service-status-list");
  const summary = byId("service-status-summary");
  list.replaceChildren();
  if (!verifiedApps.length) {
    summary.textContent = "No services connected";
    const empty = el("li", null, "aui-empty");
    empty.append(
      el("strong", "No services connected yet"),
      el("p", "Connect and verify a backend service to see its live status here.", "aui-small"),
    );
    const cta = el("a", "+ Connect service", "aui-btn aui-btn-primary");
    cta.href = "?view=apps";
    empty.append(cta);
    list.append(empty);
    return;
  }

  const onlineCount = verifiedApps.filter((r) => r.verify.online).length;
  summary.textContent = `${onlineCount} of ${verifiedApps.length} online`;

  for (const {app, verify} of verifiedApps) {
    const isVerified = Boolean(verify.online) && Boolean(verify.sdk_verified);
    const openForApp = incidents.filter(
      (i) => i.service === app.service && i.environment === app.environment && i.status === "open",
    ).length;

    const row = el("li", null, "aui-list-row");
    const left = el("div", null, "aui-row aui-gap-sm");
    const dotClass = verify.online ? "aui-dot" : (verify.status_code ? "aui-dot warn" : "aui-dot error");
    const info = el("div");
    info.append(
      el("strong", `${app.service} / ${app.environment}`),
      el("div", app.health_url || "No health URL configured", "aui-mono aui-muted"),
    );
    left.append(el("span", null, dotClass), info);

    const meta = el("div", null, "aui-row aui-gap-sm");
    meta.append(
      auiBadge(
        verify.online ? `Online · HTTP ${verify.status_code}` : (verify.status_code ? `HTTP ${verify.status_code}` : "Unreachable"),
        verify.online ? "ok" : "error",
      ),
      auiBadge(isVerified ? "Verified" : "Setup incomplete", isVerified ? "ok" : "warn"),
      auiBadge(`${openForApp} open`, openForApp > 0 ? "error" : "neutral"),
    );
    if (!isVerified) {
      const setupBtn = el("button", "Complete setup", "aui-btn");
      setupBtn.type = "button";
      setupBtn.addEventListener("click", () => showIngestCallout(app));
      meta.append(setupBtn);
    }
    row.append(left, meta);
    list.append(row);
  }
}

async function updateDashboard() {
  const [{incidents}, {apps}] = await Promise.all([read("/v1/incidents"), read("/v1/apps")]);
  const appKeys = new Set(apps.map((a) => `${a.service}::${a.environment}`));
  const scopedIncidents = incidents.filter((i) => appKeys.has(`${i.service}::${i.environment}`));

  state.apps = apps;
  state.incidents = scopedIncidents;

  const verifiedApps = await verifyAllApps(apps);
  const fullyVerifiedCount = verifiedApps.filter(
    (r) => Boolean(r.verify.online) && Boolean(r.verify.sdk_verified),
  ).length;

  byId("kpi-apps").textContent = String(fullyVerifiedCount);
  byId("kpi-open").textContent = String(scopedIncidents.filter((i) => i.status === "open").length);
  byId("kpi-active").textContent = String(scopedIncidents.filter((i) => activeStages.has(i.stage)).length);
  byId("kpi-done").textContent = String(scopedIncidents.filter((i) => i.stage === "completed").length);
  byId("incidents-count").textContent = `${scopedIncidents.length} reported`;
  byId("last-updated").textContent = `Updated ${fmt.format(new Date())} · auto-refreshes every 5s`;

  const serviceSelect = byId("service-filter");
  const prev = state.serviceFilter;
  const services = [...new Set(apps.map((a) => a.service))].sort();
  serviceSelect.replaceChildren(el("option", "All services"));
  serviceSelect.firstChild.value = "";
  for (const name of services) {
    const opt = el("option", name);
    opt.value = name;
    serviceSelect.append(opt);
  }
  if (services.includes(prev)) serviceSelect.value = prev;
  else state.serviceFilter = "";

  byId("hero").hidden = true;
  byId("apps-view").hidden = true;
  byId("workspace").hidden = true;
  byId("dashboard").hidden = false;
  renderServiceStatusList(verifiedApps, scopedIncidents);
  renderFilteredIncidents();
  return true;
}

function buildAppCard({app, verify}, isVerified) {
  const item = el("li", null, "aui-stack");
  item.style.padding = "14px 0";
  item.style.gap = "10px";

  const head = el("div", null, "aui-row");
  const title = el("div", null, "aui-row aui-gap-sm");
  const dot = el("span", null, verify.online ? "aui-dot" : (verify.status_code ? "aui-dot warn" : "aui-dot error"));
  title.append(dot, el("strong", app.service), el("span", app.environment, "aui-pill aui-mono"));

  const statusBadge = auiBadge(
    verify.online ? `Online · HTTP ${verify.status_code}` : (verify.status_code ? `HTTP ${verify.status_code}` : "Unreachable"),
    verify.online ? "ok" : "error",
  );
  const setupBadge = auiBadge(isVerified ? "Verified" : "Unverified", isVerified ? "ok" : "warn");
  const setupBtn = el("button", isVerified ? "View prompt" : "Continue setup", isVerified ? "aui-btn" : "aui-btn aui-btn-primary");
  setupBtn.type = "button";
  setupBtn.addEventListener("click", () => showIngestCallout(app));

  const actions = el("div", null, "aui-row aui-gap-sm");
  actions.append(statusBadge, setupBadge, setupBtn);
  head.append(title, actions);

  const endpoints = el("div", null, "aui-row aui-gap-sm");
  endpoints.style.justifyContent = "flex-start";
  if (app.health_url) endpoints.append(el("span", `Health: ${app.health_url}`, "aui-badge neutral aui-mono"));
  if (app.prometheus_url) endpoints.append(el("span", `Prometheus: ${app.prometheus_url}`, "aui-badge neutral aui-mono"));
  if (app.loki_url) endpoints.append(el("span", `Loki: ${app.loki_url}`, "aui-badge neutral aui-mono"));
  endpoints.append(el("span", `Events: ${verify.alerts_received ?? 0}`, "aui-badge neutral"));

  item.append(head, endpoints);
  return item;
}

async function updateApps() {
  const {apps} = await read("/v1/apps");
  state.apps = apps;
  const verifiedApps = await verifyAllApps(apps);
  const connected = verifiedApps.filter((r) => Boolean(r.verify.online) && Boolean(r.verify.sdk_verified));
  const pending = verifiedApps.filter((r) => !(Boolean(r.verify.online) && Boolean(r.verify.sdk_verified)));

  byId("apps-count").textContent = `${connected.length} verified`;
  const target = byId("apps-list");
  target.replaceChildren();
  if (!connected.length) {
    const empty = el("li", null, "aui-empty");
    empty.append(
      el("strong", "No verified services yet"),
      el("p", "A service appears here only after its health check passes and its server handshake is received.", "aui-small"),
    );
    target.append(empty);
  }
  for (const entry of connected) target.append(buildAppCard(entry, true));

  const pendingPanel = byId("pending-apps-panel");
  const pendingList = byId("pending-apps-list");
  pendingList.replaceChildren();
  pendingPanel.hidden = pending.length === 0;
  byId("pending-apps-count").textContent = `${pending.length} unverified`;
  for (const entry of pending) pendingList.append(buildAppCard(entry, false));

  byId("hero").hidden = true;
  byId("dashboard").hidden = true;
  byId("workspace").hidden = true;
  byId("apps-view").hidden = false;
  return false;
}

async function updateIncident() {
  const path = `/v1/incidents/${incidentId}`;
  const incident = await read(path);
  const page = await read(`${path}/events?cursor=${state.cursor}&limit=50`);
  state.accepted ??= page.events.find((event) => event.event_type === "incident_accepted");
  state.cursor = page.next_cursor;
  if (state.version !== incident.version) {
    renderIncident(incident, state.accepted);
    state.version = incident.version;
  }
  appendEvents(page.events);
  byId("more").hidden = page.events.length < 50;
  byId("hero").hidden = true;
  byId("dashboard").hidden = true;
  byId("apps-view").hidden = true;
  byId("workspace").hidden = false;
  return activeStages.has(incident.stage) && byId("more").hidden;
}

async function update() {
  if (busy) return;
  clearTimeout(pollTimer);
  busy = true;
  const buttons = [byId("refresh-list"), byId("refresh-apps"), byId("refresh"), byId("more")];
  for (const b of buttons) if (b) b.disabled = true;
  try {
    await refreshSession();
    if (!state.authenticated && !incidentId) {
      byId("hero").hidden = false;
      byId("dashboard").hidden = true;
      byId("apps-view").hidden = true;
      byId("workspace").hidden = true;
      if (isAppsView) openAuthModal();
      return;
    }
    const shouldPoll = await (
      incidentId ? updateIncident() : isAppsView ? updateApps() : updateDashboard()
    );
    if (shouldPoll === true) pollTimer = setTimeout(update, 5000);
  } catch (error) {
    if (error.status === 401) {
      byId("hero").hidden = false;
      byId("dashboard").hidden = true;
      byId("apps-view").hidden = true;
      openAuthModal();
    } else {
      feedback(error.status ? error.message : "Could not reach the API. Retrying…", true);
      if (!error.status || error.status >= 500) pollTimer = setTimeout(update, 5000);
    }
  } finally {
    busy = false;
    for (const b of buttons) if (b) b.disabled = false;
  }
}

/* Theme switcher (affectUI light default + .dark / data-theme) */
const savedTheme = localStorage.getItem("aui-theme") || "light";
document.documentElement.setAttribute("data-theme", savedTheme);
document.documentElement.classList.toggle("dark", savedTheme === "dark");
byId("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  document.documentElement.classList.toggle("dark", next === "dark");
  localStorage.setItem("aui-theme", next);
});

/* Event wiring */
byId("feedback-close").addEventListener("click", () => {
  clearTimeout(feedbackTimer);
  byId("feedback").hidden = true;
});

byId("auth-toggle").addEventListener("click", async () => {
  if (state.authenticated) {
    byId("auth-toggle").disabled = true;
    try {
      await fetch("/v1/session", {method: "DELETE"});
      clearTimeout(verifyTimer);
      clearTimeout(pollTimer);
      byId("ingest-callout").hidden = true;
      await refreshSession();
      feedback("Signed out.");
      await update();
    } finally {
      byId("auth-toggle").disabled = false;
    }
  } else {
    openAuthModal();
  }
});

byId("login-cancel").addEventListener("click", () => {
  byId("auth-modal").close();
  pendingPayload = null;
});

byId("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const errBox = byId("auth-error");
  const submitBtn = byId("login-submit");
  errBox.hidden = true;
  submitBtn.disabled = true;
  const email = String(new FormData(form).get("email") ?? "").trim();
  try {
    const response = await fetch("/v1/session", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({email}),
    });
    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.message || `HTTP ${response.status}`);
    }
    form.reset();
    byId("auth-modal").close();
    await refreshSession();
    feedback(`Signed in as ${state.email ?? "operator"}.`);
    if (pendingPayload) {
      const payload = pendingPayload;
      pendingPayload = null;
      await registerService(payload);
    }
    await update();
  } catch (error) {
    errBox.textContent = error.message || "Sign in failed.";
    errBox.hidden = false;
  } finally {
    submitBtn.disabled = false;
  }
});

async function handleQuickAdd(form, errEl) {
  if (errEl) errEl.hidden = true;
  try {
    const payload = deriveService(form.elements.url.value);
    if (await registerService(payload)) {
      form.reset();
      await update();
    }
  } catch (error) {
    const msg = error.message || "Enter a valid URL like api-production.up.railway.app";
    if (errEl) {
      errEl.textContent = msg;
      errEl.hidden = false;
    } else {
      feedback(msg, true);
    }
  }
}

byId("quick-add-form").addEventListener("submit", (event) => {
  event.preventDefault();
  handleQuickAdd(event.currentTarget, byId("quick-add-error"));
});

byId("apps-quick-form").addEventListener("submit", (event) => {
  event.preventDefault();
  handleQuickAdd(event.currentTarget, null);
});

byId("app-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(event.currentTarget);
  const payload = {
    service: String(data.get("service") ?? "").trim(),
    environment: String(data.get("environment") ?? "").trim(),
    health_url: String(data.get("health_url") ?? "").trim() || null,
    prometheus_url: String(data.get("prometheus_url") ?? "").trim() || null,
    loki_url: String(data.get("loki_url") ?? "").trim() || null,
  };
  try {
    if (await registerService(payload)) {
      event.currentTarget.reset();
      await updateApps();
    }
  } catch (error) {
    feedback(error.message || "Could not register service.", true);
  }
});

for (const pill of document.querySelectorAll("[data-status]")) {
  pill.addEventListener("click", () => {
    state.statusFilter = pill.dataset.status;
    for (const p of document.querySelectorAll("[data-status]")) {
      p.classList.toggle("is-active", p === pill);
    }
    renderFilteredIncidents();
  });
}

byId("service-filter").addEventListener("change", (event) => {
  state.serviceFilter = event.currentTarget.value;
  renderFilteredIncidents();
});

byId("search-incidents").addEventListener("input", (event) => {
  state.searchQuery = event.currentTarget.value;
  renderFilteredIncidents();
});

byId("copy-incident-id").addEventListener("click", (event) => {
  copyText(byId("incident-id").textContent, event.currentTarget);
});

byId("cancel-incident").addEventListener("click", async (event) => {
  const id = event.currentTarget.dataset.incidentId;
  if (!id || !confirm("Cancel this ongoing investigation?")) return;
  event.currentTarget.disabled = true;
  try {
    const res = await fetch(`/v1/incidents/${encodeURIComponent(id)}/cancel`, {method: "POST"});
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `HTTP ${res.status}`);
    }
    feedback("Cancellation requested.");
    await update();
  } catch (error) {
    feedback(error.message || "Could not cancel investigation.", true);
  } finally {
    event.currentTarget.disabled = false;
  }
});

if (isAppsView) {
  byId("nav-incidents").removeAttribute("aria-current");
  byId("nav-apps").setAttribute("aria-current", "page");
}

if (incidentId && !uuid.test(incidentId)) {
  feedback("That incident link is invalid. Return to Incidents to pick a record.", true);
} else {
  byId("refresh-list").addEventListener("click", update);
  byId("refresh-apps").addEventListener("click", update);
  byId("refresh").addEventListener("click", update);
  byId("more").addEventListener("click", update);
  update();
}
