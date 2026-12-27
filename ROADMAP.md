# Roadmap

`legal-ops-agents` is a small, local-first starter kit. The goal is a useful MVP that a
legal technologist or developer can run offline and adapt, not a full product.

## MVP (0.1.x) - shipped

- Deterministic intake triage: keyword category scoring with matched terms/confidence, P1-P4 priority with reasons, owner/queue routing.
- Business-hours SLA clock (`compute_due_at`) skipping weekends with configurable calendar.
- Structured JSON report and Markdown ticket note with next steps and not-legal-advice disclaimer.
- Reference prompt templates (`triage`, `report`, `escalation`) loadable and renderable with `{{variables}}`.
- CLI: `triage`, `sla`, `prompts list|show`.

See the README for usage and SAFETY.md for the safety model.

## Next (0.2.x)

- More example fixtures demonstrating edge cases, kept clearly labelled as
  examples rather than legal content.
- Schema export so the same specs can be served by an MCP server without
  duplicating definitions.
- Optional markdown report renderer alongside the JSON output (stdlib only).
- Broader invalid-input tests and property-style checks over offsets and
  hashing.

## Later (exploratory)

- Adapters for common document formats (plain text first; no binary parsing
  without tests).
- Pluggable redaction rules and jurisdiction-specific checklists, each with
  citations.
- A tiny stdio MCP server example built on the same registry (no new runtime
  dependencies).

## Non-goals

- Giving legal advice or asserting compliance.
- Network calls, databases, hosted services, or LLM calls at runtime.
- Replacing a document management system, e-discovery tool, or matter system.

## Contributing

Pick a small item, open an issue with a minimal example, and follow
CONTRIBUTING.md. PRs should include tests and (where relevant) eval cases.
