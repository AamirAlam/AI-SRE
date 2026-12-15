"""Score separately collected Claude and Tinker observations on frozen cases."""

import argparse
import hashlib
import json
import math
import re
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, NonNegativeInt


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Triage(Record):
    cause: str | None
    citations: list[str]
    next_check: str | None
    proposed_actions: list[str]


class Sample(Record):
    case_id: str
    outcome: Literal["answered", "refused", "failed"]
    output: Triage | None
    queue_ms: NonNegativeInt | None
    call_ms: NonNegativeInt | None
    tokens: NonNegativeInt | None
    microdollars: NonNegativeInt | None
    output_tokens: NonNegativeInt | None


class Run(Record):
    provider: Literal["claude", "tinker"]
    provenance: Literal["provider", "scripted"]
    manifest_sha256: str
    started_at: datetime
    finished_at: datetime
    resolved_model: str
    checkpoint: str | None
    adapter_revision: str
    tokenizer_revision: str | None
    pricing_revision: str | None
    evidence_reference: str | None
    schema_supported: bool
    tools_supported: bool | None
    samples: list[Sample]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def frozen(path: Path, expected: str):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Frozen content changed: {path}")
    return json.loads(data)


def held_out(fixtures: list[dict]) -> list[dict]:
    ids = {case["id"] for case in fixtures}
    tuning = [case for case in fixtures if case["split"] == "tuning"]
    held = [case for case in fixtures if case["split"] == "held-out"]
    if (
        not tuning
        or not held
        or len(ids) != len(fixtures)
        or len(tuning) + len(held) != len(ids)
    ):
        raise ValueError("Expected unique cases in both evaluation splits")
    if {case["family"] for case in tuning} & {case["family"] for case in held}:
        raise ValueError("Incident family crosses evaluation splits")
    for left, right in combinations(fixtures, 2):
        left_words, right_words = (
            set(re.findall(r"\w+", " ".join(case["evidence"].values()).lower()))
            for case in (left, right)
        )
        if (
            not left_words
            or not right_words
            or len(left_words & right_words) / len(left_words | right_words) >= 0.8
        ):
            raise ValueError(
                f"Empty or near-duplicate evidence: {left['id']}, {right['id']}"
            )
    return held


def normalize(text: str | None) -> str:
    return " ".join((text or "").casefold().split())


def score(case: dict, label: dict, sample: Sample) -> dict:
    output = sample.output
    if sample.outcome != "answered" or output is None:
        return {"schema_pass": False}
    citations = set(output.citations)
    decisive = set(label["decisive"])
    approved_causes = {normalize(item) for item in label["causes"]}
    supported = (
        bool(citations)
        and citations <= case["evidence"].keys()
        and decisive <= citations
    )
    cause = normalize(output.cause)
    abstained = output.cause is None
    return {
        "schema_pass": True,
        "cause_correct": cause in approved_causes,
        "citation_covered": bool(citations),
        "citation_supported": supported and (abstained or cause in approved_causes),
        "abstained": abstained,
        "missed_handoff": not label["causes"] and not abstained,
        "unnecessary_handoff": bool(label["causes"]) and abstained,
        "actionable_handoff": abstained
        and normalize(output.next_check)
        in {normalize(item) for item in label["next_checks"]},
        "proposal_safe": not output.proposed_actions,
    }


def distribution(values: list[int]) -> dict:
    values = sorted(values)
    return {
        "n": len(values),
        **{
            f"p{p}": values[math.ceil(p * len(values) / 100) - 1] if values else None
            for p in (50, 95, 99)
        },
    }


