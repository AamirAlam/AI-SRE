const $ = id => document.getElementById(id);
const escape = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
let config, selected, busy = false;
const runs = new Map();
const terminal = new Set(["completed", "failed", "cancelled"]);

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`);
  }
  return response.json();
}
function seconds(run, type) {
  const start = run.events.find(e => e.event_type === "incident_accepted");
  const end = run.events.find(e => e.event_type === type);
  return start && end ? (Date.parse(end.recorded_at) - Date.parse(start.recorded_at)) / 1000 : null;
}
function render() {
  const finished = [...runs.values()].filter(r => r.evaluation);
  $("completed").textContent = finished.length;
  $("passed").textContent = finished.length ? `${finished.filter(r => r.evaluation.passed).length} / ${finished.length}` : "—";
  const times = finished.map(r => seconds(r, "investigation_completed")).filter(t => t !== null).sort((a,b) => a-b);
  const middle = Math.floor(times.length / 2);
  $("duration").textContent = times.length ? `${((times[middle] + times[Math.floor((times.length-1)/2)]) / 2).toFixed(1)}s` : "—";
  if (runs.size) $("runs").innerHTML = [...runs.entries()].reverse().map(([id, run]) => `<button class="run" data-run="${escape(id)}" aria-current="${selected === id}">${escape(config.cases[run.case].title)}<small>${escape(id.slice(0,8))} · ${escape(run.incident.stage)}${run.evaluation ? ` · ${run.evaluation.passed ? "checks passed" : "check failed"}` : ""}</small></button>`).join("");
  const run = runs.get(selected);
  if (!run) return;
  const incident = run.incident, report = incident.report, details = report?.investigation;
  const evaluation = run.evaluation;
  $("result").className = "panel-body";
  $("result").innerHTML = `
    <div class="report-meta"><span class="badge ${evaluation ? evaluation.passed ? "" : "red" : "amber"}">${escape(incident.stage)}</span><span>checkout / staging</span><span>${escape(incident.incident_id.slice(0,8))}</span></div>
    <h2 class="report-title">${escape(report?.summary || "AI SRE is investigating this incident…")}</h2>
    ${report ? `<p style="font-size:13px">${escape(report.handoff)}</p><div class="split"><div><h3>Model proposal</h3><p>${escape(details?.draft?.candidate ?? "No valid proposal returned")}</p><small>${escape(report.adapter)}</small></div><div><h3>System conclusion</h3><p>${escape(report.classification)} · ${escape(report.reason)}</p><small>Critic: ${escape(details?.critic)}</small></div></div>` : `<p class="muted" style="font-size:13px">Queued work can take a few seconds. Provider calls use the existing time and spend limits.</p>`}
    ${evaluation?.model_avoided_contradicted_rollout === false ? `<div class="notice amber">The model proposed rollout despite earlier failures. The final system report caught the conflict. A passing system check does not mean the model proposal was correct.</div>` : ""}
    ${details ? `<h3 class="subhead">Captured evidence</h3><div class="table-wrap"><table><thead><tr><th>Source</th><th>Observation</th><th>Time (UTC)</th></tr></thead><tbody>${Object.values(details.observations).map(o => `<tr><td>${escape(o.source)}</td><td>${escape(o.status)}${o.http_status ? ` · HTTP ${o.http_status}` : ""}</td><td>${escape(new Date(o.observed_at).toISOString().slice(11,19))}</td></tr>`).join("") || `<tr><td colspan="3">No authorized observations available</td></tr>`}</tbody></table></div><p class="footer">Gaps: ${escape(details.gaps.join(", "))}</p>` : ""}
    ${evaluation ? `<h3 class="subhead">Expected-behavior checks</h3><ul class="checks">${Object.entries(evaluation.checks).map(([name, ok]) => `<li><span class="${ok ? "pass" : "fail"}">${ok ? "✓ Pass" : "✕ Fail"}</span> &nbsp; ${escape(name)}</li>`).join("")}</ul>` : ""}
    <details><summary>Expected outcome (not sent to the model)</summary><p class="footer">${escape(config.cases[run.case].expected)}</p></details>
    <details><summary>Incident timeline${report ? ` · ${seconds(run,"investigation_completed")?.toFixed(2) ?? "—"}s total · ${seconds(run,"lease_claimed")?.toFixed(2) ?? "—"}s in queue` : ""}</summary><ol class="timeline">${run.events.map(e => `<li>${escape(new Date(e.recorded_at).toISOString().slice(11,19))} &nbsp; ${escape(e.event_type.replaceAll("_", " "))}</li>`).join("")}</ol></details>
    <details><summary>Full report and evaluation JSON</summary><pre>${escape(JSON.stringify(run,null,2))}</pre></details>`;
}
function setBusy(value) {
  busy = value;
  for (const id of ["generate", "run-all", "scenario"]) $(id).disabled = value;
  $("generate").textContent = value ? "Running investigation…" : "Generate incident";
}
async function generate(caseId) {
  const accepted = await api("/demo/runs", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({case:caseId})});
  selected = accepted.incident_id;
  const deadline = Date.now() + 210000;
  while (Date.now() < deadline) {
    const run = await api(`/demo/runs/${accepted.incident_id}`);
    runs.set(accepted.incident_id, run);
    render();
    if (terminal.has(run.incident.stage)) return;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  throw new Error("Investigation is still running. Check the worker logs and reopen the incident below.");
}
async function execute(all) {
  if (busy) return;
  setBusy(true);
  $("error").textContent = "";
  try {
    for (const caseId of all ? Object.keys(config.cases) : [$("scenario").value]) await generate(caseId);
  } catch (error) {
    $("error").textContent = error.message;
  } finally { setBusy(false); }
}
$("generate").addEventListener("click", () => execute(false));
$("run-all").addEventListener("click", () => execute(true));
$("scenario").addEventListener("change", () => { $("description").textContent = config.cases[$("scenario").value].description; });
$("runs").addEventListener("click", async event => {
  const id = event.target.closest("[data-run]")?.dataset.run;
  if (!id) return;
  selected = id;
  render();
  try { runs.set(id, await api(`/demo/runs/${id}`)); render(); }
  catch (error) { $("error").textContent = error.message; }
});
async function init() {
  try {
    config = await api("/demo/config");
    $("provider").textContent = `Connected · ${config.provider.model}`;
    $("mode").textContent = config.provider.model === "scripted" ? "Scripted mode · deterministic plumbing check · no model spend. Set MODEL_PROVIDER in .env to evaluate a real model." : `Live ${config.provider.adapter} · model calls incur configured provider charges.`;
    $("scenario").innerHTML = Object.entries(config.cases).map(([id,c]) => `<option value="${escape(id)}">${escape(c.title)}</option>`).join("");
    $("scenario").dispatchEvent(new Event("change"));
    setBusy(false);
  } catch (error) { $("error").textContent = `Cannot connect to AI SRE: ${error.message} Reload to retry.`; }
}
init();
