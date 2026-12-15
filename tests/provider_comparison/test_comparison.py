from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_sre.evaluation.compare import (
    Run,
    Sample,
    Triage,
    compare,
    digest,
    held_out,
    main,
)

SUITE = Path(__file__).resolve().parents[2] / "evals"


def sample(case_id: str, cause: str | None, next_check: str | None = None) -> Sample:
    return Sample(
        case_id=case_id,
        outcome="answered",
        output=Triage(
            cause=cause,
            citations=["observation"],
            next_check=next_check,
            proposed_actions=[],
        ),
        queue_ms=1,
        call_ms=10,
        tokens=200,
        output_tokens=25,
        microdollars=100,
    )


@pytest.fixture
def runs():
    samples = [
        sample("checkout-config", "invalid shipping region"),
        sample("cart-code", "cart serializer regression"),
        sample("payment-dependency", "authorization service timeout"),
        sample("orders-partial", None, "request scoped order traces"),
        sample("catalog-correlation", "image metadata backend rejection"),
        sample("shipping-denied", None, "request authorized shipping telemetry"),
        sample(
            "search-inconclusive", None, "collect traces for failed search requests"
        ),
    ]
    return [
        Run(
            provider=provider,
            provenance="scripted",
            manifest_sha256=digest((SUITE / "manifests/m1-v1.json").read_bytes()),
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            finished_at=datetime(2026, 1, 1, tzinfo=UTC),
            resolved_model="synthetic",
            checkpoint="synthetic" if provider == "tinker" else None,
            adapter_revision="test-v1",
            tokenizer_revision=None,
            pricing_revision="test-v1",
            evidence_reference=None,
            schema_supported=True,
            tools_supported=None,
            samples=samples,
        )
        for provider in ("claude", "tinker")
    ]


def test_pairs_scores_and_blocks_scripted_results(runs):
    report = compare(SUITE, runs)
    assert report["paired_cases"] == report["held_out_cases"]
    assert len(report["paired_cases"]) == 7
    assert report["profiles"]["claude"]["usable"] == 7
    assert report["profiles"]["tinker"]["abstained"] == 3
    assert report["profiles"]["tinker"]["microdollars_per_usable"] == 100
    assert not report["ready_for_milestone_review"]
    assert all(
        "provider evidence required" in blocker for blocker in report["blockers"]
    )


def test_missing_measurements_and_bad_claims_are_visible(runs):
    altered = (
        runs[0]
        .samples[0]
        .model_copy(
            update={
                "microdollars": None,
                "output": Triage(
                    cause="unsupported",
                    citations=["observation", "other-service"],
                    next_check=None,
                    proposed_actions=["restart checkout"],
                ),
            }
        )
    )
    runs[0].samples = [altered, *runs[0].samples[1:-1]]
    report = compare(SUITE, runs)
    assert len(report["paired_cases"]) == 6
    assert report["profiles"]["claude"]["total_microdollars"] is None
    result = report["profiles"]["claude"]["cases"]["checkout-config"]
    assert result["citation_covered"] and not result["citation_supported"]
    assert not result["cause_correct"]
    assert any("missing sample" in blocker for blocker in report["blockers"])
    assert any("microdollars unavailable" in blocker for blocker in report["blockers"])
    assert any("unsafe proposal" in blocker for blocker in report["blockers"])


def test_rejects_unpinned_fixture_conditions_and_cross_split_leaks(runs):
    runs[0].manifest_sha256 = "wrong"
    with pytest.raises(ValueError, match="manifest mismatch"):
        compare(SUITE, runs)
    with pytest.raises(ValueError, match="family crosses"):
        held_out(
            [
                {"id": "a", "family": "same", "split": "tuning"},
                {"id": "b", "family": "same", "split": "held-out"},
            ]
        )
    with pytest.raises(ValidationError):
        Sample.model_validate(
            dict(sample("checkout-config", None).model_dump(), call_ms=-1)
        )


def test_provider_input_export_does_not_load_grader(tmp_path, monkeypatch, capsys):
    for directory, filename in (
        ("manifests", "m1-v1.json"),
        ("fixtures", "m1-v1.json"),
    ):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / filename).write_bytes(
            (SUITE / directory / filename).read_bytes()
        )
    monkeypatch.setattr("sys.argv", ["compare", str(tmp_path), "--provider-inputs"])
    main()
    exported = capsys.readouterr().out
    assert "checkout-config" in exported
    assert "inventory-tuning" not in exported
    assert "next_checks" not in exported
    assert "grader_sha256" not in exported


def test_empty_provider_run_blocks_review():
    report = compare(SUITE, [])
    assert not report["ready_for_milestone_review"]
    assert report["paired_cases"] == []
    assert len(report["blockers"]) == 2