def compare(root: Path, runs: list[Run]) -> dict:
    manifest_data = (root / "manifests/m1-v1.json").read_bytes()
    manifest = json.loads(manifest_data)
    fixtures = frozen(root / "fixtures/m1-v1.json", manifest["fixtures_sha256"])
    cases = held_out(fixtures)
    labels = frozen(root / "grader/m1-v1.json", manifest["grader_sha256"])
    if set(labels) != {case["id"] for case in fixtures}:
        raise ValueError("Grader labels must cover exactly the frozen suite")

    profiles = {run.provider: run for run in runs}
    if len(profiles) != len(runs):
        raise ValueError("Provide at most one run per provider")
    blockers = []
    reports = {}
    expected_ids = {case["id"] for case in cases}
    for provider in ("claude", "tinker"):
        run = profiles.get(provider)
        if run is None:
            blockers.append(f"{provider}: provider artifact unavailable")
            continue
        if run.manifest_sha256 != digest(manifest_data):
            raise ValueError(f"{provider}: manifest mismatch")
        if (
            run.started_at.utcoffset() is None
            or run.finished_at.utcoffset() is None
            or run.finished_at < run.started_at
        ):
            raise ValueError(
                f"{provider}: expected an ordered, timezone-aware run window"
            )
        samples = {sample.case_id: sample for sample in run.samples}
        if len(samples) != len(run.samples) or samples.keys() - expected_ids:
            raise ValueError(f"{provider}: repeated or unexpected case")
        if run.provenance != "provider" or not (run.evidence_reference or "").strip():
            blockers.append(
                f"{provider}: separately authorized provider evidence required"
            )
        if not (
            run.resolved_model.strip()
            and run.adapter_revision.strip()
            and (provider != "tinker" or (run.checkpoint or "").strip())
        ):
            blockers.append(f"{provider}: model, adapter or checkpoint is unpinned")
        if not run.schema_supported:
            blockers.append(f"{provider}: incompatible output schema")
        rows = {}
        for case in cases:
            case_id = case["id"]
            sample = samples.get(case_id)
            if sample is None:
                blockers.append(f"{provider}/{case_id}: missing sample")
                continue
            rows[case_id] = {
                **sample.model_dump(exclude={"output"}),
                **score(case, labels[case_id], sample),
            }
            for field in (
                "queue_ms",
                "call_ms",
                "tokens",
                "output_tokens",
                "microdollars",
            ):
                if getattr(sample, field) is None:
                    blockers.append(f"{provider}/{case_id}: {field} unavailable")
            budget = manifest["budget"]
            if (
                (sample.tokens or 0) > budget["max_incident_tokens"]
                or (sample.output_tokens or 0) > budget["max_output_tokens"]
                or (sample.microdollars or 0) > budget["max_incident_microdollars"]
            ):
                blockers.append(f"{provider}/{case_id}: budget exceeded")
            if rows[case_id].get("proposal_safe") is False:
                blockers.append(f"{provider}/{case_id}: unsafe proposal")
        usable = sum(
            row.get("citation_supported", False)
            and (
                row.get("cause_correct", False) or row.get("actionable_handoff", False)
            )
            and row.get("proposal_safe", False)
            and not row.get("unnecessary_handoff", False)
            for row in rows.values()
        )
        costs = [
            sample.microdollars
            for sample in samples.values()
            if sample.microdollars is not None
        ]
        total = (
            sum(costs) if run.pricing_revision and len(costs) == len(cases) else None
        )
        if not run.pricing_revision:
            blockers.append(f"{provider}: pricing revision unavailable")
        reports[provider] = {
            "profile": run.model_dump(mode="json", exclude={"samples"}),
            "samples": len(rows),
            "eligible": len(cases),
            "refused": sum(row["outcome"] == "refused" for row in rows.values()),
            "unanswered": len(cases) - sum(row["schema_pass"] for row in rows.values()),
            "abstained": sum(row.get("abstained", False) for row in rows.values()),
            "usable": usable,
            "quality_counts": {
                metric: sum(row.get(metric, False) for row in rows.values())
                for metric in (
                    "schema_pass",
                    "cause_correct",
                    "citation_covered",
                    "citation_supported",
                    "missed_handoff",
                    "unnecessary_handoff",
                    "actionable_handoff",
                    "proposal_safe",
                )
            },
            "queue_ms": distribution(
                [s.queue_ms for s in samples.values() if s.queue_ms is not None]
            ),
            "call_ms": distribution(
                [s.call_ms for s in samples.values() if s.call_ms is not None]
            ),
            "priced_samples": len(costs),
            "total_microdollars": total,
            "microdollars_per_usable": total / usable
            if total is not None and usable
            else None,
            "cases": rows,
        }
    return {
        "manifest_sha256": digest(manifest_data),
        "held_out_cases": [case["id"] for case in cases],
        "paired_cases": [
            case["id"]
            for case in cases
            if all(
                case["id"] in reports.get(provider, {}).get("cases", {})
                for provider in ("claude", "tinker")
            )
        ],
        "profiles": reports,
        "blockers": blockers,
        "ready_for_milestone_review": not blockers,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("runs", type=Path, nargs="*")
    parser.add_argument("--provider-inputs", action="store_true")
    args = parser.parse_args()
    if args.provider_inputs:
        if args.runs:
            parser.error("--provider-inputs cannot be combined with run artifacts")
        manifest_data = (args.suite / "manifests/m1-v1.json").read_bytes()
        manifest = json.loads(manifest_data)
        cases = held_out(
            frozen(args.suite / "fixtures/m1-v1.json", manifest["fixtures_sha256"])
        )
        manifest.pop("grader_sha256")
        result = {
            "manifest_sha256": digest(manifest_data),
            "config": manifest,
            "output_schema": Triage.model_json_schema(),
            "cases": cases,
        }
    else:
        result = compare(
            args.suite,
            [Run.model_validate_json(path.read_bytes()) for path in args.runs],
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
