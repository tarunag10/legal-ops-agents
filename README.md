# legal-ops-agents

[![CI](https://github.com/tarunag10/legal-ops-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/tarunag10/legal-ops-agents/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Reference workflows for legal operations agents, issue triage, document review,
and reporting.

A small, dependency-free starter kit in Python 3.10+: deterministic intake
triage (category, explainable priority, owner), a business-hours SLA clock, a
structured JSON/Markdown report, and reference prompt templates for the agent
layer. Runs locally; no network, no LLM, no runtime dependencies.

## What this is

- **Intake triage** - `triage_request` classifies a request by keyword rules
  with matched terms and confidence, assigns a P1-P4 priority with reasons,
  routes to an owner/queue, and computes a business-hours SLA deadline.
- **SLA clock** - `compute_due_at` adds business hours (Mon-Fri 09:00-17:00,
  in the received timezone), skipping weekends. Deterministic and well tested.
- **Reports** - JSON for tooling, Markdown for a ticket note, both with next
  steps and a "not legal advice" disclaimer.
- **Reference prompts** - `prompts/triage.md`, `prompts/report.md`,
  `prompts/escalation.md` for the LLM-facing layer, loadable and renderable
  with `{{variables}}`.

## What this is not

- No LLM calls, no summarisation model, no embeddings. Classification is
  deterministic keyword scoring; the prompt templates are examples for a
  separate agent step.
- Not a case management system, ticketing integration, or calendar service.
- Not legal advice and not a deadline calculator for statutory time limits.
  Priority rules and SLAs are illustrative routing defaults.
- Public holidays and non-Monday-to-Friday working weeks are not modelled.

## Install

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Or with uv:

```bash
uv venv
uv pip install -e ".[dev]"
```

Without installing: `PYTHONPATH=src python3 -m legal_ops_agents --help`.

## Usage

### Triage a request

```bash
legal-ops-agents triage \
  --text "Urgent: customer sent a DSAR for erasure of personal data. Respond by tomorrow." \
  --received-at 2026-01-05T10:00:00Z --requester support@example.test --matter-ref M-100
```

```json
{
  "ok": true,
  "request_id": "req-a29daa68047c",
  "summary": "Urgent: customer sent a DSAR for erasure of personal data. Respond by tomorrow.",
  "requester": "support@example.test",
  "matter_ref": "M-100",
  "category": {
    "id": "privacy_request",
    "label": "Privacy / data subject request",
    "confidence": "high",
    "score": 3,
    "matched_terms": ["dsar", "erasure", "personal data"],
    "runner_up_score": 0
  },
  "priority": {
    "level": "P1",
    "label": "Urgent (same business day)",
    "sla_hours": 4,
    "reasons": ["P1 trigger: tomorrow", "P1 trigger: urgent"]
  },
  "owner": {"team": "privacy-team", "queue": "legal-ops/privacy"},
  "sla": {
    "hours": 4,
    "received_at": "2026-01-05T10:00:00+00:00",
    "due_at": "2026-01-05T14:00:00+00:00",
    "business_calendar": {
      "open": "09:00", "close": "17:00",
      "workdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
      "timezone": "UTC", "public_holidays": "not modelled"
    }
  },
  "next_steps": [
    "Confirm requester identity and the correct intake channel",
    "Record the received date for the response clock",
    "Search the relevant systems and confirm the scope of personal data",
    "Prepare a draft response for human review"
  ],
  "prompts": {"triage": "prompts/triage.md", "report": "prompts/report.md", "escalation": "prompts/escalation.md"},
  "disclaimer": "Intake triage output is a workflow example, not legal advice. SLA due times are planning aids (business hours, no public holidays) and must be checked by a qualified human reviewer."
}
```

Use `--file request.txt` instead of `--text`, `--format markdown` for a ticket
note, and `--out report.md` to write a file. `--received-at` defaults to now
(UTC); pass it explicitly for reproducible reports.

### Markdown report

```bash
legal-ops-agents triage --file request.txt --received-at 2026-01-05T10:00:00Z --format markdown
```

```markdown
# Intake triage: req-bd711ce1cd13

- **Category:** Contract review (`contract_review`, confidence: high)
- **Priority:** P1 - Urgent (same business day)
- **Owner:** contracts-team (`legal-ops/contracts`)
- **Received:** 2026-01-05T10:00:00+00:00
- **SLA due:** 2026-01-05T14:00:00+00:00 (4 business hours)
...
```

### SLA clock

```bash
legal-ops-agents sla --received-at 2026-01-09T16:00:00Z --hours 4
# ok: true, due_at: 2026-01-12T12:00:00+00:00  (Friday 16:00 -> Monday 12:00)
```

Business hours are counted in the timezone of `--received-at` (a trailing `Z`
is UTC); naive timestamps are treated as UTC. Public holidays are not modelled.

### Reference prompts

```bash
legal-ops-agents prompts list
# {"ok": true, "prompts": ["escalation", "report", "triage"]}

legal-ops-agents prompts show triage
```

In Python: `render_prompt("triage", {...})` fills `{{category}}`,
`{{priority}}`, `{{owner}}`, `{{sla_due_at}}`, `{{request_text}}` and raises a
clear error for missing or unused variables.

### Library

```python
from legal_ops_agents.triage import triage_request, render_markdown
from legal_ops_agents.sla import compute_due_at

report = triage_request("Review the NDA before renewal", "2026-01-05T10:00:00Z")
print(report["category"]["id"], report["priority"]["level"], report["sla"]["due_at"])
print(render_markdown(report))
print(compute_due_at("2026-01-09T16:00:00Z", 4))
```

Rules live in `CATEGORIES`, `PRIORITY_KEYWORDS`, `CATEGORY_FLOOR` and
`PRIORITY_HOURS` in `src/legal_ops_agents/triage.py`; adapt them for your
organisation. `BusinessCalendar(open_hour=..., close_hour=..., workdays=...)`
changes the SLA window.

## How priority and routing work

1. Each category scores keyword hits (whole words, case-insensitive) and lists
   the matched terms; ties break by taxonomy order; no hits falls back to
   `general`.
2. Priority takes the most urgent keyword band found (`P1`, `P2`, `P4`), else
   the category floor (`privacy_request` and `litigation_hold` are at least
   `P2`), else `P3` (`P4` for `general`). Reasons are returned.
3. SLA hours: P1 4h, P2 24h, P3 72h, P4 120h of business time.
4. The owner and queue come from the category, and next steps are generic
   workflow prompts (they are patterns, not legal requirements).

## Safety model

Read-only by default (input is never modified; only `--out` writes a file),
deterministic and inspectable rules, human review required before output is
sent, no network calls, and no automatic classification of privileged material.
See [SAFETY.md](SAFETY.md) for the full model, including data boundaries and
limitations.

## Scope and limitations

- Keyword classification is simple and transparent; it can miss paraphrases
  and mixes of categories, and a request touching two areas is assigned one
  category (check `runner_up_score` and matched terms).
- Priority thresholds and SLA hours are examples, not statutory deadlines.
  Limitation periods, tribunal deadlines, and holiday calendars need your own
  calendar and a human check.
- SLA calendar ignores public holidays and uses a Mon-Fri week.
- Summary is the first 160 characters of the request (whitespace collapsed);
  it is not a generated summary.
- No persistence, audit log, or deduplication; capture the JSON/Markdown output
  in your own system.
- Prompt templates are reference examples, not legal advice.

## Not legal advice

Triage, SLA, and report outputs are workflow examples, not legal advice. A
qualified human reviewer must confirm category, priority, dates, and next steps.

## Development

```bash
ruff check .
pytest
python evals/run_evals.py
```

CI runs the same on Python 3.10-3.13. See [CONTRIBUTING.md](CONTRIBUTING.md),
[ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), [AGENTS.md](AGENTS.md).

## License

MIT - see [LICENSE](LICENSE).
