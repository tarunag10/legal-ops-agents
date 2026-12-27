# AGENTS.md

Conventions for coding agents working in `legal-ops-agents`.

- Package: `src/legal_ops_agents`, import name `legal_ops_agents`, CLI `python -m legal_ops_agents`.
- Python 3.10+ compatible. Runtime dependencies: none (stdlib only).
  Dev dependencies: `pytest`, `ruff` only.
- Commands:
  - `ruff check .`
  - `pytest`
  - `python evals/run_evals.py`
  - `python -m legal_ops_agents --help`
- Local venv (already exists in many checkouts): `.venv/bin/pytest`,
  `.venv/bin/ruff`, `.venv/bin/python`.
- Public contract: JSON output from the CLI, stable error `code` values, and
  the disclaimer string in `legal_ops_agents/__init__.py` (`DISCLAIMER`). Do not change
  either without updating tests and evals.
- Safety defaults are part of the contract: read-only unless explicitly
  approved, no network at runtime, no writes to source documents, outputs say
  "not legal advice".
- Every behaviour change needs: a unit test for the happy path, invalid input,
  and safety behaviour; an eval case when the CLI or manifest changes.
- Do not add dependencies, frameworks, databases, or services. Prefer small
  functions and deterministic output.
- Keep diffs focused; no mass reformatting. Never commit secrets, tokens, or
  real client data.
