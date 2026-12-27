"""Load and render the reference prompt templates shipped with the package."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


class PromptError(ValueError):
    def __init__(self, code: str, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


def list_prompts() -> list[str]:
    return sorted(path.stem for path in PROMPTS_DIR.glob("*.md"))


def load_prompt(name: str) -> str:
    if not _NAME_RE.match(name or ""):
        raise PromptError("invalid_name", f"invalid prompt name {name!r}")
    path = PROMPTS_DIR / f"{name}.md"
    if not path.is_file():
        raise PromptError(
            "unknown_prompt",
            f"no prompt named {name!r}",
            [f"available: {', '.join(list_prompts()) or '(none)'}"],
        )
    return path.read_text(encoding="utf-8")


def render_prompt(name: str, variables: dict[str, Any]) -> str:
    """Fill ``{{variable}}`` placeholders; error on missing or unused variables."""
    template = load_prompt(name)
    declared = set(_VAR_RE.findall(template))
    provided = set(variables)
    missing = sorted(declared - provided)
    unknown = sorted(provided - declared)
    if missing or unknown:
        details = []
        if missing:
            details.append("missing: " + ", ".join(missing))
        if unknown:
            details.append("unused: " + ", ".join(unknown))
        raise PromptError("variable_mismatch", f"variables do not match prompt {name!r}", details)

    def replace(match: re.Match[str]) -> str:
        value = variables[match.group(1)]
        return "" if value is None else str(value)

    return _VAR_RE.sub(replace, template)
