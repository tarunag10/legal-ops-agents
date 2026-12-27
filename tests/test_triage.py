"""Tests for classification, priority, routing and the intake report."""

from __future__ import annotations

from datetime import datetime

from legal_ops_agents import DISCLAIMER
from legal_ops_agents.triage import (
    TriageError,
    assess_priority,
    assign_owner,
    classify,
    render_markdown,
    triage_request,
)

MONDAY = "2026-01-05T10:00:00Z"


def expect_error(code, func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except TriageError as exc:
        assert exc.code == code, exc.to_dict()
        return exc
    raise AssertionError(f"expected TriageError({code})")


def test_classify_contract_review():
    result = classify(
        "Please review the NDA and redline the clause in the agreement before renewal."
    )
    assert result["id"] == "contract_review"
    assert result["confidence"] == "high"
    assert "nda" in result["matched_terms"]
    assert "redline" in result["matched_terms"]


def test_classify_privacy_request():
    result = classify("Customer submitted a DSAR asking for erasure of their personal data.")
    assert result["id"] == "privacy_request"
    assert result["matched_terms"] == ["dsar", "erasure", "personal data"]


def test_classify_single_keyword_is_low_confidence():
    result = classify("We need the policy updated.")
    assert result["id"] == "regulatory_compliance"
    assert result["confidence"] == "low"
    assert result["score"] == 1


def test_classify_falls_back_to_general():
    result = classify("Can you help with something?")
    assert result["id"] == "general"
    assert result["confidence"] == "low"
    assert result["score"] == 0
    assert result["matched_terms"] == []


def test_keywords_use_word_boundaries():
    # "contract" must not match inside "contractor".
    assert classify("Hire a contractor")["id"] == "general"


def test_priority_urgent_terms():
    result = assess_priority("This is urgent, the court date is today.", "general")
    assert result["level"] == "P1"
    assert result["sla_hours"] == 4
    assert any("P1 trigger" in reason for reason in result["reasons"])


def test_priority_category_floor():
    result = assess_priority("Please send the DSAR pack.", "privacy_request")
    assert result["level"] == "P2"
    assert any("category floor" in reason for reason in result["reasons"])


def test_priority_floor_does_not_downgrade_p1():
    result = assess_priority("Urgent DSAR today", "privacy_request")
    assert result["level"] == "P1"


def test_priority_low_terms_and_general_default():
    assert assess_priority("FYI, no rush on this.", "contract_review")["level"] == "P4"
    general = assess_priority("Just a question.", "general")
    assert general["level"] == "P4"
    assert general["reasons"][0] == "default for category: general"
    assert assess_priority("Please look at this agreement.", "contract_review")["level"] == "P3"


def test_owner_assignment():
    assert assign_owner("privacy_request") == {
        "team": "privacy-team",
        "queue": "legal-ops/privacy",
    }
    assert assign_owner("general")["team"] == "legal-ops"


def test_triage_report_is_structured_and_safe():
    report = triage_request(
        "Urgent: customer sent a DSAR for erasure of personal data. Respond by tomorrow.",
        MONDAY,
        requester="support@example.test",
        matter_ref="M-100",
    )
    assert report["ok"] is True
    assert report["category"]["id"] == "privacy_request"
    assert report["priority"]["level"] == "P1"
    assert report["owner"] == {"team": "privacy-team", "queue": "legal-ops/privacy"}
    assert report["matter_ref"] == "M-100"
    assert report["requester"] == "support@example.test"
    assert report["sla"]["hours"] == 4
    assert report["sla"]["received_at"] == "2026-01-05T10:00:00+00:00"
    assert report["sla"]["due_at"] == "2026-01-05T14:00:00+00:00"
    assert report["sla"]["business_calendar"]["open"] == "09:00"
    assert report["prompts"]["triage"] == "prompts/triage.md"
    assert report["disclaimer"] == DISCLAIMER
    assert len(report["next_steps"]) >= 3
    assert report["request_id"].startswith("req-")
    assert len(report["request_id"]) == 16


def test_triage_request_id_is_content_based_and_stable():
    first = triage_request("Review the NDA", MONDAY)
    second = triage_request("Review the NDA", "2026-01-06T09:00:00Z")
    assert first["request_id"] == second["request_id"]
    assert first["sla"]["due_at"] != second["sla"]["due_at"]


def test_triage_defaults_received_at_to_now():
    report = triage_request("Review the NDA")
    assert isinstance(report["sla"]["due_at"], str)
    assert datetime.fromisoformat(report["sla"]["due_at"]).tzinfo is not None


def test_triage_weekend_sla():
    report = triage_request("DSAR from a customer", "2026-01-09T16:00:00Z")  # Friday
    assert report["priority"]["level"] == "P2"
    assert report["sla"]["due_at"] == "2026-01-14T16:00:00+00:00"  # Fri 1h + Mon 8h + Tue 8h + Wed 7h


def test_triage_validation_errors():
    expect_error("empty_request", triage_request, "   \n ", MONDAY)
    exc = expect_error("invalid_datetime", triage_request, "Review the NDA", "yesterday")
    assert "ISO-8601" in exc.message
    expect_error("invalid_request", triage_request, None, MONDAY)
    expect_error("request_too_long", triage_request, "x" * 100_001, MONDAY)


def test_render_markdown_contains_core_fields():
    report = triage_request("Review the NDA and clause in the agreement", MONDAY, matter_ref="M-1")
    markdown = render_markdown(report)
    assert markdown.startswith("# Intake triage: req-")
    assert "**Category:** Contract review" in markdown
    assert "**Priority:** P3" in markdown
    assert "**Owner:** contracts-team" in markdown
    assert "**Matter:** M-1" in markdown
    assert "## Matched terms" in markdown
    assert DISCLAIMER in markdown


def test_report_summary_is_single_line_and_bounded():
    text = "Review the NDA.\n\n  " + "word " * 100
    report = triage_request(text, MONDAY)
    assert "\n" not in report["summary"]
    assert len(report["summary"]) <= 160
