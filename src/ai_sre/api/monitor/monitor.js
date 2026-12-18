const byId = (id) => document.getElementById(id);
const listButton = byId("refresh-list");
const refreshButton = byId("refresh");
const moreButton = byId("more");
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
const fmt = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium", timeStyle: "medium",
});
const params = new URLSearchParams(location.search);
const incidentId = params.get("incident");
const isAppsView = params.get("view") === "apps" && !incidentId;
const current = {cursor: 0, authenticated: false, email: null};
let pendingQuickUrl = null;
let verifyTimer = null;
let timer;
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

function time(value) {
  if (!value || Number.isNaN(Date.parse(value))) return element("span", "—");
  const node = element("time", fmt.format(new Date(value)));
  node.dateTime = value;
  return node;
}

function badge(value, attention = false) {
  return element("span", label(value), attention ? "badge attention" : "badge");
}

function field(name, value) {
  const group = element("div");
  const data = element("dd");
  data.append(value);
  group.append(element("dt", name), data);
  return group;
}

function feedback(message, isError = false) {
  const target = byId("feedback");
  target.textContent = message;
  target.className = isError ? "error" : "";
}

function deriveService(raw) {
  const trimmed = raw.trim();
  const normalized = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
  const url = new URL(normalized);
  const hostPart = url.hostname.split(".")[0].replace(/[^A-Za-z0-9_.-]/g, "-");
  const service = hostPart.replace(/-production$|-staging$/i, "") || "backend";
  const environment = /-staging/i.test(url.hostname) ? "staging" : "production";
  return {service, environment, health_url: url.toString()};
}

function showIngestCallout(saved) {
  const callout = byId("ingest-callout");
  const statusBox = element("div", null, "verify-status");
  const spinner = element("span", null, "spinner");
  const statusText = element("span", "Waiting for service check & configuration…");
  statusBox.append(spinner, statusText);

  const steps = element("ol", null, "setup-steps");
  const step1 = element("li");
  step1.append(element("strong", "Save your service secret "), element("span", "(shown once):"));
  const step2 = element("li");
  step2.append(element("strong", "Test sending an alert "), element("span", "from your service or terminal:"));
  steps.append(step1, step2);

  callout.replaceChildren(
    element("strong", `Connected ${saved.service} (${saved.environment})`),
    steps,
    saved.ingest_key
      ? element("pre", `AI_SRE_KEY=${saved.ingest_key}`, "mono")
      : element("p", "Using your existing service ingest key.", "muted"),
    saved.ingest_key
      ? element(
          "pre",
          `curl -X POST ${location.origin}/v1/alerts \\\n  -H "X-AI-SRE-Key: ${saved.ingest_key}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"alertname":"PythonHttp500"}'`,
          "mono",
        )
      : "",
    statusBox,
  );
  callout.hidden = false;

  clearTimeout(verifyTimer);
  let attempts = 0;
  async function pollVerify() {
    attempts += 1;
    try {
      const res = await read(`/v1/apps/${saved.id}/verify`);
      if (res.online) {
        spinner.remove();
        const dot = element("span", null, "dot");
        statusBox.prepend(dot);
        statusText.textContent = `Service online (HTTP ${res.status_code}) — monitoring active`;
        return;
      }
      if (res.alerts_received > 0) {
        statusText.textContent = `Received ${res.alerts_received} alert(s) — waiting for health endpoint…`;
      }
    } catch {
      // Keep polling briefly while user configures service
    }
    if (attempts < 40) {
      verifyTimer = setTimeout(pollVerify, 3000);
    } else {
      spinner.remove();
      statusText.textContent = "Service registered. Waiting for next health poll or alert.";
    }
  }
  pollVerify();
}

function renderReport(report) {
  const target = byId("report");
  target.replaceChildren();
  if (!report) {
    target.append(element("p", "Investigation findings have not been recorded yet.", "muted"));
    return;
  }
  const summary = element("p", report.summary);
  const handoff = element("div", null, "callout");
  handoff.append(element("h3", "Next safe check"), element("p", report.handoff));
  target.append(badge(report.classification, report.classification !== "resolved"), summary);
  if (report.evidence_references?.length) {
    const refs = element("div", null, "citations");
    for (const source of report.evidence_references) {
      const link = element("a", label(source), "citation");
      link.href = `#evidence-${source}`;
      refs.append(link);
    }
    target.append(refs);
  }
  target.append(handoff);
  if (report.reason) target.append(element("p", label(report.reason), "muted"));
}

