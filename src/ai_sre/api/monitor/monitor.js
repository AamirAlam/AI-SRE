const byId = (id) => document.getElementById(id);
const activeStages = new Set(["queued", "collecting", "reporting", "cancelling"]);
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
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

function element(tag, text, className) {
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
  if (!value || Number.isNaN(Date.parse(value))) return element("span", "—", "muted");
  const node = element("time", useRelative ? relativeTime(value) : fmt.format(new Date(value)));
  node.dateTime = value;
  node.title = fmt.format(new Date(value));
  return node;
}

function badge(value, variant = "ok") {
  const cls = variant === "ok" ? "badge" : `badge ${variant}`;
  return element("span", label(value), cls);
}

function stageVariant(stage) {
  if (stage === "completed") return "ok";
  if (stage === "failed" || stage === "cancelled") return "attention";
  if (activeStages.has(stage)) return "info";
  return "neutral";
}

function field(name, value) {
  const group = element("div");
  const data = element("dd");
  data.append(value);
  group.append(element("dt", name), data);
  return group;
}

function feedback(message, isError = false) {
  clearTimeout(feedbackTimer);
  const banner = byId("feedback");
  byId("feedback-text").textContent = message;
  banner.className = isError ? "banner error" : "banner";
  banner.hidden = false;
  if (!isError) {
    feedbackTimer = setTimeout(() => { banner.hidden = true; }, 5000);
  }
}

function hideFeedback() {
  clearTimeout(feedbackTimer);
  byId("feedback").hidden = true;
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
  button.classList.add("copied");
  setTimeout(() => {
    button.textContent = original;
    button.classList.remove("copied");
  }, 1600);
}

function codeBlock(title, code) {
  const wrap = element("div", null, "code-block");
  const header = element("div", null, "code-block-header");
  const copyBtn = element("button", "Copy", "btn-copy");
  copyBtn.type = "button";
  copyBtn.addEventListener("click", () => copyText(code, copyBtn));
  header.append(element("span", title), copyBtn);
  wrap.append(header, element("pre", code, "mono"));
  return wrap;
}

const PUBLIC_FALLBACK_URL = "https://api-production-c67bec29.up.railway.app";
function aiSreUrl() {
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:|$)/i.test(location.origin)
    ? PUBLIC_FALLBACK_URL
    : location.origin;
}

