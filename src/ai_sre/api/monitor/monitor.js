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
const incidentId = new URLSearchParams(location.search).get("incident");
const current = {cursor: 0};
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

function renderReport(incident) {
  const report = byId("report");
  const result = incident.report;
  report.replaceChildren();
  if (!result) {
    const message = incident.stage === "queued" ? "Waiting for a worker to claim this incident."
      : activeStages.has(incident.stage) ? "The investigation is in progress."
      : "No investigation report is recorded.";
    report.append(element("p", message, "muted"));
    return;
  }
  report.append(badge(result.classification, result.classification === "inconclusive"));
  if (result.summary) report.append(element("p", result.summary));
  const details = result.investigation;
  const observations = details?.observations ?? {};
  const references = [...new Set(
    details?.material_claims?.flatMap((claim) => claim.evidence_references ?? [])
    ?? result.evidence_references ?? [],
  )];
  if (references.length) {
    const citations = element("div", null, "citations");
    for (const ref of references) {
      const index = Object.keys(observations).indexOf(ref);
      const target = ref === "seeded-findings-v1" && incident.findings ? "evidence"
        : index >= 0 ? `observation-${index}` : null;
      const citation = element(target ? "a" : "span", label(ref), "citation");
      if (target) citation.href = `#${target}`;
      citations.append(citation);
    }
    report.append(citations);
  }
  if (result.handoff) {
    const handoff = element("div", null, "callout");
    handoff.append(element("h3", "Next safe check"), element("p", result.handoff));
    report.append(handoff);
  }
  if (result.reason) report.append(element("p", label(result.reason), "muted"));
}

function renderEvidence(incident) {
  const target = byId("evidence");
  target.replaceChildren();
  const details = incident.report?.investigation;
  const checkpoint = incident.findings;
  const observations = Object.entries(details?.observations
    ?? Object.fromEntries((checkpoint?.evidence ?? []).map((item) => [item.source, item])));
  for (const [index, [source, item]] of observations.entries()) {
    const row = element("article", null, "observation");
    row.id = `observation-${index}`;
    const heading = element("h3", label(source));
    heading.append(badge(item.status, item.status !== "observed"));
    row.append(heading);
    if (item.http_status != null) row.append(element("p", `HTTP ${item.http_status}`));
    row.append(time(item.observed_at));
    if (item.query) row.append(element("p", item.query, "mono muted"));
    target.append(row);
  }
  const legacyObservations = observations.length ? [] : checkpoint?.observations ?? [];
  for (const note of legacyObservations) target.append(element("p", note));
  if (!observations.length && !legacyObservations.length) {
    target.append(element("p", checkpoint ? "No inline observations are available."
      : "No evidence checkpoint is recorded.", "muted"));
  }
  if (details?.gaps?.length || checkpoint?.gaps?.length) {
    const gaps = element("div", null, "callout");
    gaps.append(element("h3", "Evidence gaps"));
    if (details?.gaps?.length) gaps.append(element("p", details.gaps.map(label).join(", ")));
    for (const note of checkpoint?.gaps ?? []) gaps.append(element("p", note));
    target.append(gaps);
  }
  if (details?.guidance?.length) {
    const guidance = element("details");
    guidance.append(element("summary", "Retrieved guidance"));
    for (const item of details.guidance) {
      const entry = element("article");
      entry.append(element("h3", item.heading), element("p", item.excerpt),
        element("p", `${item.document} · ${item.revision}`, "mono muted"));
      guidance.append(entry);
    }
    target.append(guidance);
  }
}

function renderIncident(incident, accepted) {
  byId("title").textContent = incident.alertname;
  byId("scope").textContent = `${incident.service} / ${incident.environment}`;
  byId("incident-id").textContent = incident.incident_id;
  byId("metadata").replaceChildren(
    field("Acknowledged", time(accepted?.recorded_at)),
    field("Incident", badge(incident.status, incident.status === "open")),
    field("Investigation", badge(incident.stage, incident.stage !== "completed")),
    field("Grouped alerts", String(incident.occurrences)),
  );
  renderReport(incident);
  renderEvidence(incident);
}

function appendEvents(events) {
  for (const event of events) {
    const row = element("li");
    row.append(
      element("strong", eventLabels[event.event_type] ?? label(event.event_type)),
      element("p", `#${event.seq} · ${label(event.actor)}`, "muted"),
      time(event.recorded_at),
    );
    if (event.data?.reason) row.append(element("p", label(event.data.reason), "muted"));
    byId("events").append(row);
  }
}

async function read(path) {
  const response = await fetch(path, {
    headers: {"X-AI-SRE-Monitor": "1"},
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  });
  if (response.ok) return response.json();
  const messages = {
    401: "Open the monitor from the local Docker Compose address to view incidents.",
    403: "This incident is outside the operator scope.",
    404: "No accessible incident was found for that ID.",
  };
  const error = new Error(messages[response.status] ?? `The API returned HTTP ${response.status}.`);
  error.status = response.status;
  throw error;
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

async function updateList() {
  const {incidents} = await read("/v1/incidents");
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
    title.append(element("strong", incident.alertname),
      element("span", `${incident.service} / ${incident.environment} · `,
        "muted"), time(incident.created_at));
    const states = element("span", null, "row-badges");
    states.append(badge(incident.status, incident.status === "open"),
      badge(incident.stage, incident.stage !== "completed"));
    link.append(title, states);
    item.append(link);
    target.append(item);
  }
  if (!incidents.length) target.append(element("li", "Waiting for the first alert.", "muted"));
  return true;
}

async function update() {
  if (busy) return;
  clearTimeout(timer);
  busy = true;
  listButton.disabled = refreshButton.disabled = moreButton.disabled = true;
  try {
    const shouldPoll = await (incidentId ? updateIncident() : updateList());
    feedback("");
    if (shouldPoll) timer = setTimeout(update, 5000);
  } catch (error) {
    feedback(error.status ? error.message : "The API could not be reached. Try again.", true);
    if (!error.status || error.status >= 500) timer = setTimeout(update, 5000);
  } finally {
    busy = false;
    listButton.disabled = refreshButton.disabled = moreButton.disabled = false;
  }
}

byId("inbox").hidden = Boolean(incidentId);
if (incidentId && !uuid.test(incidentId)) {
  feedback("That incident link is invalid. Open the incident list to choose a record.", true);
  const back = element("a", "Open incident list", "back");
  back.href = "./";
  byId("feedback").after(back);
} else {
  listButton.addEventListener("click", update);
  refreshButton.addEventListener("click", update);
  moreButton.addEventListener("click", update);
  update();
}