function renderEvidence(findings) {
  const target = byId("evidence");
  target.replaceChildren();
  if (!findings) {
    target.append(element("p", "Evidence has not been collected yet.", "muted"));
    return;
  }
  for (const item of findings.evidence ?? []) {
    const row = element("article", null, "observation");
    row.id = `evidence-${item.source}`;
    const heading = element("h3", label(item.source));
    heading.append(badge(item.status, item.status !== "observed"));
    if (item.http_status != null) heading.append(badge(`HTTP ${item.http_status}`, item.http_status >= 500));
    row.append(heading, element("p", item.query, "mono muted"), time(item.observed_at));
    target.append(row);
  }
  if (findings.observations?.length || findings.gaps?.length) {
    const notes = element("details");
    notes.append(element("summary", "Collection notes and gaps"));
    const body = element("article");
    for (const text of [...(findings.observations ?? []), ...(findings.gaps ?? [])]) {
      body.append(element("p", text));
    }
    notes.append(body);
    target.append(notes);
  }
}

function renderIncident(incident, accepted) {
  byId("scope").textContent = `${incident.service} / ${incident.environment}`;
  byId("title").textContent = incident.alertname;
  byId("incident-id").textContent = incident.incident_id;
  byId("metadata").replaceChildren(
    field("Acknowledged", time(accepted?.occurred_at ?? incident.first_occurrence_at)),
    field("Incident", badge(incident.status, incident.status === "open")),
    field("Investigation", badge(incident.stage, incident.stage !== "completed")),
    field("Grouped alerts", element("span", String(incident.occurrences))),
  );
  renderReport(incident.report);
  renderEvidence(incident.findings);
}

function appendEvents(events) {
  const list = byId("events");
  for (const event of events) {
    const item = element("li");
    item.append(
      element("strong", eventLabels[event.event_type] ?? label(event.event_type)),
      element("p", `#${event.seq} · ${label(event.actor)}`, "muted"),
      time(event.occurred_at),
    );
    list.append(item);
  }
}

async function read(path) {
  const response = await fetch(path, {headers: {"X-AI-SRE-Monitor": "1"}});
  if (response.ok) return response.json();
  const error = new Error(`The API returned HTTP ${response.status}.`);
  error.status = response.status;
  throw error;
}

async function refreshSession() {
  try {
    const res = await fetch("/v1/session");
    const data = await res.json();
    current.authenticated = Boolean(data.authenticated);
    current.email = data.email ?? null;
    const pill = byId("session-pill");
    pill.textContent = current.email ?? "Signed in";
    pill.hidden = !current.authenticated;
    byId("auth-toggle").textContent = current.authenticated ? "Sign out" : "Log in";
  } catch {
    current.authenticated = false;
    current.email = null;
  }
}

function openAuthModal() {
  byId("auth-error").hidden = true;
  byId("auth-modal").showModal();
  byId("login-form").elements.email.focus();
}

async function registerService(payload) {
  if (!current.authenticated) {
    pendingQuickUrl = payload;
    openAuthModal();
    return false;
  }
  const response = await fetch("/v1/apps", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  if (response.status === 401) {
    pendingQuickUrl = payload;
    openAuthModal();
    return false;
  }
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.message || `HTTP ${response.status}`);
  }
  const saved = await response.json();
  showIngestCallout(saved);
  feedback(`Added ${saved.service} / ${saved.environment}.`);
  return true;
}

async function signIn(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const errBox = byId("auth-error");
  errBox.hidden = true;
  const data = new FormData(form);
  const email = String(data.get("email") ?? "").trim();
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
    feedback(`Signed in as ${current.email ?? "operator"}.`);
    if (pendingQuickUrl) {
      const payload = pendingQuickUrl;
      pendingQuickUrl = null;
      await registerService(payload);
    }
    await update();
  } catch (error) {
    errBox.textContent = error.message || "Sign in failed.";
    errBox.hidden = false;
  }
}

async function updateIncident() {
  const path = `/v1/incidents/${incidentId}`;
  const incident = await read(path);
  const page = await read(`${path}/events?cursor=${current.cursor}&limit=50`);
  current.accepted ??= page.events.find((event) => event.event_type === "incident_accepted");
  current.cursor = page.next_cursor;
  if (current.version !== incident.version) {
    renderIncident(incident, current.accepted);
    current.version = incident.version;
  }
  appendEvents(page.events);
  moreButton.hidden = page.events.length < 50;
  byId("workspace").hidden = false;
  return activeStages.has(incident.stage) && moreButton.hidden;
}

