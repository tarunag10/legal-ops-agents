"""Reference workflows for legal operations agents: intake triage, SLA and reporting.

Deterministic, stdlib-only helpers:

- :func:`classify` - keyword-based request classification with matched terms.
- :func:`assess_priority` - explainable P1-P4 priority rules.
- :func:`compute_due_at` - business-hours SLA clock (Mon-Fri 09:00-17:00).
- :func:`triage_request` - structured intake report (JSON) with owner, SLA,
  next steps, reference prompts and a "not legal advice" disclaimer.

Also ships reference prompt templates under ``prompts/``.
"""

__version__ = "0.1.0"

DISCLAIMER = (
    "Intake triage output is a workflow example, not legal advice. "
    "SLA due times are planning aids (business hours, no public holidays) and "
    "must be checked by a qualified human reviewer."
)

__all__ = ["DISCLAIMER", "__version__"]