function agentPrompt(stack, service, environment, ingestKey = "$AI_SRE_KEY") {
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

function deploySnippet(service, environment) {
  return `curl -X POST ${location.origin}/v1/deploys \\\n  -H "Authorization: Bearer $OPERATOR_TOKEN" \\\n  -H "Content-Type: application/json" \\\n  -d '{"service":"${service}","environment":"${environment}","version":"'$GITHUB_SHA'"}'`;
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

function showIngestCallout(saved) {
  clearTimeout(verifyTimer);
  const callout = byId("ingest-callout");

  const closeBtn = element("button", "✕", "btn-icon");
  closeBtn.type = "button";
  closeBtn.setAttribute("aria-label", "Dismiss setup wizard");
  closeBtn.addEventListener("click", () => {
    clearTimeout(verifyTimer);
    callout.hidden = true;
  });

  const head = element("div", null, "callout-head");
  const headText = element("div");
  const title = element("h2");
  title.append(element("span", null, "dot amber"), `Setup ${saved.service} / ${saved.environment}`);
  headText.append(
    title,
    element(
      "p",
      "Complete the 3 steps below. This service will only appear under Connected & verified services once both checks pass.",
      "muted small mt-1",
    ),
  );
  head.append(headText, closeBtn);

  const keyValue = saved.ingest_key || "$AI_SRE_KEY";

  // Step 1: Secret key
  const step1 = element("div", null, "wizard-step");
  const s1Head = element("div", null, "wizard-step-head");
  s1Head.append(element("span", "1", "step-num"), element("strong", "Save your service ingest key"));
  step1.append(s1Head);
  if (saved.ingest_key) {
    const keyRow = element("div", null, "key-box");
    const keyCopy = element("button", "Copy key", "btn-copy");
    keyCopy.type = "button";
    keyCopy.addEventListener("click", () => copyText(saved.ingest_key, keyCopy));
    keyRow.append(element("code", `AI_SRE_KEY=${saved.ingest_key}`, "mono"), keyCopy);
    step1.append(element("p", "Shown once — copy it into your backend environment variables.", "muted small"), keyRow);
  } else {
    const rotateRow = element("div", null, "row-between");
    const rotateBtn = element("button", "Generate new key", "btn-ghost");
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
    rotateRow.append(
      element("p", "Key was shown when created. Rotate if you need a new one.", "muted small"),
      rotateBtn,
    );
    step1.append(rotateRow);
  }

  // Step 2: Copy coding-agent prompt for your backend stack
  const step2 = element("div", null, "wizard-step");
  const s2Head = element("div", null, "wizard-step-head");
  s2Head.append(element("span", "2", "step-num"), element("strong", "Give this prompt to your coding agent"));
  const s2Desc = element(
    "p",
    "Select your backend framework, copy the prompt into Cursor / Claude Code / Codex, and deploy your server.",
    "muted small",
  );

  const stackTabs = [
    {id: "fastapi", label: "FastAPI (Python)"},
    {id: "express", label: "Express (Node.js)"},
    {id: "nodejs", label: "Node.js (HTTP / Fastify)"},
    {id: "nextjs", label: "Next.js"},
  ];
  const tabsBar = element("div", null, "tabs");
  const promptSlot = element("div");
  const tabButtons = [];
  function selectStack(stack) {
    for (const b of tabButtons) b.classList.toggle("is-active", b.dataset.stack === stack.id);
    promptSlot.replaceChildren(
      codeBlock(`Coding Agent Prompt — ${stack.label}`, agentPrompt(stack.id, saved.service, saved.environment, keyValue)),
    );
  }
  for (const stack of stackTabs) {
    const btn = element("button", stack.label, "tab-btn");
    btn.type = "button";
    btn.dataset.stack = stack.id;
    btn.addEventListener("click", () => selectStack(stack));
    tabButtons.push(btn);
    tabsBar.append(btn);
  }
  selectStack(stackTabs[0]);
  step2.append(s2Head, s2Desc, tabsBar, promptSlot);

  // Step 3: Verification checklist after deploy
  const step3 = element("div", null, "wizard-step");
  const s3Head = element("div", null, "wizard-step-head");
  s3Head.append(element("span", "3", "step-num"), element("strong", "Verify after deploying your server"));
  const s3Desc = element(
    "p",
    "Once your coding agent finishes the setup and your server is deployed, click Verify connection below.",
    "muted small",
  );

  const healthRow = element("div", null, "verify-item");
  const healthLabel = element("span", `1. Service URL reachable (${saved.health_url || "not configured"})`);
  const healthState = element("span", "Checking…", "badge neutral");
  healthRow.append(healthLabel, healthState);

  const eventRow = element("div", null, "verify-item");
  const eventLabel = element("span", "2. Server handshake received (from deployed app)");
  const eventState = element("span", "Waiting for deploy…", "badge neutral");
  eventRow.append(eventLabel, eventState);

  const checklist = element("div", null, "verify-checklist");
  checklist.append(healthRow, eventRow);

  const actionsRow = element("div", null, "row-between");
  const recheckBtn = element("button", "Verify connection", "btn-primary");
  recheckBtn.type = "button";
  const doneLink = element("a", "Service verified — View Incidents →", "btn-primary");
  doneLink.href = "./";
  doneLink.hidden = true;
  actionsRow.append(recheckBtn, doneLink);

  step3.append(s3Head, s3Desc, checklist, actionsRow);

  const wizard = element("div", null, "wizard-steps");
  wizard.append(step1, step2, step3);

  callout.replaceChildren(head, wizard);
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

      healthRow.className = `verify-item ${healthOk ? "pass" : "fail"}`;
      healthState.className = `badge ${healthOk ? "" : "attention"}`;
      healthState.textContent = healthOk
        ? `Online · HTTP ${res.status_code}`
        : (res.status_code ? `HTTP ${res.status_code}` : "Unreachable");

      eventRow.className = `verify-item ${sdkOk ? "pass" : ""}`;
      eventState.className = `badge ${sdkOk ? "" : "warn"}`;
      eventState.textContent = sdkOk
        ? "Key & handshake verified"
        : "Waiting for handshake";

      if (healthOk && sdkOk) {
        title.replaceChildren(element("span", null, "dot"), `${saved.service} / ${saved.environment} is verified & live`);
        doneLink.hidden = false;
        recheckBtn.disabled = false;
        if (isAppsView) updateApps();
        return;
      }
    } catch {
      healthRow.className = "verify-item fail";
      healthState.className = "badge attention";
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
    target.append(element("p", msg, "muted"));
    return;
  }
  const summary = element("p", report.summary, "report-summary");
  const handoff = element("div", null, "callout");
  handoff.append(element("h3", "Next safe check"), element("p", report.handoff));
  target.append(badge(report.classification, report.classification === "resolved" ? "ok" : "warn"), summary);
  if (report.evidence_references?.length) {
    const refs = element("div", null, "citations");
    for (const source of report.evidence_references) {
      const link = element("a", `↗ ${label(source)}`, "citation");
      link.href = `#evidence-${source}`;
      link.addEventListener("click", () => {
        const el = byId(`evidence-${source}`);
        if (el) {
          el.classList.add("highlight");
          setTimeout(() => el.classList.remove("highlight"), 1800);
        }
      });
      refs.append(link);
    }
    target.append(refs);
  }
  target.append(handoff);
  if (report.reason) target.append(element("p", `Note: ${label(report.reason)}`, "muted small"));
}

function renderEvidence(findings) {
  const target = byId("evidence");
  target.replaceChildren();
  if (!findings) {
    target.append(element("p", "Evidence has not been collected yet.", "muted"));
    return;
  }
  const items = findings.evidence ?? [];
  if (!items.length) {
    target.append(element("p", "No evidence sources returned data.", "muted"));
  }
  for (const item of items) {
    const row = element("article", null, "observation");
    row.id = `evidence-${item.source}`;
    const heading = element("h3", label(item.source));
    heading.append(badge(item.status, item.status === "observed" ? "ok" : "warn"));
    if (item.http_status != null) {
      heading.append(badge(`HTTP ${item.http_status}`, item.http_status >= 500 ? "attention" : "ok"));
    }
    row.append(heading, element("p", item.query, "mono muted"), timeEl(item.observed_at));
    target.append(row);
  }
  if (findings.observations?.length || findings.gaps?.length) {
    const notes = element("details", null, "advanced-details");
    notes.append(element("summary", `Collection notes & gaps (${(findings.observations?.length ?? 0) + (findings.gaps?.length ?? 0)})`));
    const body = element("div", null, "stack mt-1");
    for (const text of [...(findings.observations ?? []), ...(findings.gaps ?? [])]) {
      body.append(element("p", text, "small muted"));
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
    badge(incident.status, incident.status === "open" ? "attention" : "ok"),
    badge(incident.stage, stageVariant(incident.stage)),
  );
  const cancelBtn = byId("cancel-incident");
  cancelBtn.hidden = !activeStages.has(incident.stage) || incident.stage === "cancelling";
  cancelBtn.dataset.incidentId = incident.incident_id;

  byId("metadata").replaceChildren(
    field("Acknowledged", timeEl(accepted?.occurred_at ?? incident.first_occurrence_at)),
    field("Status", badge(incident.status, incident.status === "open" ? "attention" : "ok")),
    field("Investigation", badge(incident.stage, stageVariant(incident.stage))),
    field("Grouped alerts", element("span", String(incident.occurrences))),
  );
  renderReport(incident.report, incident.stage);
  renderEvidence(incident.findings);
}

function appendEvents(events) {
  const list = byId("events");
  for (const event of events) {
    state.eventCount += 1;
    const item = element("li");
    item.append(
      element("strong", eventLabels[event.event_type] ?? label(event.event_type)),
      element("p", `#${event.seq} · ${label(event.actor)}`),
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
    const empty = element("li", null, "empty-state");
    empty.append(
      element("strong", state.apps.length ? "All systems quiet" : "No services connected yet"),
      element(
        "p",
        state.apps.length
          ? "Your registered services are being monitored. Incidents will appear here automatically."
          : "Add your backend URL to start catching database, API, timeout, and 5xx issues.",
        "small",
      ),
    );
    if (!state.apps.length) {
      const cta = element("a", "+ Add your first service", "btn-primary");
      cta.href = "?view=apps";
      empty.append(cta);
    }
    target.append(empty);
    return;
  }

  if (!filtered.length) {
    const empty = element("li", null, "empty-state");
    empty.append(
      element("strong", "No matching incidents"),
      element("p", "Try clearing your search or status filter.", "small"),
    );
    target.append(empty);
    return;
  }

  for (const incident of filtered) {
    const item = element("li");
    const link = element("a", null, "incident-row");
    link.href = `?incident=${encodeURIComponent(incident.incident_id)}`;

    const main = element("div", null, "incident-main");
    const dotClass = incident.status === "open" ? "dot red" : "dot";
    const info = element("div");
    const sub = element("div", null, "incident-sub");
    sub.append(
      element("span", `${incident.service} / ${incident.environment}`),
      element("span", "·"),
      timeEl(incident.created_at, true),
    );
    info.append(element("strong", incident.alertname), sub);
    main.append(element("span", null, dotClass), info);

    const badges = element("div", null, "row-badges");
    badges.append(
      badge(incident.status, incident.status === "open" ? "attention" : "ok"),
      badge(incident.stage, stageVariant(incident.stage)),
    );
    link.append(main, badges);
    item.append(link);
    target.append(item);
  }
}

async function verifyAllApps(apps) {
  const results = await Promise.all(
    apps.map(async (app) => {
      try {
        const verify = await read(`/v1/apps/${app.id}/verify`);
        return {app, verify};
      } catch {
        return {app, verify: {online: false, status_code: null, alerts_received: 0}};
      }
    }),
  );
  return results;
}

function renderServiceStatusList(verifiedApps, incidents) {
  const list = byId("service-status-list");
  const summary = byId("service-status-summary");
  list.replaceChildren();
  if (!verifiedApps.length) {
    summary.textContent = "No services connected";
    const empty = element("li", null, "empty-state");
    empty.append(
      element("strong", "No verified services yet"),
      element("p", "Connect and verify a backend service to see its live status here.", "small"),
    );
    const cta = element("a", "+ Connect service", "btn-primary");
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

    const row = element("li", null, "status-row");
    const main = element("div", null, "status-row-main");
    const dotClass = verify.online ? "dot" : (verify.status_code ? "dot amber" : "dot red");
    const info = element("div");
    info.append(
      element("strong", `${app.service} / ${app.environment}`),
      element("div", app.health_url || "No health URL configured", "mono muted"),
    );
    main.append(element("span", null, dotClass), info);

    const meta = element("div", null, "status-row-meta");
    meta.append(
      badge(
        verify.online ? `Online · HTTP ${verify.status_code}` : (verify.status_code ? `HTTP ${verify.status_code}` : "Unreachable"),
        verify.online ? "ok" : "attention",
      ),
      badge(isVerified ? "Verified" : "Setup incomplete", isVerified ? "ok" : "warn"),
      badge(`${openForApp} open`, openForApp > 0 ? "attention" : "neutral"),
    );
    if (!isVerified) {
      const setupBtn = element("button", "Complete setup", "btn-ghost");
      setupBtn.type = "button";
      setupBtn.addEventListener("click", () => showIngestCallout(app));
      meta.append(setupBtn);
    }
    row.append(main, meta);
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
  serviceSelect.replaceChildren(element("option", "All services"));
  serviceSelect.firstChild.value = "";
  for (const name of services) {
    const opt = element("option", name);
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
  const item = element("li", null, "app-card");
  const head = element("div", null, "app-card-head");
  const title = element("div", null, "app-card-title");
  const dot = element("span", null, verify.online ? "dot" : (verify.status_code ? "dot amber" : "dot red"));
  title.append(dot, element("strong", app.service), element("span", app.environment, "pill subtle mono"));

  const statusBadge = badge(
    verify.online ? `Online · HTTP ${verify.status_code}` : (verify.status_code ? `HTTP ${verify.status_code}` : "Unreachable"),
    verify.online ? "ok" : "attention",
  );
  const setupBadge = badge(isVerified ? "Verified" : "Unverified", isVerified ? "ok" : "warn");
  const setupBtn = element("button", isVerified ? "View snippets" : "Continue setup", isVerified ? "btn-ghost" : "btn-primary");
  setupBtn.type = "button";
  setupBtn.addEventListener("click", () => showIngestCallout(app));

  const actions = element("div", null, "header-actions");
  actions.append(statusBadge, setupBadge, setupBtn);
  head.append(title, actions);

  const endpoints = element("div", null, "app-endpoints");
  if (app.health_url) endpoints.append(element("span", `Health: ${app.health_url}`, "endpoint-tag mono"));
  if (app.prometheus_url) endpoints.append(element("span", `Prometheus: ${app.prometheus_url}`, "endpoint-tag mono"));
  if (app.loki_url) endpoints.append(element("span", `Loki: ${app.loki_url}`, "endpoint-tag mono"));
  endpoints.append(element("span", `Events received: ${verify.alerts_received ?? 0}`, "endpoint-tag"));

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
    const empty = element("li", null, "empty-state");
    empty.append(
      element("strong", "No verified services yet"),
      element("p", "A service appears here only after its health check passes and at least one test event is received.", "small"),
    );
    target.append(empty);
  }
  for (const entry of connected) {
    target.append(buildAppCard(entry, true));
  }

  const pendingPanel = byId("pending-apps-panel");
  const pendingList = byId("pending-apps-list");
  pendingList.replaceChildren();
  pendingPanel.hidden = pending.length === 0;
  byId("pending-apps-count").textContent = `${pending.length} unverified`;
  for (const entry of pending) {
    pendingList.append(buildAppCard(entry, false));
  }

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

/* Event wiring */
byId("feedback-close").addEventListener("click", hideFeedback);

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

for (const pill of document.querySelectorAll(".filter-pill")) {
  pill.addEventListener("click", () => {
    state.statusFilter = pill.dataset.status;
    for (const p of document.querySelectorAll(".filter-pill")) {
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
  feedback("That incident link is invalid. Return to Overview to pick a record.", true);
} else {
  byId("refresh-list").addEventListener("click", update);
  byId("refresh-apps").addEventListener("click", update);
  byId("refresh").addEventListener("click", update);
  byId("more").addEventListener("click", update);
  update();
}