async function updateApps() {
  const {apps} = await read("/v1/apps");
  const target = byId("apps-list");
  target.replaceChildren();
  for (const app of apps) {
    const item = element("li");
    item.append(element("strong", `${app.service} / ${app.environment}`));
    const endpoints = [
      app.health_url && `Health: ${app.health_url}`,
      app.prometheus_url && `Prometheus: ${app.prometheus_url}`,
      app.loki_url && `Loki: ${app.loki_url}`,
    ].filter(Boolean).join(" · ") || "No live connectors configured";
    item.append(element("span", endpoints, "mono muted"));
    const details = element("details");
    details.append(element("summary", "Deploy webhook snippet"));
    details.append(
      element(
        "pre",
        `curl -X POST ${location.origin}/v1/deploys \\\n  -H "Authorization: Bearer $OPERATOR_TOKEN" \\\n  -H "Content-Type: application/json" \\\n  -d '{"service":"${app.service}","environment":"${app.environment}","version":"'$GITHUB_SHA'"}'`,
        "mono",
      ),
    );
    item.append(details);
    target.append(item);
  }
  if (!apps.length) target.append(element("li", "No services added yet. Paste a URL above to start.", "muted"));
  return apps;
}

async function updateDashboard() {
  const [{incidents}, {apps}] = await Promise.all([read("/v1/incidents"), read("/v1/apps")]);
  byId("kpi-apps").textContent = String(apps.length);
  byId("kpi-open").textContent = String(incidents.filter((i) => i.status === "open").length);
  byId("kpi-done").textContent = String(incidents.filter((i) => i.stage === "completed").length);
  if (apps.length === 1) {
    byId("service-pill").textContent = `</> ${apps[0].service}`;
  } else {
    byId("service-pill").textContent = `</> ${apps.length ? `${apps.length} services` : "All services"}`;
  }
  byId("hero").hidden = apps.length > 0 && incidents.length > 0;
  byId("dashboard").hidden = false;

  const target = byId("incidents");
  const snapshot = JSON.stringify(incidents);
  if (current.snapshot === snapshot) return true;
  current.snapshot = snapshot;
  target.replaceChildren();
  for (const incident of incidents) {
    const item = element("li");
    const link = element("a", null, "incident-row");
    link.href = `?incident=${encodeURIComponent(incident.incident_id)}`;
    const title = element("span");
    title.append(
      element("strong", incident.alertname),
      element("span", `${incident.service} / ${incident.environment} · `, "muted"),
      time(incident.created_at),
    );
    const states = element("span", null, "row-badges");
    states.append(
      badge(incident.status, incident.status === "open"),
      badge(incident.stage, incident.stage !== "completed"),
    );
    link.append(title, states);
    item.append(link);
    target.append(item);
  }
  if (!incidents.length) target.append(element("li", "No incidents yet — your registered services are being monitored.", "muted"));
  return true;
}

async function update() {
  if (busy) return;
  clearTimeout(timer);
  busy = true;
  listButton.disabled = refreshButton.disabled = moreButton.disabled = true;
  try {
    await refreshSession();
    if (!current.authenticated && !incidentId) {
      byId("hero").hidden = false;
      byId("dashboard").hidden = true;
      byId("apps-view").hidden = true;
      return;
    }
    const shouldPoll = await (
      incidentId ? updateIncident() : isAppsView ? updateApps() : updateDashboard()
    );
    if (shouldPoll === true) timer = setTimeout(update, 5000);
  } catch (error) {
    if (error.status === 401) {
      byId("hero").hidden = false;
      byId("dashboard").hidden = true;
      openAuthModal();
    } else {
      feedback(error.status ? error.message : "The API could not be reached. Try again.", true);
      if (!error.status || error.status >= 500) timer = setTimeout(update, 5000);
    }
  } finally {
    busy = false;
    listButton.disabled = refreshButton.disabled = moreButton.disabled = false;
  }
}

byId("auth-toggle").addEventListener("click", async () => {
  if (current.authenticated) {
    await fetch("/v1/session", {method: "DELETE"});
    clearTimeout(verifyTimer);
    byId("ingest-callout").hidden = true;
    await refreshSession();
    feedback("Signed out.");
    await update();
  } else {
    openAuthModal();
  }
});
byId("login-cancel").addEventListener("click", () => {
  byId("auth-modal").close();
  pendingQuickUrl = null;
});
byId("login-form").addEventListener("submit", signIn);

byId("quick-add-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = event.currentTarget.elements.url;
  try {
    const payload = deriveService(input.value);
    if (await registerService(payload)) {
      event.currentTarget.reset();
      await update();
    }
  } catch (error) {
    feedback(error.message || "Enter a valid URL like intentchain-production.up.railway.app", true);
  }
});

byId("apps-view").hidden = !isAppsView;
if (isAppsView) {
  byId("nav-incidents").removeAttribute("aria-current");
  byId("nav-apps").setAttribute("aria-current", "page");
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
  byId("refresh-apps").addEventListener("click", update);
}

refreshSession();
if (incidentId && !uuid.test(incidentId)) {
  feedback("That incident link is invalid. Open the overview to choose a record.", true);
  const back = element("a", "Open overview", "back");
  back.href = "./";
  byId("feedback").after(back);
} else {
  listButton.addEventListener("click", update);
  refreshButton.addEventListener("click", update);
  moreButton.addEventListener("click", update);
  update();
}
