"""Load the JSON Schema contracts in schemas/ and validate against them.

The files in schemas/ are the contract. ``inline_refs`` builds the copy sent as the
submit_report tool input schema, with every local ``$ref`` expanded, because tool input
schemas are safest without ``$ref``/``$defs``. Pydantic mirrors arrive on Day 8.
"""

from __future__ import annotations

import copy
import json
from functools import cache
from typing import Any

from jsonschema import Draft202012Validator

from linktriage.paths import SCHEMAS_DIR

REPORT_SCHEMA_FILE = "triage_report.schema.json"
BUNDLE_SCHEMA_FILE = "run_bundle.schema.json"
_META_KEYS = ("$schema", "$id", "$defs", "title")


@cache
def load_schema(name: str) -> dict[str, Any]:
    with (SCHEMAS_DIR / name).open(encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


def inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``schema`` with ``#/$defs/...`` refs expanded and meta keys dropped.

    Sibling keys next to a ``$ref`` (such as ``description``) are kept. Recursive
    definitions are rejected because they cannot be inlined.
    """
    defs: dict[str, Any] = schema.get("$defs", {})

    def expand(node: Any, stack: tuple[str, ...]) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                ref = node["$ref"]
                prefix = "#/$defs/"
                if not isinstance(ref, str) or not ref.startswith(prefix):
                    raise ValueError(f"unsupported $ref: {ref!r}")
                name = ref[len(prefix) :]
                if name in stack:
                    raise ValueError(f"recursive $ref cannot be inlined: {name}")
                if name not in defs:
                    raise ValueError(f"unknown $ref: {ref}")
                target = expand(copy.deepcopy(defs[name]), (*stack, name))
                siblings = {k: expand(v, stack) for k, v in node.items() if k != "$ref"}
                return {**target, **siblings}
            return {k: expand(v, stack) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(v, stack) for v in node]
        return node

    body = {k: v for k, v in schema.items() if k not in _META_KEYS}
    result: dict[str, Any] = expand(body, ())
    return result


def report_tool_schema() -> dict[str, Any]:
    return inline_refs(load_schema(REPORT_SCHEMA_FILE))


def _errors(schema_name: str, instance: Any) -> list[str]:
    validator = Draft202012Validator(load_schema(schema_name))
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in errors]


def validate_report(report: Any) -> list[str]:
    """Validation errors for a TriageReport; empty list means valid."""
    return _errors(REPORT_SCHEMA_FILE, report)


def validate_bundle(bundle: Any) -> list[str]:
    """Validation errors for a RunBundle; empty list means valid."""
    return _errors(BUNDLE_SCHEMA_FILE, bundle)
