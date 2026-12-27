"""Command-line interface: ``python -m legal_ops_agents``."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .prompts import PromptError, list_prompts, load_prompt
from .sla import BusinessCalendar, SlaError, compute_due_at, parse_datetime
from .triage import TriageError, render_markdown, triage_request


def _emit_json(payload: Any) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def _failure(code: str, message: str, details: list[str] | None = None) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message, "details": details or []}}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="legal-ops-agents",
        description="Reference intake triage, SLA and reporting workflow for legal ops.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    triage = sub.add_parser("triage", help="classify a request, assign owner and SLA")
    source = triage.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="request text (inline)")
    source.add_argument("--file", help="UTF-8 file containing the request")
    triage.add_argument("--received-at", help="ISO-8601 date-time; defaults to now (UTC)")
    triage.add_argument("--requester", default="", help="requester name or team")
    triage.add_argument("--matter-ref", default="", help="matter or ticket reference")
    triage.add_argument("--format", choices=["json", "markdown"], default="json")
    triage.add_argument("--out", help="write output to this file instead of stdout")

    sla = sub.add_parser("sla", help="compute a business-hours SLA deadline")
    sla.add_argument("--received-at", required=True, help="ISO-8601 date-time")
    sla.add_argument("--hours", type=float, required=True, help="business hours to add")

    prompts = sub.add_parser("prompts", help="list or show reference prompt templates")
    prompts_sub = prompts.add_subparsers(dest="prompts_command", required=True)
    prompts_sub.add_parser("list", help="list prompt template names")
    show = prompts_sub.add_parser("show", help="print one prompt template")
    show.add_argument("name")

    return parser


def _run_triage(args: argparse.Namespace) -> int:
    if args.text is not None:
        text = args.text
    else:
        path = Path(args.file)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            _emit_json(_failure("read_error", f"could not read {path}: {exc}"))
            return 2
    try:
        report = triage_request(
            text,
            args.received_at,
            requester=args.requester,
            matter_ref=args.matter_ref,
        )
    except TriageError as exc:
        _emit_json({"ok": False, "error": exc.to_dict()})
        return 2
    if args.format == "markdown":
        output = render_markdown(report)
        if args.out:
            Path(args.out).write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
        return 0
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        _emit_json(report)
    return 0


def _run_sla(args: argparse.Namespace) -> int:
    cal = BusinessCalendar()
    try:
        due_at = compute_due_at(args.received_at, args.hours, cal)
        parsed = parse_datetime(args.received_at)
    except SlaError as exc:
        _emit_json(_failure(exc.code, exc.message))
        return 2
    _emit_json(
        {
            "ok": True,
            "hours": args.hours,
            "received_at": parsed.isoformat(),
            "due_at": due_at.isoformat(),
            "business_calendar": cal.describe(parsed),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    return 0


def _run_prompts(args: argparse.Namespace) -> int:
    if args.prompts_command == "list":
        _emit_json({"ok": True, "prompts": list_prompts()})
        return 0
    try:
        _emit_json({"ok": True, "name": args.name, "text": load_prompt(args.name)})
    except PromptError as exc:
        _emit_json({"ok": False, "error": exc.to_dict()})
        return 2
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "triage":
        return _run_triage(args)
    if args.command == "sla":
        return _run_sla(args)
    if args.command == "prompts":
        return _run_prompts(args)
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
