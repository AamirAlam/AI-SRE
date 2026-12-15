# Pilot evidence

The worker replays the fixed `pilot / checkout / staging` HTTP 500 fixture.
Source timestamps are relative to the replayed incident and collection time is
recorded separately. The replay includes a missing trace, a later healthy probe
and a rollout after the first failure. The incident status endpoint exposes the
saved findings under the existing operator scope. Out-of-scope collection
records a security event in the incident timeline.

Set `EVIDENCE_ARTIFACT_DIR` to a private, persistent worker volume before
collecting oversized evidence. The local default is `var/evidence` relative
to the worker. The directory must be restricted to the worker account.
The incident checkpoint stores the artifact ID, byte count, SHA-256 digest
and expiration. A worker operator with volume access can verify the stored
bytes against that digest before inspecting them. The API exposes only the
reference for oversized evidence.

Run `python -m ai_sre.storage.retention` daily in the worker environment with
the same database and artifact volume. It removes artifacts aged 30 days and
up to 100 finished incidents per invocation once the investigation and latest
alert occurrence are both 90 days old and the timeline has no newer events.
Incident deletion includes the timeline
and dependent records. Artifact references can outlive the bytes.
