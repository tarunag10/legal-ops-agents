"""Deterministic evals for legal-ops-agents (no network, no LLM)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from legal_ops_agents.cli import main  # noqa: E402
from legal_ops_agents.sla import SlaError, compute_due_at, parse_datetime  # noqa: E402
from legal_ops_agents.triage import TriageError, triage_request  # noqa: E402

MISSING = object()


def matches(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        if set(expected) == {"$contains"}:
            needle = expected["$contains"]
            if isinstance(actual, str):
                return isinstance(needle, str) and needle in actual
            if isinstance(actual, list):
                if isinstance(needle, str):
                    return any(isinstance(item, str) and needle in item for item in actual)
                return any(matches(item, needle) for item in actual)
            return False
        if set(expected) == {"$len"}:
            try:
                return len(actual) == expected["$len"]
            except TypeError:
                return False
        if set(expected) == {"$gte"}:
            return isinstance(actual, (int, float)) and actual >= expected["$gte"]
        if not isinstance(actual, dict):
            return False
        return all(matches(actual.get(key, MISSING), value) for key, value in expected.items())
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(matches(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return actual == expected


def run_case(case: dict[str, Any]) -> tuple[bool, str]:
    kind = case["kind"]
    if kind == "triage":
        try:
            result = triage_request(
                case["text"],
                case.get("received_at"),
                requester=case.get("requester", ""),
                matter_ref=case.get("matter_ref", ""),
            )
        except TriageError as exc:
            result = {"ok": False, "error": exc.to_dict()}
        return matches(result, case["expect"]), json.dumps(result, sort_keys=True)[:500]

    if kind == "sla":
        try:
            parsed = parse_datetime(case["received_at"])
            due = compute_due_at(case["received_at"], case["hours"])
            result = {"ok": True, "received_at": parsed.isoformat(), "due_at": due.isoformat()}
        except SlaError as exc:
            result = {"ok": False, "error": {"code": exc.code, "message": exc.message}}
        return matches(result, case["expect"]), json.dumps(result, sort_keys=True)

    if kind == "cli":
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = main(case["args"])
        output = buffer.getvalue()
        ok = exit_code == case["expect_exit"]
        if ok and case.get("expect_json") is not None:
            ok = matches(json.loads(output), case["expect_json"])
        if ok and case.get("expect_text_contains") is not None:
            ok = all(needle in output for needle in case["expect_text_contains"])
        return ok, output.strip()[:500]

    raise ValueError(f"unknown eval kind {kind!r}")


def main_evals() -> int:
    cases = sorted((ROOT / "evals" / "cases").glob("*.json"))
    failures = 0
    for case_file in cases:
        case = json.loads(case_file.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory():
            try:
                ok, detail = run_case(case)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, f"{type(exc).__name__}: {exc}"
        print(f"{'PASS' if ok else 'FAIL'} {case['name']}" + ("" if ok else f" :: {detail}"))
        if not ok:
            failures += 1
    print(f"\n{len(cases) - failures}/{len(cases)} eval cases passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main_evals())
