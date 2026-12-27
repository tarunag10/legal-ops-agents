# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-27

### Added

- Deterministic intake triage: keyword category scoring with matched terms/confidence, P1-P4 priority with reasons, owner/queue routing.
- Business-hours SLA clock (`compute_due_at`) skipping weekends with configurable calendar.
- Structured JSON report and Markdown ticket note with next steps and not-legal-advice disclaimer.
- Reference prompt templates (`triage`, `report`, `escalation`) loadable and renderable with `{{variables}}`.
- CLI: `triage`, `sla`, `prompts list|show`.

### Documentation

- Rewrote README with overview, install, usage, safety model, scope, and
  "not legal advice" notice.
- Added SAFETY.md, ROADMAP.md, CONTRIBUTING.md, SECURITY.md,
  CODE_OF_CONDUCT.md, AGENTS.md.
- Added issue templates, PR template, Dependabot config, and CI
  (Python 3.10-3.13 with ruff, pytest, and evals).

### Tests

- `pytest` suite covering happy paths, invalid input, and safety behaviour.
- Deterministic eval cases under `evals/` with a runner (no network, no LLM).
