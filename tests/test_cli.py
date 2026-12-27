"""Tests for the CLI."""

from __future__ import annotations

import json

from legal_ops_agents.cli import main

MONDAY = "2026-01-05T10:00:00Z"


def test_cli_triage_json(capsys):
    rc = main(
        [
            "triage",
            "--text",
            "Urgent: customer sent a DSAR for erasure of personal data.",
            "--received-at",
            MONDAY,
            "--matter-ref",
            "M-7",
        ]
    )
    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True
    assert report["category"]["id"] == "privacy_request"
    assert report["priority"]["level"] == "P1"
    assert report["sla"]["due_at"] == "2026-01-05T14:00:00+00:00"
    assert report["matter_ref"] == "M-7"


def test_cli_triage_file_and_markdown(capsys, tmp_path):
    source = tmp_path / "request.txt"
    source.write_text("Please review the NDA and redline the clause in the agreement.", encoding="utf-8")
    rc = main(["triage", "--file", str(source), "--received-at", MONDAY, "--format", "markdown"])
    assert rc == 0
    output = capsys.readouterr().out
    assert output.startswith("# Intake triage: req-")
    assert "**Category:** Contract review" in output


def test_cli_triage_out_file(capsys, tmp_path):
    out = tmp_path / "report.json"
    rc = main(
        [
            "triage",
            "--text",
            "Review the NDA",
            "--received-at",
            MONDAY,
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    assert capsys.readouterr().out == ""
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["category"]["id"] == "contract_review"


def test_cli_triage_errors(capsys, tmp_path):
    assert main(["triage", "--text", "   ", "--received-at", MONDAY]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "empty_request"

    assert main(["triage", "--text", "Review the NDA", "--received-at", "yesterday"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_datetime"

    assert main(["triage", "--file", str(tmp_path / "missing.txt")]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "read_error"


def test_cli_triage_requires_one_source(capsys):
    try:
        main(["triage"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("argparse should require --text or --file")


def test_cli_sla(capsys):
    assert main(["sla", "--received-at", "2026-01-09T16:00:00Z", "--hours", "4"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["due_at"] == "2026-01-12T12:00:00+00:00"
    assert payload["business_calendar"]["workdays"] == ["Mon", "Tue", "Wed", "Thu", "Fri"]

    assert main(["sla", "--received-at", "bad", "--hours", "4"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_datetime"

    assert main(["sla", "--received-at", "2026-01-05T10:00:00Z", "--hours", "0"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_hours"


def test_cli_prompts(capsys):
    assert main(["prompts", "list"]) == 0
    assert json.loads(capsys.readouterr().out)["prompts"] == ["escalation", "report", "triage"]

    assert main(["prompts", "show", "triage"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "Not legal advice; human review required." in payload["text"]

    assert main(["prompts", "show", "missing"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unknown_prompt"


def test_cli_version(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("--version should exit")
    assert "legal-ops-agents 0.1.0" in capsys.readouterr().out
