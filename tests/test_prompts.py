"""Tests for reference prompt templates."""

from __future__ import annotations

from legal_ops_agents.prompts import (
    PromptError,
    list_prompts,
    load_prompt,
    render_prompt,
)


def test_list_prompts():
    assert list_prompts() == ["escalation", "report", "triage"]


def test_load_each_prompt():
    for name in list_prompts():
        text = load_prompt(name)
        assert len(text) > 100
        assert "human" in text.lower()


def test_render_triage_prompt():
    rendered = render_prompt(
        "triage",
        {
            "category": "contract_review",
            "priority": "P2",
            "owner": "contracts-team",
            "sla_due_at": "2026-01-06T10:00:00+00:00",
            "request_text": "Review the NDA.",
        },
    )
    assert "Category: contract_review" in rendered
    assert "Review the NDA." in rendered
    assert "{{" not in rendered
    assert "Not legal advice; human review required." in rendered


def test_missing_and_unused_variables():
    try:
        render_prompt("escalation", {"priority": "P1"})
    except PromptError as exc:
        assert exc.code == "variable_mismatch"
        assert any("missing:" in detail for detail in exc.details)
    else:
        raise AssertionError("missing vars should raise")

    try:
        render_prompt(
            "report",
            {
                "matter_ref": "M-1",
                "category": "employment",
                "priority": "P2",
                "sla_due_at": "soon",
                "owner": "employment-team",
                "reviewer_notes": "ok",
                "extra": "unused",
            },
        )
    except PromptError as exc:
        assert any("unused: extra" in detail for detail in exc.details)
    else:
        raise AssertionError("unused vars should raise")


def test_unknown_and_invalid_names():
    try:
        load_prompt("nope")
    except PromptError as exc:
        assert exc.code == "unknown_prompt"
        assert "available:" in exc.details[0]
    else:
        raise AssertionError("unknown prompt should raise")

    for name in ("../triage", "triage.md", "", "Triage"):
        try:
            load_prompt(name)
        except PromptError as exc:
            assert exc.code == "invalid_name"
        else:
            raise AssertionError(f"{name!r} should raise")
