# Safety Model

`legal-ops-agents` produces intake triage, SLA and report examples for legal
operations. Requests may contain privileged, confidential, or personal data, so
the default posture is read-only, deterministic, and human-reviewed.

This file is written for both users and maintainers. It resolves the project's
safety documentation issue (#3).

## Read-only defaults

- `triage_request`, `classify`, `assess_priority`, `compute_due_at` and
  `render_markdown` are pure functions: input text is never modified.
- The CLI writes only when `--out` is passed; otherwise it prints to stdout.
- No hidden outbound network calls, no LLM calls, no telemetry. Standard
  library only.
- No files are created implicitly (no cache, no state file, no database).

## Human review requirements

Require a human to review before:

- sending a triage result, priority, or report outside the team;
- relying on an SLA date for a statutory, contractual, or court deadline;
- acting on a priority downgrade or a "general" classification;
- any edit to a document, ticket, record, or external system.

Approvals are per output: the report carries `request_id`, `received_at` and
`due_at`, so a reviewer can tie a decision to an exact input and clock. Agents
must not approve their own output; the reference prompts say so explicitly.

## Explainability and auditability

- `category.matched_terms`, `category.score`, `category.confidence` and
  `runner_up_score` explain the classification.
- `priority.reasons` lists the trigger terms or the category floor used.
- `sla` records `received_at`, `hours`, `due_at` and the calendar description.
- `request_id` is `req-` plus the first 12 hex characters of the SHA-256 of the
  normalised request text: stable for the same text, independent of time.
- Outputs are JSON (and optional Markdown) and include the disclaimer, so they
  can be stored with the matter as evidence of how routing was decided.
- There is no built-in audit log: persist the JSON output or the Markdown report
  with your matter record. Do not store raw request text in logs unless needed.

## Sensitive data boundaries

Treat as sensitive unless a local policy says otherwise: privileged or
confidential legal material; personal, health, financial, employment, and
government-identifier data; credentials; investigations, filings, and audit
evidence.

The toolkit minimises exposure:

- local, in-memory processing; only the fields you pass are used;
- `summary` is a bounded, whitespace-collapsed excerpt of the input, so it can
  still contain personal data — review before sharing;
- no redaction is applied automatically; run a redaction step or review before
  putting reports in shared systems;
- prompt templates tell the model to use only supplied text and not to invent
  facts.

## Failure behaviour

- Empty text: `empty_request`. Over-long text (more than 100,000 characters):
  `request_too_long`. Non-string: `invalid_request`.
- Bad `received_at`: `invalid_datetime` (use ISO-8601, e.g.
  `2026-01-05T10:00:00Z`).
- Bad SLA hours: `invalid_hours` (must be > 0 and at most 8760).
- Errors are returned as `{ok: false, error: {code, message, details}}` with
  exit code 2 from the CLI. No partial report is produced.
- Classification and priority always produce a result; low-confidence cases are
  labelled (`confidence: low`, `matched_terms: []`) rather than guessed as legal
  conclusions.

## How this repository implements the safety issue

| Requirement | Implementation |
| ----------- | -------------- |
| Read-only defaults for documents and records | Pure functions; input unchanged; CLI writes only with `--out` |
| Explicit approval before edits, uploads, comments, PRs | Reports carry `request_id`, `received_at`, `due_at`; reference prompts require human review and no self-approval |
| Audit logs for tool calls and generated outputs | Deterministic JSON/Markdown output with explainability fields; persist alongside the matter (no built-in log) |
| Clear boundaries for privileged/confidential/personal data | Local-only processing, no network, bounded summary, no hidden copies, documented limits |

## Maintainer expectations

- Keep rules deterministic and explainable; return reasons with each priority
  and matched terms with each category.
- New categories/owners need a test for classification, priority floor, and
  invalid input.
- Never change SLA arithmetic without a weekend/overnight test.
- Keep "not legal advice" in reports and prompts.
- Do not add network calls, LLM calls, or runtime dependencies.
