"""Deterministic intake classification, priority and routing rules.

All rules are examples for routing work, not legal rules. See the README and
prompts/ for the reference agent prompts that sit around this triage step.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from . import DISCLAIMER
from .sla import BusinessCalendar, SlaError, compute_due_at, parse_datetime

MAX_REQUEST_CHARS = 100_000

PRIORITY_HOURS = {"P1": 4, "P2": 24, "P3": 72, "P4": 120}
PRIORITY_LABELS = {
    "P1": "Urgent (same business day)",
    "P2": "High (next business day)",
    "P3": "Normal (3 business days)",
    "P4": "Low (5 business days)",
}
PRIORITY_ORDER = ("P1", "P2", "P3", "P4")

# Insertion order breaks ties deterministically: specific domains before general.
CATEGORIES: dict[str, dict[str, Any]] = {
    "privacy_request": {
        "label": "Privacy / data subject request",
        "owner": "privacy-team",
        "queue": "legal-ops/privacy",
        "keywords": [
            "data subject request",
            "dsar",
            "subject access",
            "gdpr",
            "right to erasure",
            "right to rectification",
            "privacy",
            "personal data",
            "data processing agreement",
            "dpa",
            "erasure",
            "consent",
        ],
        "next_steps": [
            "Confirm requester identity and the correct intake channel",
            "Record the received date for the response clock",
            "Search the relevant systems and confirm the scope of personal data",
            "Prepare a draft response for human review",
        ],
    },
    "litigation_hold": {
        "label": "Litigation hold / dispute",
        "owner": "disputes-team",
        "queue": "legal-ops/disputes",
        "keywords": [
            "litigation hold",
            "legal hold",
            "preservation",
            "disclosure",
            "e-discovery",
            "witness",
            "proceedings",
            "court",
            "hearing",
            "pleadings",
            "limitation",
            "claim",
        ],
        "next_steps": [
            "Confirm the matter, parties and key dates",
            "Identify custodians and systems in scope",
            "Issue or check the hold notice through the approved process",
            "Diary the response and hearing dates for human review",
        ],
    },
    "contract_review": {
        "label": "Contract review",
        "owner": "contracts-team",
        "queue": "legal-ops/contracts",
        "keywords": [
            "contract",
            "agreement",
            "nda",
            "non-disclosure",
            "terms and conditions",
            "msa",
            "statement of work",
            "redline",
            "clause",
            "amendment",
            "renewal",
        ],
        "next_steps": [
            "Confirm parties, effective date, term and governing law",
            "Locate the executed version and any amendments",
            "Check the review checklist and flag open points",
            "Draft comments for a qualified reviewer",
        ],
    },
    "employment": {
        "label": "Employment",
        "owner": "employment-team",
        "queue": "legal-ops/employment",
        "keywords": [
            "employee",
            "employment",
            "dismissal",
            "redundancy",
            "tribunal",
            "contract of employment",
            "notice period",
            "grievance",
            "disciplinary",
            "tupe",
            "settlement agreement",
        ],
        "next_steps": [
            "Confirm employment dates, role and jurisdiction",
            "Collect the contract, handbook and correspondence",
            "Diary any statutory or contractual deadline",
            "Draft a chronology for human review",
        ],
    },
    "trademark_ip": {
        "label": "Trademark / IP",
        "owner": "ip-team",
        "queue": "legal-ops/ip",
        "keywords": [
            "trademark",
            "trade mark",
            "brand",
            "infringement",
            "copyright",
            "patent",
            "licence",
            "license",
            "ip assignment",
            "passing off",
        ],
        "next_steps": [
            "Identify the mark, work or right and the relevant territory",
            "Check registrations and ownership records",
            "Collect examples of use or alleged infringement",
            "Draft a summary for human review",
        ],
    },
    "regulatory_compliance": {
        "label": "Regulatory / compliance",
        "owner": "compliance-team",
        "queue": "legal-ops/compliance",
        "keywords": [
            "regulator",
            "compliance",
            "policy",
            "aml",
            "anti-money laundering",
            "sanctions",
            "kyc",
            "audit",
            "regulatory",
            "reporting obligation",
            "fca",
            "ico",
        ],
        "next_steps": [
            "Identify the regulator, obligation and reporting window",
            "Collect the policy, control and evidence references",
            "Check the internal review and sign-off route",
            "Draft a response or remediation note for human review",
        ],
    },
    "general": {
        "label": "General legal operations",
        "owner": "legal-ops",
        "queue": "legal-ops/general",
        "keywords": [],
        "next_steps": [
            "Clarify the request and the desired output",
            "Confirm the matter reference and requester",
            "Route to a reviewer if the request is legal advice",
        ],
    },
}

PRIORITY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "P1": (
        "urgent",
        "asap",
        "immediately",
        "today",
        "tomorrow",
        "24 hours",
        "same day",
        "court date",
        "hearing date",
        "statutory deadline",
        "expires today",
        "time critical",
    ),
    "P2": (
        "this week",
        "deadline",
        "due",
        "hearing",
        "tribunal",
        "respond by",
        "statutory",
        "limitation date",
        "regulator",
        "fine",
        "penalty",
    ),
    "P4": (
        "no rush",
        "when convenient",
        "fyi",
        "for information",
        "general question",
        "not urgent",
        "low priority",
    ),
}

CATEGORY_FLOOR = {"privacy_request": "P2", "litigation_hold": "P2"}
DEFAULT_PRIORITY = "P3"


class TriageError(ValueError):
    """Invalid triage input with a stable code."""

    def __init__(self, code: str, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", re.IGNORECASE)


def _match_terms(text: str, terms: tuple[str, ...] | list[str]) -> list[str]:
    hits = [term for term in terms if _term_pattern(term).search(text)]
    return sorted(dict.fromkeys(hits))


def classify(text: str) -> dict[str, Any]:
    """Classify free text into one category, returning matched terms and confidence."""
    scores: list[tuple[int, int, str, list[str]]] = []
    for index, (category_id, config) in enumerate(CATEGORIES.items()):
        matched = _match_terms(text, config["keywords"])
        scores.append((len(matched), -index, category_id, matched))
    scores.sort(reverse=True)
    top_score, _, category_id, matched = scores[0]
    runner_up = scores[1][0] if len(scores) > 1 else 0
    if top_score == 0:
        confidence = "low"
        category_id = "general"
    elif top_score >= 3 or top_score >= 2 * max(runner_up, 1):
        confidence = "high"
    elif top_score >= 2:
        confidence = "medium"
    else:
        confidence = "low"
    config = CATEGORIES[category_id]
    return {
        "id": category_id,
        "label": config["label"],
        "confidence": confidence,
        "score": top_score,
        "matched_terms": matched,
        "runner_up_score": runner_up,
    }


def assess_priority(text: str, category_id: str) -> dict[str, Any]:
    """Pick a P1-P4 priority from keyword triggers and a per-category floor."""
    hits: dict[str, list[str]] = {}
    for level in PRIORITY_ORDER:
        matched = _match_terms(text, PRIORITY_KEYWORDS.get(level, ()))
        if matched:
            hits[level] = matched
    reasons: list[str] = []
    selected: str | None = None
    for level in PRIORITY_ORDER:
        if level in hits:
            selected = level
            reasons = [f"{level} trigger: {term}" for term in hits[level]]
            break
    floor = CATEGORY_FLOOR.get(category_id)
    if selected is None:
        selected = floor or (DEFAULT_PRIORITY if category_id != "general" else "P4")
        reasons.append(
            "category floor: " + category_id if floor else "default for category: " + category_id
        )
    elif floor and PRIORITY_ORDER.index(floor) < PRIORITY_ORDER.index(selected):
        reasons.append(f"category floor: {category_id} -> at least {floor}")
        selected = floor
    return {
        "level": selected,
        "label": PRIORITY_LABELS[selected],
        "sla_hours": PRIORITY_HOURS[selected],
        "reasons": reasons,
    }


def assign_owner(category_id: str) -> dict[str, Any]:
    config = CATEGORIES[category_id]
    return {"team": config["owner"], "queue": config["queue"]}


def _received_at(value: str | datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    try:
        return parse_datetime(value)
    except SlaError as exc:
        raise TriageError(exc.code, exc.message) from exc


def triage_request(
    text: str,
    received_at: str | datetime | None = None,
    *,
    requester: str = "",
    matter_ref: str = "",
    calendar: BusinessCalendar | None = None,
) -> dict[str, Any]:
    """Build a structured intake report. Never raises for ordinary bad input."""
    if not isinstance(text, str):
        raise TriageError("invalid_request", "request text must be a string")
    cleaned = text.strip()
    if not cleaned:
        raise TriageError("empty_request", "request text is empty")
    if len(cleaned) > MAX_REQUEST_CHARS:
        raise TriageError(
            "request_too_long", f"request text exceeds {MAX_REQUEST_CHARS} characters"
        )
    received = _received_at(received_at)
    cal = calendar or BusinessCalendar()
    category = classify(cleaned)
    priority = assess_priority(cleaned, category["id"])
    owner = assign_owner(category["id"])
    try:
        due_at = compute_due_at(received, priority["sla_hours"], cal)
    except SlaError as exc:
        raise TriageError(exc.code, exc.message) from exc

    summary = re.sub(r"\s+", " ", cleaned)[:160]
    request_id = "req-" + hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]
    return {
        "ok": True,
        "request_id": request_id,
        "summary": summary,
        "requester": requester.strip(),
        "matter_ref": matter_ref.strip(),
        "category": category,
        "priority": priority,
        "owner": owner,
        "sla": {
            "hours": priority["sla_hours"],
            "received_at": received.isoformat(),
            "due_at": due_at.isoformat(),
            "business_calendar": cal.describe(received),
        },
        "next_steps": CATEGORIES[category["id"]]["next_steps"],
        "prompts": {
            "triage": "prompts/triage.md",
            "report": "prompts/report.md",
            "escalation": "prompts/escalation.md",
        },
        "disclaimer": DISCLAIMER,
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render a triage report as a compact Markdown ticket note."""
    category = report["category"]
    priority = report["priority"]
    owner = report["owner"]
    sla = report["sla"]
    lines = [
        f"# Intake triage: {report['request_id']}",
        "",
        f"- **Category:** {category['label']} (`{category['id']}`, confidence: {category['confidence']})",
        f"- **Priority:** {priority['level']} - {priority['label']}",
        f"- **Owner:** {owner['team']} (`{owner['queue']}`)",
        f"- **Received:** {sla['received_at']}",
        f"- **SLA due:** {sla['due_at']} ({sla['hours']} business hours)",
    ]
    if report.get("matter_ref"):
        lines.append(f"- **Matter:** {report['matter_ref']}")
    if report.get("requester"):
        lines.append(f"- **Requester:** {report['requester']}")
    lines += ["", "## Summary", "", report["summary"] or "(no summary)"]
    if category["matched_terms"]:
        lines += ["", "## Matched terms", "", ", ".join(category["matched_terms"])]
    lines += ["", "## Priority reasons", ""]
    lines += [f"- {reason}" for reason in priority["reasons"]]
    lines += ["", "## Next steps", ""]
    lines += [f"- {step}" for step in report["next_steps"]]
    lines += ["", "---", "", report["disclaimer"]]
    return "\n".join(lines) + "\n"
